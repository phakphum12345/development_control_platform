"""Contract tests for WP-06 handle-relative protected file writes."""
from __future__ import annotations

import ctypes
import os
import subprocess
import tempfile
import unittest
from types import SimpleNamespace

from tools.local_runner_agent.windows_psec_acl_handles import FILE_ADD_FILE
from tools.local_runner_agent.windows_handle_relative_file_ops import (
    HandleRelativeFileError,
    OpenedProtectedFile,
    WindowsHandleRelativeFileOps,
    FILE_READ_DATA,
    FILE_WRITE_DATA,
)
from tools.local_runner_agent.windows_psec_acl import WindowsPsecAclError
from tools.windows_protected_state import prepare_private_state_directory


class FakeKernel:
    def __init__(self):
        self.writes = []
        self.flushed = False
        self.eof_sizes = []

    def SetFilePointerEx(self, handle, distance, new_position, method):
        return 1

    def WriteFile(self, handle, buffer, size, written, overlapped):
        payload = ctypes.string_at(buffer, size)
        self.writes.append(payload)
        ctypes.cast(written, ctypes.POINTER(ctypes.c_uint32)).contents.value = size
        return 1

    def SetFileInformationByHandle(self, handle, info_class, info, size):
        self.eof_sizes.append(ctypes.cast(info, ctypes.POINTER(ctypes.c_int64)).contents.value)
        return 1

    def FlushFileBuffers(self, handle):
        self.flushed = True
        return 1


class FakeNtDll:
    def NtCreateFile(self, output, access, attrs, iosb, allocation, file_attributes,
                     share, disposition, options, ea, ea_length):
        ctypes.cast(output, ctypes.POINTER(ctypes.c_void_p)).contents.value = 303
        return 0


class FakeApi:
    def __init__(self):
        self.kernel32 = FakeKernel()
        self.ntdll = FakeNtDll()
        self.opened_identity = 123

    def _handle_entry(self, handle, path, *, expected_directory, expected_file_id,
                      volume_serial):
        if expected_file_id is not None and expected_file_id != self.opened_identity:
            raise HandleRelativeFileError("enumerated file identity changed")
        return SimpleNamespace(
            handle=handle, path=path, is_directory=expected_directory,
            volume_serial=volume_serial, file_id=self.opened_identity,
            attributes=0, link_count=1,
        )

    @staticmethod
    def _raise_nt(operation, status):
        raise HandleRelativeFileError(operation)

    @staticmethod
    def _raise_win32(operation):
        raise HandleRelativeFileError(operation)

    @staticmethod
    def close_handle(handle):
        return None


@unittest.skipUnless(os.name == "nt", "native handle smoke test requires Windows NTFS")
class WindowsNativeHandleSmokeTests(unittest.TestCase):
    def test_native_handle_read_write_rename_delete_roundtrip(self):
        from tools.local_runner_agent.windows_psec_acl_handles import (
            FILE_ADD_FILE, _WindowsHandleAclApi,
        )

        api = _WindowsHandleAclApi()
        with tempfile.TemporaryDirectory(prefix="dcp-wp06-handle-") as root:
            prepare_private_state_directory(root, ())
            chain = api.open_ancestor_chain(root)
            opened = None
            replacement = None
            ops = None
            parent = None
            try:
                parent = api.open_child(
                    chain[-2], os.path.basename(root), is_directory=True,
                    expected_file_id=chain[-1].file_id, write_dac=False,
                    extra_access=FILE_ADD_FILE,
                )

                def verify_dacl(entry):
                    # Smoke-test the real GetSecurityInfo handle path. The full
                    # production ACL policy is separately required by Issue #165.
                    api.snapshot_dacl(entry)
                    sddl = api.read_sddl(entry).upper()
                    for broad_sid in ("S-1-1-0", "S-1-5-11", "S-1-5-32-545"):
                        if broad_sid in sddl:
                            raise HandleRelativeFileError(
                                "temporary test file inherited a broad principal"
                            )

                ops = WindowsHandleRelativeFileOps(api=api, acl_verifier=verify_dacl)
                opened = ops.open_file(
                    parent, "protected-test.bin",
                    access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=None, create_new=True,
                )
                ops.write_all(opened, b"first-secret-test-value")
                self.assertEqual(ops.read_all(opened, 1024), b"first-secret-test-value")
                ops.write_all(opened, b"x")
                self.assertEqual(ops.read_all(opened, 1024), b"x")
                ops.rename(opened, "renamed-test.bin", replace=False)
                names = {entry.name.casefold() for entry in api.enumerate_directory(parent)}
                self.assertIn("renamed-test.bin", names)
                ops.close(opened)
                opened = None

                replacement = ops.open_file(
                    parent, "replacement.tmp",
                    access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=None, create_new=True,
                )
                ops.write_all(replacement, b"replacement-value")
                ops.rename(replacement, "renamed-test.bin", replace=True)
                self.assertEqual(ops.read_all(replacement, 1024), b"replacement-value")
                ops.delete(replacement)
                ops.close(replacement)
                replacement = None
                names = {entry.name.casefold() for entry in api.enumerate_directory(parent)}
                self.assertNotIn("renamed-test.bin", names)
            finally:
                if opened is not None and ops is not None:
                    ops.close(opened)
                if replacement is not None and ops is not None:
                    ops.close(replacement)
                if parent is not None:
                    api.close_handle(parent.handle)
                for item in reversed(chain):
                    api.close_handle(item.handle)


