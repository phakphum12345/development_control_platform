"""Windows NTFS handle-backed storage for protected DCP bootstrap state.

Every production file operation is relative to one retained directory handle.
There is deliberately no pathname fallback in this module.
"""
from __future__ import annotations

import ctypes
import os
import re
import secrets
from ctypes import wintypes
from dataclasses import dataclass

from tools.local_runner_agent.windows_psec_acl_handles import (
    FILE_ADD_FILE,
    FILE_ATTRIBUTE_REPARSE_POINT,
    FILE_ATTRIBUTE_DIRECTORY,
    FILE_SHARE_READ,
    FILE_SHARE_WRITE,
    FILE_SHARE_DELETE,
    _WindowsHandleAclApi,
)
from tools.local_runner_agent.windows_psec_acl import WindowsPsecAclError
from tools.local_runner_agent.windows_handle_relative_file_ops import (
    WindowsHandleRelativeFileOps,
    OpenedProtectedFile,
    FILE_READ_DATA,
    FILE_WRITE_DATA,
)


TOKEN_QUERY = 0x0008
TOKEN_USER_CLASS = 1
LOCKFILE_EXCLUSIVE_LOCK = 0x00000002
OWNER_SECURITY_INFORMATION = 0x00000001
SE_FILE_OBJECT = 1
LOCK_BYTES = 1
BROAD_SIDS = {
    "WD", "AU", "BU", "AN", "IU", "NU", "S-1-1-0",
    "S-1-5-11", "S-1-5-32-545", "S-1-5-7", "S-1-5-4",
}
_ALLOWED_SIDS = {"SY", "BA"}
_ALLOWED_ACE_SIDS = _ALLOWED_SIDS | {"OW"}
_SID_ALIASES = {"S-1-5-18": "SY", "S-1-5-32-544": "BA", "S-1-3-4": "OW"}

def _is_local_administrator_identity(user_sid: str, account_domain: str, computer_name: str) -> bool:
    """Match SDDL LA only to this computer's local SAM Administrator (RID 500)."""
    parts = user_sid.upper().split("-") if isinstance(user_sid, str) else []
    return (
        len(parts) == 8
        and parts[:3] == ["S", "1", "5"]
        and parts[3] == "21"
        and parts[-1] == "500"
        and isinstance(account_domain, str)
        and isinstance(computer_name, str)
        and bool(account_domain)
        and bool(computer_name)
        and account_domain.casefold() == computer_name.casefold()
    )



class WindowsProtectedStateError(WindowsPsecAclError):
    """Fail-closed error for handle-backed protected bootstrap state."""


class _SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Sid", wintypes.LPVOID), ("Attributes", wintypes.DWORD)]


class _TOKEN_USER(ctypes.Structure):
    _fields_ = [("User", _SID_AND_ATTRIBUTES)]


class _OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_void_p),
        ("InternalHigh", ctypes.c_void_p),
        ("Offset", wintypes.DWORD),
        ("OffsetHigh", wintypes.DWORD),
        ("hEvent", wintypes.HANDLE),
    ]


@dataclass(frozen=True)
class WindowsProtectedPath:
    session: "WindowsProtectedStateSession"
    name: str

    def unlink(self, missing_ok: bool = False) -> None:
        self.session.delete_file(self.name, missing_ok=missing_ok)


