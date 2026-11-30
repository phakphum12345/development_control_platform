"""Contract tests for WP-06 handle-relative protected file writes."""
from __future__ import annotations

import ctypes
import unittest
from types import SimpleNamespace

from tools.local_runner_agent.windows_handle_relative_file_ops import (
    HandleRelativeFileError,
    OpenedProtectedFile,
    WindowsHandleRelativeFileOps,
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


class FakeApi:
    def __init__(self):
        self.kernel32 = FakeKernel()


class HandleRelativeWriteContractTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeApi()
        self.entry = SimpleNamespace(handle=101)
        self.parent = SimpleNamespace(handle=202)
        self.opened = OpenedProtectedFile(self.entry, self.parent, "runner-tokens.json")
        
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