@unittest.skipUnless(os.name == "nt", "adversarial filesystem tests require Windows NTFS")
class WindowsHandleRaceTests(unittest.TestCase):
    def _private_parent(self, root, api):
        prepare_private_state_directory(root, ())
        chain = api.open_ancestor_chain(root)
        parent = api.open_child(
            chain[-2], os.path.basename(root), is_directory=True,
            expected_file_id=chain[-1].file_id, write_dac=False,
            extra_access=FILE_ADD_FILE,
        )
        return chain, parent

    def test_replacement_between_enumeration_and_open_fails_closed(self):
        from tools.local_runner_agent.windows_psec_acl_handles import _WindowsHandleAclApi
        from tools.local_runner_agent.windows_handle_relative_file_ops import FILE_WRITE_DATA

        api = _WindowsHandleAclApi()
        with tempfile.TemporaryDirectory(prefix="dcp-wp06-race-") as root:
            chain, parent = self._private_parent(root, api)
            ops = WindowsHandleRelativeFileOps(api=api, acl_verifier=lambda entry: api.snapshot_dacl(entry))
            opened = None
            try:
                opened = ops.open_file(
                    parent, "target.bin", access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=None, create_new=True,
                )
                ops.write_all(opened, b"original")
                ops.close(opened)
                opened = None
                enumerated = next(
                    entry for entry in api.enumerate_directory(parent)
                    if entry.name.casefold() == "target.bin"
                )
                replacement = os.path.join(root, "replacement.bin")
                with open(replacement, "wb") as stream:
                    stream.write(b"attacker-substitute")
                os.replace(replacement, os.path.join(root, "target.bin"))
                with self.assertRaisesRegex(WindowsPsecAclError, "identity changed"):
                    ops.open_file(
                        parent, "target.bin", access=FILE_READ_DATA,
                        expected_file_id=enumerated.file_id,
                    )
                with open(os.path.join(root, "target.bin"), "rb") as stream:
                    self.assertEqual(stream.read(), b"attacker-substitute")
            finally:
                if opened is not None:
                    ops.close(opened)
                api.close_handle(parent.handle)
                for item in reversed(chain):
                    api.close_handle(item.handle)

    def test_delete_by_handle_does_not_delete_substitute_at_original_name(self):
        from tools.local_runner_agent.windows_psec_acl_handles import _WindowsHandleAclApi
        from tools.local_runner_agent.windows_handle_relative_file_ops import FILE_WRITE_DATA

        api = _WindowsHandleAclApi()
        with tempfile.TemporaryDirectory(prefix="dcp-wp06-delete-race-") as root:
            chain, parent = self._private_parent(root, api)
            ops = WindowsHandleRelativeFileOps(api=api, acl_verifier=lambda entry: api.snapshot_dacl(entry))
            opened = None
            try:
                opened = ops.open_file(
                    parent, "target.bin", access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=None, create_new=True,
                )
                ops.write_all(opened, b"original-object")
                os.replace(os.path.join(root, "target.bin"), os.path.join(root, "moved-original.bin"))
                with open(os.path.join(root, "target.bin"), "wb") as stream:
                    stream.write(b"substitute-object")
                ops.delete(opened)
                ops.close(opened)
                opened = None
                with open(os.path.join(root, "target.bin"), "rb") as stream:
                    self.assertEqual(stream.read(), b"substitute-object")
                self.assertFalse(os.path.exists(os.path.join(root, "moved-original.bin")))
            finally:
                if opened is not None:
                    ops.close(opened)
                api.close_handle(parent.handle)
                for item in reversed(chain):
                    api.close_handle(item.handle)

    def test_read_after_path_replacement_uses_original_open_handle(self):
        from tools.local_runner_agent.windows_psec_acl_handles import _WindowsHandleAclApi

        api = _WindowsHandleAclApi()
        with tempfile.TemporaryDirectory(prefix="dcp-wp06-read-race-") as root:
            chain, parent = self._private_parent(root, api)
            ops = WindowsHandleRelativeFileOps(api=api, acl_verifier=lambda entry: api.snapshot_dacl(entry))
            opened = None
            try:
                created = ops.open_file(
                    parent, "target.bin", access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=None, create_new=True,
                )
                ops.write_all(created, b"original-object")
                ops.close(created)
                enumerated = next(
                    entry for entry in api.enumerate_directory(parent)
                    if entry.name.casefold() == "target.bin"
                )
                opened = ops.open_file(
                    parent, "target.bin", access=FILE_READ_DATA,
                    expected_file_id=enumerated.file_id,
                )
                api.snapshot_dacl(opened.entry)
                os.replace(os.path.join(root, "target.bin"), os.path.join(root, "moved-original.bin"))
                with open(os.path.join(root, "target.bin"), "wb") as stream:
                    stream.write(b"path-substitute")
                self.assertEqual(ops.read_all(opened, 1024), b"original-object")
                with open(os.path.join(root, "target.bin"), "rb") as stream:
                    self.assertEqual(stream.read(), b"path-substitute")
            finally:
                if opened is not None:
                    ops.close(opened)
                api.close_handle(parent.handle)
                for item in reversed(chain):
                    api.close_handle(item.handle)

    def test_write_after_acl_check_uses_original_open_handle(self):
        from tools.local_runner_agent.windows_psec_acl_handles import _WindowsHandleAclApi

        api = _WindowsHandleAclApi()
        with tempfile.TemporaryDirectory(prefix="dcp-wp06-write-race-") as root:
            chain, parent = self._private_parent(root, api)
            opened = None
            try:
                created = WindowsHandleRelativeFileOps(
                    api=api, acl_verifier=lambda entry: api.snapshot_dacl(entry)
                ).open_file(
                    parent, "target.bin", access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=None, create_new=True,
                )
                WindowsHandleRelativeFileOps(
                    api=api, acl_verifier=lambda entry: api.snapshot_dacl(entry)
                ).write_all(created, b"original-object")
                ops_close = WindowsHandleRelativeFileOps(api=api)
                ops_close.close(created)
                enumerated = next(
                    entry for entry in api.enumerate_directory(parent)
                    if entry.name.casefold() == "target.bin"
                )

                def verify_then_substitute(entry):
                    api.snapshot_dacl(entry)
                    os.replace(os.path.join(root, "target.bin"), os.path.join(root, "moved-original.bin"))
                    with open(os.path.join(root, "target.bin"), "wb") as stream:
                        stream.write(b"path-substitute")

                ops = WindowsHandleRelativeFileOps(api=api, acl_verifier=verify_then_substitute)
                opened = ops.open_file(
                    parent, "target.bin", access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=enumerated.file_id,
                )
                ops.write_all(opened, b"updated-original")
                self.assertEqual(ops.read_all(opened, 1024), b"updated-original")
                with open(os.path.join(root, "target.bin"), "rb") as stream:
                    self.assertEqual(stream.read(), b"path-substitute")
            finally:
                if opened is not None:
                    WindowsHandleRelativeFileOps(api=api).close(opened)
                api.close_handle(parent.handle)
                for item in reversed(chain):
                    api.close_handle(item.handle)

    def test_rename_after_path_replacement_moves_original_handle_only(self):
        from tools.local_runner_agent.windows_psec_acl_handles import _WindowsHandleAclApi

        api = _WindowsHandleAclApi()
        with tempfile.TemporaryDirectory(prefix="dcp-wp06-rename-race-") as root:
            chain, parent = self._private_parent(root, api)
            opened = None
            ops = WindowsHandleRelativeFileOps(api=api, acl_verifier=lambda entry: api.snapshot_dacl(entry))
            try:
                created = ops.open_file(
                    parent, "target.bin", access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=None, create_new=True,
                )
                ops.write_all(created, b"original-object")
                ops.close(created)
                enumerated = next(
                    entry for entry in api.enumerate_directory(parent)
                    if entry.name.casefold() == "target.bin"
                )
                opened = ops.open_file(
                    parent, "target.bin", access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=enumerated.file_id,
                )
                os.replace(os.path.join(root, "target.bin"), os.path.join(root, "moved-original.bin"))
                with open(os.path.join(root, "target.bin"), "wb") as stream:
                    stream.write(b"path-substitute")
                ops.rename(opened, "renamed-original.bin", replace=False)
                self.assertFalse(os.path.exists(os.path.join(root, "moved-original.bin")))
                with open(os.path.join(root, "renamed-original.bin"), "rb") as stream:
                    self.assertEqual(stream.read(), b"original-object")
                with open(os.path.join(root, "target.bin"), "rb") as stream:
                    self.assertEqual(stream.read(), b"path-substitute")
            finally:
                if opened is not None:
                    ops.close(opened)
                api.close_handle(parent.handle)
                for item in reversed(chain):
                    api.close_handle(item.handle)

    def test_relative_create_stays_on_retained_parent_after_directory_path_replacement(self):
        from tools.local_runner_agent.windows_psec_acl_handles import _WindowsHandleAclApi

        api = _WindowsHandleAclApi()
        with tempfile.TemporaryDirectory(prefix="dcp-wp06-parent-race-") as temp_root:
            private_root = os.path.join(temp_root, "private")
            moved_root = os.path.join(temp_root, "private-original")
            os.mkdir(private_root)
            chain, parent = self._private_parent(private_root, api)
            opened = None
            try:
                os.rename(private_root, moved_root)
                os.mkdir(private_root)
                ops = WindowsHandleRelativeFileOps(
                    api=api, acl_verifier=lambda entry: api.snapshot_dacl(entry)
                )
                opened = ops.open_file(
                    parent, "created.bin", access=FILE_READ_DATA | FILE_WRITE_DATA,
                    expected_file_id=None, create_new=True,
                )
                ops.write_all(opened, b"retained-parent")
                self.assertTrue(os.path.isfile(os.path.join(moved_root, "created.bin")))
                self.assertFalse(os.path.exists(os.path.join(private_root, "created.bin")))
                ops.delete(opened)
                ops.close(opened)
                opened = None
            finally:
                if opened is not None:
                    WindowsHandleRelativeFileOps(api=api).close(opened)
                api.close_handle(parent.handle)
                for item in reversed(chain):
                    api.close_handle(item.handle)
                os.rmdir(private_root)
                os.rmdir(moved_root)

    def test_junction_component_is_rejected_without_touching_target(self):
        from tools.local_runner_agent.windows_psec_acl_handles import _WindowsHandleAclApi

        api = _WindowsHandleAclApi()
        with tempfile.TemporaryDirectory(prefix="dcp-wp06-junction-") as root:
            target = os.path.join(root, "target")
            junction = os.path.join(root, "junction")
            os.mkdir(target)
            sentinel = os.path.join(target, "sentinel.txt")
            with open(sentinel, "w", encoding="utf-8") as stream:
                stream.write("unchanged")
            result = subprocess.run(
                ["cmd.exe", "/c", "mklink", "/J", junction, target],
                capture_output=True, text=True, check=False,
            )
            if result.returncode:
                self.skipTest("Windows runner does not permit creating a junction fixture")
            try:
                with self.assertRaisesRegex(WindowsPsecAclError, "reparse point"):
                    api.open_ancestor_chain(junction)
                with open(sentinel, "r", encoding="utf-8") as stream:
                    self.assertEqual(stream.read(), "unchanged")
            finally:
                subprocess.run(
                    ["cmd.exe", "/c", "rmdir", junction],
                    capture_output=True, text=True, check=False,
                )


class HandleRelativeWriteContractTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeApi()
        self.entry = SimpleNamespace(handle=101)
        self.parent = SimpleNamespace(handle=202, path=r"C:\\DCP", is_directory=True, attributes=0, volume_serial=7)
        self.opened = OpenedProtectedFile(self.entry, self.parent, "runner-tokens.json")
        
    def test_existing_open_requires_and_checks_enumerated_file_identity(self):
        ops = WindowsHandleRelativeFileOps(api=self.api)
        with self.assertRaisesRegex(HandleRelativeFileError, "enumerated file identity"):
            ops.open_file(self.parent, "runner-tokens.json", access=FILE_READ_DATA,
                          expected_file_id=None)
        opened = ops.open_file(self.parent, "runner-tokens.json", access=FILE_READ_DATA,
                               expected_file_id=123)
        self.assertEqual(opened.entry.file_id, 123)

    def test_replaced_file_identity_fails_closed_after_relative_open(self):
        self.api.opened_identity = 456
        ops = WindowsHandleRelativeFileOps(api=self.api)
        with self.assertRaisesRegex(HandleRelativeFileError, "identity changed"):
            ops.open_file(self.parent, "runner-tokens.json", access=FILE_READ_DATA,
                          expected_file_id=123)

    def test_create_only_open_does_not_claim_existing_identity(self):
        ops = WindowsHandleRelativeFileOps(api=self.api)
        opened = ops.open_file(self.parent, "new-journal.json", access=FILE_READ_DATA,
                               expected_file_id=None, create_new=True)
        self.assertEqual(opened.entry.file_id, 123)

    def test_write_requires_handle_acl_verifier_before_any_bytes(self):
        ops = WindowsHandleRelativeFileOps(api=self.api)
        with self.assertRaisesRegex(HandleRelativeFileError, "ACL verifier"):
            ops.write_all(self.opened, b"secret-token")
        self.assertEqual(self.api.kernel32.writes, [])
        self.assertFalse(self.api.kernel32.flushed)

    def test_acl_denial_prevents_all_secret_bytes_from_being_written(self):
        def deny(_entry):
            raise HandleRelativeFileError("ACL rejected")
        ops = WindowsHandleRelativeFileOps(api=self.api, acl_verifier=deny)
        with self.assertRaisesRegex(HandleRelativeFileError, "ACL rejected"):
            ops.write_all(self.opened, b"secret-token")
        self.assertEqual(self.api.kernel32.writes, [])
        self.assertFalse(self.api.kernel32.flushed)

    def test_acl_verification_precedes_write_and_flush(self):
        order = []
        class OrderedKernel(FakeKernel):
            def WriteFile(inner, *args):
                order.append("write")
                return super().WriteFile(*args)
            def FlushFileBuffers(inner, *args):
                order.append("flush")
                return super().FlushFileBuffers(*args)
        self.api.kernel32 = OrderedKernel()
        ops = WindowsHandleRelativeFileOps(
            api=self.api, acl_verifier=lambda entry: order.append(("acl", entry.handle))
        )
        ops.write_all(self.opened, b"protected-data")
        self.assertEqual(order, [("acl", 101), "write", "flush"])
        self.assertEqual(b"".join(self.api.kernel32.writes), b"protected-data")
        self.assertEqual(self.api.kernel32.eof_sizes, [len(b"protected-data")])


if __name__ == "__main__":
    unittest.main()