def prepare_private_state_directory(directory, protected_names) -> None:
    """Apply a least-privilege DACL through retained handles before bootstrap writes."""
    if os.name != "nt":
        raise WindowsProtectedStateError("private Windows directory preparation requires Windows NTFS")
    api = _WindowsHandleAclApi()
    chain = []
    parent = None
    try:
        chain = api.open_ancestor_chain(os.path.abspath(os.fspath(directory)))
        if len(chain) < 2:
            raise WindowsProtectedStateError("protected state directory must not be a volume root")
        final = chain[-1]
        parent_name = os.path.basename(os.path.normpath(os.fspath(directory)))
        parent = api.open_child(
            chain[-2], parent_name,
            is_directory=True,
            expected_file_id=final.file_id,
            write_dac=True,
            extra_access=FILE_ADD_FILE,
        )
        verifier = object.__new__(WindowsProtectedStateSession)
        verifier.api = api
        verifier.user_sid = verifier._current_user_sid()

        # Restrict the directory first; new descendants inherit only these principals.
        api.replace_private_dacl(parent, verifier.user_sid)
        verifier.verify_private_acl(parent)

        protected = {name.casefold() for name in protected_names}
        temporary_patterns = [
            re.compile(r"^\." + re.escape(name) + r"\.[0-9a-f]{32}\.tmp$", re.IGNORECASE)
            for name in protected_names
        ]
        for item in api.enumerate_directory(parent):
            candidate = item.name.casefold()
            is_protected = candidate in protected or any(
                pattern.fullmatch(item.name) for pattern in temporary_patterns
            )
            if not is_protected:
                continue
            if item.attributes & (FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_DIRECTORY):
                raise WindowsProtectedStateError(
                    f"protected bootstrap entry is not a regular file: {item.name}"
                )
            handle = api.open_child(
                parent, item.name, is_directory=False,
                expected_file_id=item.file_id, write_dac=True,
            )
            try:
                api.replace_private_dacl(handle, verifier.user_sid)
                verifier.verify_private_acl(handle)
            finally:
                api.close_handle(handle.handle)
    finally:
        if parent is not None:
            api.close_handle(parent.handle)
        for item in reversed(chain):
            api.close_handle(item.handle)


