"""Handle-relative protected-file primitives for the WP-06 Windows transaction.

All child opens are relative to a retained, already-verified directory handle.
The caller must retain parent handles for the complete operation and supply an
ACL verifier before any secret bytes are written. This module is intentionally
Windows/NTFS-only; it has no pathname fallback.
"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable

from tools.local_runner_agent.windows_psec_acl_handles import (
    FILE_ATTRIBUTE_REPARSE_POINT,
    FILE_READ_ATTRIBUTES,
    FILE_DIRECTORY_FILE,
    FILE_NON_DIRECTORY_FILE,
    FILE_OPEN,
    FILE_OPEN_REPARSE_POINT,
    FILE_SHARE_DELETE,
    FILE_SHARE_READ,
    FILE_SHARE_WRITE,
    FILE_SYNCHRONOUS_IO_NONALERT,
    OBJ_CASE_INSENSITIVE,
    OBJ_DONT_REPARSE,
    READ_CONTROL,
    SYNCHRONIZE,
    HandleEntry,
    _IO_STATUS_BLOCK,
    _OBJECT_ATTRIBUTES,
    _UNICODE_STRING,
    _WindowsHandleAclApi,
)
from tools.local_runner_agent.windows_psec_acl import WindowsPsecAclError


FILE_READ_DATA = 0x00000001
FILE_WRITE_DATA = 0x00000002
FILE_APPEND_DATA = 0x00000004
DELETE = 0x00010000
FILE_CREATE = 2
FILE_RENAME_INFORMATION_CLASS = 10
FILE_DISPOSITION_INFO_CLASS = 4
FILE_END_OF_FILE_INFO_CLASS = 6
FILE_BEGIN = 0
CHUNK_SIZE = 64 * 1024


class HandleRelativeFileError(WindowsPsecAclError):
    """A protected operation could not be completed through verified handles."""


@dataclass
class OpenedProtectedFile:
    entry: HandleEntry
    parent: HandleEntry
    name: str
    closed: bool = False


class WindowsHandleRelativeFileOps:
    """Read/write/rename/delete protected files without resolving child paths.

    `acl_verifier` must inspect the DACL on the supplied retained handle and
    raise unless the file is restricted to the authorized principals. It is
    called before write bytes are sent to the file.
    """

    def __init__(self, api=None, acl_verifier: Callable[[HandleEntry], None] | None = None):
        if os.name != "nt" and api is None:
            raise HandleRelativeFileError("handle-relative protected files require Windows")
        self.api = api or _WindowsHandleAclApi()
        self.acl_verifier = acl_verifier
        n = getattr(self.api, "ntdll", None)
        if n is not None and hasattr(n, "NtSetInformationFile"):
            try:
                n.NtSetInformationFile.argtypes = [
                    wintypes.HANDLE, ctypes.POINTER(_IO_STATUS_BLOCK),
                    wintypes.LPVOID, wintypes.ULONG, ctypes.c_int,
                ]
                n.NtSetInformationFile.restype = ctypes.c_long
            except AttributeError:
                pass
        k = self.api.kernel32
        signatures = {
            "ReadFile": ([wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
                          ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID], wintypes.BOOL),
            "WriteFile": ([wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD,
                           ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID], wintypes.BOOL),
            "FlushFileBuffers": ([wintypes.HANDLE], wintypes.BOOL),
            "SetFileInformationByHandle": ([wintypes.HANDLE, ctypes.c_int,
                                             wintypes.LPVOID, wintypes.DWORD], wintypes.BOOL),
            "SetFilePointerEx": ([wintypes.HANDLE, ctypes.c_longlong,
                                  ctypes.POINTER(ctypes.c_longlong), wintypes.DWORD], wintypes.BOOL),
        }
        for function_name, (argtypes, restype) in signatures.items():
            function = getattr(k, function_name, None)
            if function is None:
                continue
            try:
                function.argtypes = argtypes
                function.restype = restype
            except AttributeError:
                # Python fakes used by contract tests do not expose ctypes signatures.
                pass

    @staticmethod
    def _component(name: str) -> None:
        _WindowsHandleAclApi._validate_component(name)
        if len(name.encode("utf-16-le")) > 510:
            raise HandleRelativeFileError("protected filename exceeds the NTFS component limit")

    def open_file(self, parent: HandleEntry, name: str, *, access: int,
                  expected_file_id: int | None, create_new: bool = False) -> OpenedProtectedFile:
        self._component(name)
        if not parent.is_directory or parent.attributes & FILE_ATTRIBUTE_REPARSE_POINT:
            raise HandleRelativeFileError("parent must be a retained non-reparse directory handle")
        if access & ~(FILE_READ_DATA | FILE_WRITE_DATA | FILE_APPEND_DATA):
            raise HandleRelativeFileError("unsupported protected-file access mask")
        if create_new and expected_file_id is not None:
            raise HandleRelativeFileError("create-only open must not claim a pre-existing file identity")
        if not create_new and (not isinstance(expected_file_id, int) or expected_file_id <= 0):
            raise HandleRelativeFileError("an enumerated file identity is required before opening an existing file")
        buffer = ctypes.create_unicode_buffer(name)
        encoded_length = len(name.encode("utf-16-le"))
        unicode_name = _UNICODE_STRING(encoded_length, encoded_length,
                                       ctypes.cast(buffer, wintypes.LPWSTR))
        attrs = _OBJECT_ATTRIBUTES(ctypes.sizeof(_OBJECT_ATTRIBUTES), parent.handle,
                                   ctypes.pointer(unicode_name),
                                   OBJ_CASE_INSENSITIVE | OBJ_DONT_REPARSE, None, None)
        desired = access | FILE_READ_ATTRIBUTES | READ_CONTROL | SYNCHRONIZE | DELETE
        output = wintypes.HANDLE()
        iosb = _IO_STATUS_BLOCK()
        options = FILE_OPEN_REPARSE_POINT | FILE_SYNCHRONOUS_IO_NONALERT | FILE_NON_DIRECTORY_FILE
        disposition = FILE_CREATE if create_new else FILE_OPEN
        status = int(self.api.ntdll.NtCreateFile(
            ctypes.byref(output), desired, ctypes.byref(attrs), ctypes.byref(iosb),
            None, 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
            disposition, options, None, 0,
        ))
        if status < 0 or not output:
            self.api._raise_nt("NtCreateFile(protected child)", status)
        try:
            entry = self.api._handle_entry(
                output, parent.path + "\\" + name, expected_directory=False,
                expected_file_id=expected_file_id, volume_serial=parent.volume_serial,
            )
            if entry.link_count != 1:
                raise HandleRelativeFileError("protected file must have exactly one hard link")
            return OpenedProtectedFile(entry, parent, name)
        except Exception:
            self.api.close_handle(output)
            raise

    def read_all(self, opened: OpenedProtectedFile, maximum: int) -> bytes:
        if opened.closed or not isinstance(maximum, int) or maximum < 0:
            raise HandleRelativeFileError("invalid protected-file read request")
        zero = ctypes.c_longlong(0)
        if not self.api.kernel32.SetFilePointerEx(
            opened.entry.handle, zero, None, FILE_BEGIN
        ):
            self.api._raise_win32("SetFilePointerEx(read start)")
        chunks = []
        total = 0
        while True:
            buffer = ctypes.create_string_buffer(min(CHUNK_SIZE, maximum - total + 1))
            count = wintypes.DWORD()
            if not self.api.kernel32.ReadFile(opened.entry.handle, buffer, len(buffer),
                                               ctypes.byref(count), None):
                self.api._raise_win32("ReadFile(protected handle)")
            if count.value == 0:
                break
            total += int(count.value)
            if total > maximum:
                raise HandleRelativeFileError("protected file exceeds its size limit")
            chunks.append(buffer.raw[:count.value])
        return b"".join(chunks)

    def write_all(self, opened: OpenedProtectedFile, data: bytes) -> None:
        if opened.closed or self.acl_verifier is None:
            raise HandleRelativeFileError("a handle-based ACL verifier is required before writes")
        if not isinstance(data, bytes):
            raise HandleRelativeFileError("protected data must be bytes")
        # No credential byte is written before this handle-based authorization.
        self.acl_verifier(opened.entry)
        zero = ctypes.c_longlong(0)
        if not self.api.kernel32.SetFilePointerEx(
            opened.entry.handle, zero, None, FILE_BEGIN
        ):
            self.api._raise_win32("SetFilePointerEx(write start)")
        offset = 0
        while offset < len(data):
            piece = data[offset:offset + CHUNK_SIZE]
            buffer = ctypes.create_string_buffer(piece, len(piece))
            count = wintypes.DWORD()
            if not self.api.kernel32.WriteFile(opened.entry.handle, buffer, len(piece),
                                                ctypes.byref(count), None):
                self.api._raise_win32("WriteFile(protected handle)")
            if count.value <= 0:
                raise HandleRelativeFileError("protected handle write made no progress")
            offset += int(count.value)
        end_of_file = ctypes.c_longlong(len(data))
        if not self.api.kernel32.SetFileInformationByHandle(
            opened.entry.handle, FILE_END_OF_FILE_INFO_CLASS,
            ctypes.byref(end_of_file), ctypes.sizeof(end_of_file)
        ):
            self.api._raise_win32("SetFileInformationByHandle(FileEndOfFileInfo)")
        if not self.api.kernel32.FlushFileBuffers(opened.entry.handle):
            self.api._raise_win32("FlushFileBuffers(protected handle)")

    def rename(self, opened: OpenedProtectedFile, new_name: str, *, replace: bool) -> None:
        if opened.closed:
            raise HandleRelativeFileError("protected file handle is closed")
        if not isinstance(replace, bool):
            raise HandleRelativeFileError("rename must specify an explicit replace boolean")
        self._component(new_name)
        encoded = new_name.encode("utf-16-le")
        # FILE_RENAME_INFO: BOOLEAN, aligned HANDLE, DWORD byte length, WCHAR name[].
        offset = ctypes.sizeof(wintypes.BOOL)
        handle_offset = (offset + ctypes.sizeof(wintypes.HANDLE) - 1) & ~(ctypes.sizeof(wintypes.HANDLE) - 1)
        length_offset = handle_offset + ctypes.sizeof(wintypes.HANDLE)
        name_offset = length_offset + ctypes.sizeof(wintypes.DWORD)
        raw = ctypes.create_string_buffer(name_offset + len(encoded) + ctypes.sizeof(wintypes.WCHAR))
        ctypes.c_ubyte.from_buffer(raw, 0).value = 1 if replace else 0
        ctypes.c_void_p.from_buffer(raw, handle_offset).value = ctypes.cast(opened.parent.handle, ctypes.c_void_p).value
        ctypes.c_uint32.from_buffer(raw, length_offset).value = len(encoded)
        ctypes.memmove(ctypes.addressof(raw) + name_offset, encoded, len(encoded))
        iosb = _IO_STATUS_BLOCK()
        status = int(self.api.ntdll.NtSetInformationFile(
            opened.entry.handle, ctypes.byref(iosb), raw, len(raw),
            FILE_RENAME_INFORMATION_CLASS,
        ))
        if status < 0:
            self.api._raise_nt("NtSetInformationFile(FileRenameInformation)", status)
        opened.name = new_name

    def delete(self, opened: OpenedProtectedFile) -> None:
        if opened.closed:
            raise HandleRelativeFileError("protected file handle is closed")
        disposition = ctypes.c_ubyte(1)
        if not self.api.kernel32.SetFileInformationByHandle(
            opened.entry.handle, FILE_DISPOSITION_INFO_CLASS,
            ctypes.byref(disposition), ctypes.sizeof(disposition)
        ):
            self.api._raise_win32("SetFileInformationByHandle(FileDispositionInfo)")

    def close(self, opened: OpenedProtectedFile) -> None:
        if opened.closed:
            return
        self.api.close_handle(opened.entry.handle)
        opened.closed = True
