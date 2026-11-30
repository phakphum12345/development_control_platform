"""Contract tests for WP-06 handle-relative protected file writes."""
from __future__ import annotations

import ctypes
import os
import subprocess
import tempfile
import unittest
from types import SimpleNamespace

from tools.local_runner_agent.windows_handle_relative_file_ops import (
    HandleRelativeFileError,
    OpenedProtectedFile,
    WindowsHandleRelativeFileOps,
    FILE_READ_DATA,
    FILE_WRITE_DATA,
)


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
            domain = os.getenv("USERDOMAIN", "")
            username = os.getenv("USERNAME") or os.getenv("USER")
            identity = f"{domain}\\{username}" if domain else username
            acl = subprocess.run(
                ["icacls.exe", root, "/inheritance:r", "/grant:r",
                 f"{identity}:(OI)(CI)(F)", "*S-1-5-18:(OI)(CI)(F)",
                 "*S-1-5-32-544:(OI)(CI)(F)"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(acl.returncode, 0, "could not prepare private Windows test directory")
            acl_inspect = subprocess.run(
                ["icacls.exe", root], capture_output=True, text=True, check=False
            )
            print("DCP_TEST_PRIVATE_ACL", acl_inspect.stdout, acl_inspect.stderr)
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