class WindowsProtectedStateSession:
    """Locked transaction session rooted at a retained, verified NTFS directory."""

    def __init__(self, directory, lock_name: str):
        if os.name != "nt":
            raise WindowsProtectedStateError("Windows protected state requires Windows NTFS")
        self.directory_path = os.path.abspath(os.fspath(directory))
        self.lock_name = lock_name
        self.api = _WindowsHandleAclApi()
        self.chain = []
        self.parent = None
        self.lock_file: OpenedProtectedFile | None = None
        self.overlapped = _OVERLAPPED()
        self.locked = False
        self.closed = False
        self.user_sid = self._current_user_sid()
        self.ops = WindowsHandleRelativeFileOps(
            api=self.api, acl_verifier=self.verify_private_acl
        )
        try:
            self.chain = self.api.open_ancestor_chain(self.directory_path)
            if len(self.chain) < 2:
                raise WindowsProtectedStateError("protected state directory must not be a volume root")
            final = self.chain[-1]
            parent_name = os.path.basename(os.path.normpath(self.directory_path))
            self.parent = self.api.open_child(
                self.chain[-2], parent_name,
                is_directory=True,
                expected_file_id=final.file_id,
                write_dac=False,
                extra_access=FILE_ADD_FILE,
            )
            self.verify_private_acl(self.parent)
        except Exception:
            self._close_handles()
            raise

    def _current_user_sid(self) -> str:
        advapi = self.api.advapi32
        kernel = self.api.kernel32
        advapi.OpenProcessToken.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)
        ]
        advapi.OpenProcessToken.restype = wintypes.BOOL
        advapi.GetTokenInformation.argtypes = [
            wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        ]
        advapi.GetTokenInformation.restype = wintypes.BOOL
        advapi.ConvertSidToStringSidW.argtypes = [
            wintypes.LPVOID, ctypes.POINTER(wintypes.LPWSTR)
        ]
        advapi.ConvertSidToStringSidW.restype = wintypes.BOOL
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle.restype = wintypes.BOOL

        token = wintypes.HANDLE()
        if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(token)):
            self.api._raise_win32("OpenProcessToken")
        try:
            required = wintypes.DWORD()
            advapi.GetTokenInformation(token, TOKEN_USER_CLASS, None, 0, ctypes.byref(required))
            if required.value <= 0 or required.value > 64 * 1024:
                raise WindowsProtectedStateError("current process token user SID size is invalid")
            buffer = ctypes.create_string_buffer(required.value)
            if not advapi.GetTokenInformation(
                token, TOKEN_USER_CLASS, buffer, required.value, ctypes.byref(required)
            ):
                self.api._raise_win32("GetTokenInformation(TokenUser)")
            user = ctypes.cast(buffer, ctypes.POINTER(_TOKEN_USER)).contents
            rendered = wintypes.LPWSTR()
            if not advapi.ConvertSidToStringSidW(user.User.Sid, ctypes.byref(rendered)):
                self.api._raise_win32("ConvertSidToStringSidW(current user)")
            try:
                return rendered.value
            finally:
                if rendered:
                    self.api.kernel32.LocalFree(rendered)
        finally:
            kernel.CloseHandle(token)

    def _owner_sid(self, entry) -> str:
        owner = wintypes.LPVOID()
        group = wintypes.LPVOID()
        dacl = wintypes.LPVOID()
        sacl = wintypes.LPVOID()
        descriptor = wintypes.LPVOID()
        result = self.api.advapi32.GetSecurityInfo(
            entry.handle, SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION,
            ctypes.byref(owner), ctypes.byref(group), ctypes.byref(dacl),
            ctypes.byref(sacl), ctypes.byref(descriptor),
        )
        if result != 0 or not owner:
            raise WindowsProtectedStateError(
                f"protected object owner SID is unavailable: {entry.path}"
            )
        rendered = wintypes.LPWSTR()
        try:
            if not self.api.advapi32.ConvertSidToStringSidW(owner, ctypes.byref(rendered)):
                self.api._raise_win32("ConvertSidToStringSidW(file owner)")
            return rendered.value or ""
        finally:
            if rendered:
                self.api.kernel32.LocalFree(rendered)
            if descriptor:
                self.api.kernel32.LocalFree(descriptor)

    def _current_user_is_local_administrator(self) -> bool:
        """Return true only when the token SID belongs to this machine's local RID-500 account."""

        # NameSamCompatible returns DOMAIN\\account. For a local SAM account,
        # DOMAIN is this computer name; a domain RID-500 account must not match.
        try:
            secur32 = ctypes.WinDLL("secur32.dll", use_last_error=True)
            get_user_name = secur32.GetUserNameExW
            get_user_name.argtypes = [ctypes.c_int, wintypes.LPWSTR, ctypes.POINTER(wintypes.ULONG)]
            get_user_name.restype = wintypes.BOOL
            required = wintypes.ULONG(0)
            get_user_name(2, None, ctypes.byref(required))  # NameSamCompatible
            if required.value < 3 or required.value > 32768:
                return False
            account = ctypes.create_unicode_buffer(required.value)
            if not get_user_name(2, account, ctypes.byref(required)):
                return False

            computer_buffer = ctypes.create_unicode_buffer(256)
            computer_length = wintypes.DWORD(len(computer_buffer))
            get_computer_name = self.api.kernel32.GetComputerNameW
            get_computer_name.argtypes = [
                wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
            ]
            get_computer_name.restype = wintypes.BOOL
            if not get_computer_name(computer_buffer, ctypes.byref(computer_length)):
                return False
            domain, separator, _account_name = account.value.partition("\\")
            return bool(separator) and _is_local_administrator_identity(
                self.user_sid, domain, computer_buffer.value
            )
        except (AttributeError, OSError, ValueError):
            return False

    def verify_private_acl(self, entry) -> None:
        """Require a present DACL restricted to the current user, SYSTEM and Administrators."""
        self.api.snapshot_dacl(entry)
        owner_sid = self._owner_sid(entry).upper()
        owner_principal = _SID_ALIASES.get(owner_sid, owner_sid)
        if owner_principal not in (_ALLOWED_SIDS | {self.user_sid.upper()}):
            raise WindowsProtectedStateError(
                f"protected object owner is not an approved principal: {entry.path}"
            )
        sddl = self.api.read_sddl(entry)

        seen = set()
        aces = re.findall(r"\(([^()]*)\)", sddl)
        if not aces:
            raise WindowsProtectedStateError(f"protected object DACL has no explicit ACEs: {entry.path}")
        for ace in aces:
            fields = ace.split(";")
            if len(fields) != 6:
                raise WindowsProtectedStateError(f"protected object DACL contains an unsupported ACE: {entry.path}")
            ace_type, flags, rights, _object_guid, _inherit_guid, sid = fields
            # INHERIT_ONLY ACEs apply only to descendants, never this object.
            # They must not satisfy the current object's required-principal check.
            if "IO" in flags.upper():
                raise WindowsProtectedStateError(
                    f"protected object DACL contains an inherit-only ACE: {entry.path}"
                )
            sid_upper = sid.upper()
            # SDDL may abbreviate the current user's actual local RID-500 SID as LA.
            # Accept that alias only after independently confirming the token SID and
            # local SAM domain; never treat LA as a generic current-user alias.
            if sid_upper == "LA" and self._current_user_is_local_administrator():
                sid_principal = self.user_sid.upper()
            else:
                sid_principal = _SID_ALIASES.get(sid_upper, sid_upper)
            if sid_principal in BROAD_SIDS:
                raise WindowsProtectedStateError(f"protected object DACL contains broad principal {sid}; user_sid={self.user_sid}; DACL={sddl!r}; object={entry.path}")
            if sid_principal not in _ALLOWED_ACE_SIDS and sid_principal != self.user_sid.upper():
                raise WindowsProtectedStateError(f"protected object DACL contains unapproved principal {sid}; DACL={sddl!r}; object={entry.path}")
            if ace_type != "A" or rights.upper() not in {"FA", "GA", "0X001F01FF"}:
                raise WindowsProtectedStateError(f"protected object DACL is not a full-control allow ACE: {entry.path}")
            seen.add(sid_principal)
        required = _ALLOWED_SIDS | {self.user_sid.upper()}
        if not required.issubset(seen):
            raise WindowsProtectedStateError(f"protected object DACL is missing a required principal: {entry.path}")

    def __truediv__(self, name: str) -> WindowsProtectedPath:
        if not isinstance(name, str) or not name:
            raise WindowsProtectedStateError("protected filename is invalid")
        self.api._validate_component(name)
        return WindowsProtectedPath(self, name)

    def __enter__(self):
        try:
            self._acquire_lock()
            return self
        except Exception:
            self.close()
            raise

    def __exit__(self, exc_type, exc, traceback):
        self.close()
        return False

    def _find(self, name: str):
        matches = [
            item for item in self.api.enumerate_directory(self.parent)
            if name.casefold() in {item.name.casefold(), item.short_name.casefold()}
        ]
        if len(matches) > 1:
            raise WindowsProtectedStateError(f"protected directory entry is ambiguous: {name}")
        return matches[0] if matches else None

    def _open_existing(self, name: str, access: int) -> OpenedProtectedFile | None:
        item = self._find(name)
        if item is None:
            return None
        if item.attributes & FILE_ATTRIBUTE_REPARSE_POINT:
            raise WindowsProtectedStateError(f"protected file is a reparse point: {name}")
        if item.attributes & FILE_ATTRIBUTE_DIRECTORY:
            raise WindowsProtectedStateError(f"protected file is a directory: {name}")
        opened = self.ops.open_file(
            self.parent, name, access=access,
            expected_file_id=item.file_id, create_new=False,
        )
        try:
            self.verify_private_acl(opened.entry)
            return opened
        except Exception:
            self.ops.close(opened)
            raise

    def _create_new(self, name: str, access: int) -> OpenedProtectedFile:
        opened = self.ops.open_file(
            self.parent, name, access=access,
            expected_file_id=None, create_new=True,
        )
        try:
            self.verify_private_acl(opened.entry)
            return opened
        except Exception:
            try:
                self.ops.delete(opened)
            finally:
                self.ops.close(opened)
            raise

    def _acquire_lock(self) -> None:
        self.api.kernel32.LockFileEx.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
            wintypes.DWORD, ctypes.POINTER(_OVERLAPPED),
        ]
        self.api.kernel32.LockFileEx.restype = wintypes.BOOL
        self.api.kernel32.UnlockFileEx.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
            ctypes.POINTER(_OVERLAPPED),
        ]
        self.api.kernel32.UnlockFileEx.restype = wintypes.BOOL

        self.lock_file = self._open_existing(
            self.lock_name, FILE_READ_DATA | FILE_WRITE_DATA
        )
        if self.lock_file is None:
            try:
                self.lock_file = self._create_new(
                    self.lock_name, FILE_READ_DATA | FILE_WRITE_DATA
                )
            except WindowsPsecAclError:
                # Another process may have created the lock after our enumeration.
                self.lock_file = self._open_existing(
                    self.lock_name, FILE_READ_DATA | FILE_WRITE_DATA
                )
                if self.lock_file is None:
                    raise
        # Acquire the byte-range lock before touching lock-file contents. A
        # concurrent opener must wait here; reading before LockFileEx races with
        # another process holding the byte range and yields ERROR_LOCK_VIOLATION.
        if not self.api.kernel32.LockFileEx(
            self.lock_file.entry.handle, LOCKFILE_EXCLUSIVE_LOCK, 0,
            LOCK_BYTES, 0, ctypes.byref(self.overlapped),
        ):
            self.api._raise_win32("LockFileEx(protected transaction lock)")
        self.locked = True
        existing = self.ops.read_all(self.lock_file, 1)
        if not existing:
            self.ops.write_all(self.lock_file, b"\0")
        elif len(existing) != 1:
            raise WindowsProtectedStateError("protected transaction lock has an invalid size")

    def assert_regular_or_missing(self, name: str, label: str) -> None:
        opened = self._open_existing(name, FILE_READ_DATA)
        if opened is not None:
            self.ops.close(opened)

    def assert_private_acl(self, name: str, label: str) -> None:
        opened = self._open_existing(name, FILE_READ_DATA)
        if opened is not None:
            self.ops.close(opened)

    def read_file(self, name: str, maximum: int, label: str) -> bytes | None:
        opened = self._open_existing(name, FILE_READ_DATA)
        if opened is None:
            return None
        try:
            return self.ops.read_all(opened, maximum)
        finally:
            self.ops.close(opened)

    def delete_file(self, name: str, *, missing_ok: bool = False) -> None:
        opened = self._open_existing(name, FILE_READ_DATA)
        if opened is None:
            if missing_ok:
                return
            raise WindowsProtectedStateError(f"protected file is missing: {name}")
        try:
            self.ops.delete(opened)
        finally:
            self.ops.close(opened)

    def atomic_write(self, name: str, data: bytes | None, maximum: int, label: str) -> None:
        if data is None:
            self.delete_file(name, missing_ok=True)
            return
        if not isinstance(data, bytes) or len(data) > maximum:
            raise WindowsProtectedStateError(f"new {label} exceeds its size limit")
        temporary = f".{name}.{secrets.token_hex(16)}.tmp"
        opened = self._create_new(temporary, FILE_READ_DATA | FILE_WRITE_DATA)
        published_by_handle = False
        try:
            self.ops.write_all(opened, data)
            # Replace is a single handle-relative NTFS rename. The target is never
            # opened or followed by pathname; reparse targets are replaced, not traversed.
            self.ops.rename(opened, name, replace=True)
            published_by_handle = True
            published = self._open_existing(name, FILE_READ_DATA)
            if published is None:
                raise WindowsProtectedStateError(f"published {label} could not be reopened")
            try:
                if published.entry.file_id != opened.entry.file_id:
                    raise WindowsProtectedStateError(f"published {label} identity changed")
            finally:
                self.ops.close(published)
        except Exception:
            # Before publication, remove only the exact temporary object handle.
            # After publication, retain evidence for journal recovery rather than
            # deleting an object whose name may have changed concurrently.
            if not published_by_handle:
                try:
                    self.ops.delete(opened)
                except Exception:
                    pass
            raise
        finally:
            self.ops.close(opened)

    def _close_handles(self) -> None:
        errors = []
        if self.lock_file is not None:
            try:
                self.ops.close(self.lock_file)
            except Exception as exc:
                errors.append(str(exc))
            self.lock_file = None
        for item in reversed(self.chain):
            try:
                self.api.close_handle(item.handle)
            except Exception as exc:
                errors.append(str(exc))
        self.chain = []
        if self.parent is not None:
            try:
                self.api.close_handle(self.parent.handle)
            except Exception as exc:
                errors.append(str(exc))
            self.parent = None
        if errors:
            raise WindowsProtectedStateError("protected state handle cleanup failed: " + "; ".join(errors))

    def close(self) -> None:
        if self.closed:
            return
        errors = []
        if self.locked and self.lock_file is not None:
            if not self.api.kernel32.UnlockFileEx(
                self.lock_file.entry.handle, 0, LOCK_BYTES, 0,
                ctypes.byref(self.overlapped),
            ):
                errors.append("UnlockFileEx(protected transaction lock) failed")
            else:
                self.locked = False
        try:
            self._close_handles()
        except Exception as exc:
            errors.append(str(exc))
        self.closed = True
        if errors:
            raise WindowsProtectedStateError("; ".join(errors))
