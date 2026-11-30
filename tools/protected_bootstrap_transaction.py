"""Crash-recoverable transaction for local DCP Runner credentials and Gateway settings.

The journal is the protected backup: it contains both prior file images and both
intended file images, each SHA-256-bound. Every supported writer and reader must
use this module so the shared inter-process lock covers recovery and the pair read.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import getpass
import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import sys
from pathlib import Path
from typing import Iterator

from tools.windows_protected_state import (
    WindowsProtectedPath,
    WindowsProtectedStateSession,
    prepare_private_state_directory,
)
from tools.local_runner_agent.windows_psec_acl import WindowsPsecAclError

FILES = ("runner-tokens.json", "gateway-local-settings.json")
JOURNAL = ".dcp-protected-bootstrap.transaction.json"
LOCK = ".dcp-protected-bootstrap.lock"
MAX_RUNNER_BYTES = 64 * 1024
MAX_SETTINGS_BYTES = 16 * 1024
MAX_JOURNAL_BYTES = 512 * 1024
STATES = {"PREPARED", "COMMITTING", "COMMITTED", "RECOVERY_REQUIRED"}


class TransactionError(RuntimeError):
    """Fail-closed error that deliberately excludes protected file contents."""


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


_WORKER_ID = re.compile(r"[A-Za-z0-9_.:-]{1,100}\Z")
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}\Z")


def _validate_runner_tokens(value: object, *, allow_empty: bool) -> dict:
    if not isinstance(value, dict) or len(value) > 16 or (not allow_empty and not value):
        raise TransactionError("Runner token map must contain 1..16 worker credentials")
    tokens = []
    for worker_id, token in value.items():
        if (
            not isinstance(worker_id, str)
            or _WORKER_ID.fullmatch(worker_id) is None
            or not isinstance(token, str)
            or not 32 <= len(token) <= 256
        ):
            raise TransactionError("Runner token map contains an invalid worker credential")
        tokens.append(token)
    if len(tokens) != len(set(tokens)):
        raise TransactionError("Runner credentials must be unique per worker")
    return value


def _validate_gateway_settings(value: object) -> dict | None:
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != {"allowed_repositories"}:
        raise TransactionError("Gateway settings must contain only allowed_repositories")
    repositories = value.get("allowed_repositories")
    if not isinstance(repositories, list) or len(repositories) > 20:
        raise TransactionError("Gateway repository allowlist must contain at most 20 entries")
    normalized = set()
    for repository in repositories:
        if (
            not isinstance(repository, str)
            or _REPOSITORY.fullmatch(repository) is None
            or any(part in (".", "..") for part in repository.split("/"))
            or repository.casefold() in normalized
        ):
            raise TransactionError("Gateway repository allowlist contains an invalid or duplicate entry")
        normalized.add(repository.casefold())
    return value


def _is_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    attrs = getattr(info, "st_file_attributes", 0)
    flag = getattr(__import__("stat"), "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return path.is_symlink() or bool(attrs & flag)


def _assert_regular_or_missing(path: Path, label: str) -> None:
    if isinstance(path, WindowsProtectedPath):
        try:
            path.session.assert_regular_or_missing(path.name, label)
        except WindowsPsecAclError as exc:
            raise TransactionError(str(exc)) from exc
        return
    if _is_reparse(path):
        raise TransactionError(f"{label} must not be a symlink or reparse point")
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if not path.is_file() or not info:
        raise TransactionError(f"{label} must be a regular file")
    if path.stat().st_size > MAX_JOURNAL_BYTES and path.name == JOURNAL:
        raise TransactionError("Transaction journal exceeds its size limit")


def _assert_private_acl(path: Path, label: str) -> None:
    if isinstance(path, WindowsProtectedPath):
        try:
            path.session.assert_private_acl(path.name, label)
        except WindowsPsecAclError as exc:
            raise TransactionError(str(exc)) from exc
        return
    if os.name != "nt":
        try:
            mode = path.stat().st_mode & 0o777
        except OSError as exc:
            raise TransactionError(f"Cannot inspect {label} permissions") from exc
        if mode & 0o077:
            raise TransactionError(f"{label} has permissions broader than owner-only")
        return

    try:
        result = subprocess.run(
            ["icacls.exe", str(path)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise TransactionError(f"Cannot inspect {label} ACL") from exc
    output = result.stdout + result.stderr
    if result.returncode != 0 or any(
        marker.casefold() in output.casefold()
        for marker in ("Everyone", "Authenticated Users", r"BUILTIN\Users")
    ):
        raise TransactionError(f"{label} has a broad or unverifiable ACL")


def _restrict_acl(path: Path) -> None:
    if os.name != "nt":
        try:
            path.chmod(0o600)
        except OSError as exc:
            raise TransactionError("Cannot restrict protected file permissions") from exc
        _assert_private_acl(path, "protected file")
        return

    domain = os.getenv("USERDOMAIN", "")
    username = os.getenv("USERNAME") or getpass.getuser()
    identity = f"{domain}\\{username}" if domain else username
    try:
        result = subprocess.run(
            [
                "icacls.exe", str(path), "/inheritance:r", "/grant:r",
                f"{identity}:(F)", "*S-1-5-18:(F)", "*S-1-5-32-544:(F)",
            ],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise TransactionError("Cannot establish a restricted protected-file ACL") from exc
    if result.returncode != 0:
        raise TransactionError("Cannot establish a restricted protected-file ACL")
    _assert_private_acl(path, "protected file")


def _check_directory(directory: Path) -> Path:
    if os.name == "nt":
        raise TransactionError("Windows protected state requires a retained directory handle")
    try:
        directory = Path(os.path.abspath(directory))
        info = directory.lstat()
    except OSError as exc:
        raise TransactionError("Local DCP data directory is unavailable") from exc
    attrs = getattr(info, "st_file_attributes", 0)
    if directory.is_symlink() or bool(attrs & 0x400) or not directory.is_dir():
        raise TransactionError("Local DCP data directory is not a regular directory")
    _assert_private_acl(directory, "Local DCP data directory")
    return directory


@contextlib.contextmanager
def protected_state_lock(directory: Path) -> Iterator[Path]:
    """Serialize the writer and all readers across processes."""
    if os.name == "nt":
        try:
            with WindowsProtectedStateSession(directory, LOCK) as session:
                yield session
        except WindowsPsecAclError as exc:
            raise TransactionError(str(exc)) from exc
        return

    directory = _check_directory(directory)
    lock_path = directory / LOCK
    _assert_regular_or_missing(lock_path, "Transaction lock")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(lock_path, flags, 0o600)
    except OSError as exc:
        raise TransactionError("Cannot open protected transaction lock safely") from exc
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode):
            raise TransactionError("Protected transaction lock must be a regular file")
        try:
            current = lock_path.lstat()
        except OSError:
            raise TransactionError("Protected transaction lock changed during open") from None
        if (
            stat.S_ISLNK(current.st_mode)
            or getattr(current, "st_file_attributes", 0) & 0x400
            or not os.path.samestat(opened, current)
        ):
            raise TransactionError("Protected transaction lock changed during open")
        # The parent directory is already restricted; verify inherited lock-file
        # ACLs instead of mutating them while another process may hold the lock.
        _assert_private_acl(lock_path, "protected transaction lock")
        if os.name == "nt":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_END)
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"\0")
                os.fsync(fd)
            os.lseek(fd, 0, os.SEEK_SET)
            try:
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            except OSError as exc:
                raise TransactionError("Cannot acquire protected transaction lock") from exc
            try:
                yield directory
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield directory
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def _safe_read(path: Path, maximum: int, label: str) -> bytes | None:
    if isinstance(path, WindowsProtectedPath):
        try:
            return path.session.read_file(path.name, maximum, label)
        except WindowsPsecAclError as exc:
            raise TransactionError(str(exc)) from exc
    if os.name == "nt":
        raise TransactionError("Windows protected-file reads require a retained file handle")
    _assert_regular_or_missing(path, label)
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise TransactionError(f"Cannot inspect {label} safely") from exc
    if stat.S_ISLNK(before.st_mode) or getattr(before, "st_file_attributes", 0) & 0x400:
        raise TransactionError(f"{label} must not be a symlink or reparse point")
    if not stat.S_ISREG(before.st_mode):
        raise TransactionError(f"{label} must be a regular file")
    if before.st_size > maximum:
        raise TransactionError(f"{label} exceeds its size limit")
    _assert_private_acl(path, label)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise TransactionError(f"Cannot safely read {label}") from exc
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode):
            raise TransactionError(f"{label} must be a regular file")
        if opened.st_size > maximum:
            raise TransactionError(f"{label} exceeds its size limit")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(maximum + 1)
        after = os.fstat(fd)
        if len(data) > maximum or after.st_size > maximum:
            raise TransactionError(f"{label} exceeds its size limit")
        try:
            current = path.lstat()
        except OSError:
            raise TransactionError(f"{label} changed while it was being read") from None
        if (
            stat.S_ISLNK(current.st_mode)
            or getattr(current, "st_file_attributes", 0) & 0x400
            or not os.path.samestat(opened, current)
        ):
            raise TransactionError(f"{label} changed while it was being read")
    finally:
        os.close(fd)
    _assert_private_acl(path, label)
    return data


def _digest(data: bytes | None) -> str | None:
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _snapshot(data: bytes | None) -> dict:
    return {
        "exists": data is not None,
        "sha256": _digest(data),
        "data_b64": base64.b64encode(data).decode("ascii") if data is not None else None,
    }


def _decode_snapshot(snapshot: dict, label: str) -> bytes | None:
    if not isinstance(snapshot, dict) or set(snapshot) != {"exists", "sha256", "data_b64"}:
        raise TransactionError(f"Transaction journal has an invalid {label} snapshot")
    if snapshot["exists"] is False:
        if snapshot["sha256"] is not None or snapshot["data_b64"] is not None:
            raise TransactionError(f"Transaction journal has an invalid absent {label} snapshot")
        return None
    if snapshot["exists"] is not True or not isinstance(snapshot["data_b64"], str):
        raise TransactionError(f"Transaction journal has an invalid {label} snapshot")
    try:
        data = base64.b64decode(snapshot["data_b64"], validate=True)
    except (ValueError, TypeError):
        raise TransactionError(f"Transaction journal has invalid {label} backup data") from None
    maximum = MAX_RUNNER_BYTES if FILES[0] in label else MAX_SETTINGS_BYTES
    if len(data) > maximum:
        raise TransactionError(f"Transaction journal {label} backup exceeds its size limit")
    if _digest(data) != snapshot["sha256"]:
        raise TransactionError(f"Transaction journal {label} backup digest mismatch")
    return data


def _atomic_write(path: Path, data: bytes | None, maximum: int, label: str) -> None:
    if isinstance(path, WindowsProtectedPath):
        try:
            path.session.atomic_write(path.name, data, maximum, label)
        except WindowsPsecAclError as exc:
            raise TransactionError(str(exc)) from exc
        return
    _assert_regular_or_missing(path, label)
    if data is None:
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            raise TransactionError(f"Cannot restore absent {label}") from exc
        return
    if len(data) > maximum:
        raise TransactionError(f"New {label} exceeds its size limit")
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(16)}.tmp")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = None
    try:
        fd = os.open(temporary, flags, 0o600)
        _restrict_acl(temporary)  # ACL/permissions are restricted before secret bytes are written.
        with os.fdopen(fd, "wb") as stream:
            fd = None
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        _assert_private_acl(temporary, "temporary protected file")
        _assert_regular_or_missing(path, label)
        os.replace(temporary, path)
        _assert_regular_or_missing(path, label)
        _assert_private_acl(path, label)
    except OSError as exc:
        raise TransactionError(f"Cannot atomically publish {label}") from exc
    finally:
        if fd is not None:
            os.close(fd)
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def _journal_path(directory: Path) -> Path:
    return directory / JOURNAL


def _save_journal(directory: Path, journal: dict) -> None:
    encoded = json.dumps(journal, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(encoded) > MAX_JOURNAL_BYTES:
        raise TransactionError("Transaction journal exceeds its size limit")
    _atomic_write(_journal_path(directory), encoded, MAX_JOURNAL_BYTES, "transaction journal")


def _load_journal(directory: Path) -> dict | None:
    path = _journal_path(directory)
    raw = _safe_read(path, MAX_JOURNAL_BYTES, "transaction journal")
    if raw is None:
        return None
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_json_object)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise TransactionError("Transaction journal is corrupt; preserve it for manual recovery") from None
    files = value.get("files") if isinstance(value, dict) else None
    if (
        not isinstance(value, dict)
        or value.get("version") != 1
        or value.get("state") not in STATES
        or not isinstance(files, dict)
        or set(files) != set(FILES)
        or not isinstance(value.get("transaction_id"), str)
        or not value["transaction_id"]
        or len(value["transaction_id"]) > 128
    ):
        raise TransactionError("Transaction journal schema is invalid; preserve it for manual recovery")
    for name in FILES:
        entry = files[name]
        if not isinstance(entry, dict) or set(entry) != {"original", "desired"}:
            raise TransactionError("Transaction journal file entry schema is invalid")
        _decode_snapshot(entry["original"], f"{name} original")
        _decode_snapshot(entry["desired"], f"{name} desired")
    return value


def _restore_originals(directory: Path, journal: dict) -> None:
    for name in FILES:
        original = _decode_snapshot(journal["files"][name]["original"], f"{name} original")
        _atomic_write(
            directory / name,
            original,
            MAX_RUNNER_BYTES if name == FILES[0] else MAX_SETTINGS_BYTES,
            name,
        )


def _verify_desired(directory: Path, journal: dict) -> None:
    for name in FILES:
        desired = _decode_snapshot(journal["files"][name]["desired"], f"{name} desired")
        actual = _safe_read(
            directory / name,
            MAX_RUNNER_BYTES if name == FILES[0] else MAX_SETTINGS_BYTES,
            name,
        )
        if _digest(actual) != _digest(desired):
            raise TransactionError(f"Committed transaction does not match expected {name} digest")


def _recover_locked(directory: Path) -> bool:
    journal = _load_journal(directory)
    if journal is None:
        return False
    state = journal["state"]
    if state == "RECOVERY_REQUIRED":
        raise TransactionError(
            "Protected bootstrap requires manual recovery; preserve the journal and backups"
        )
    if state == "COMMITTED":
        try:
            _verify_desired(directory, journal)
        except TransactionError:
            journal["state"] = "RECOVERY_REQUIRED"
            _save_journal(directory, journal)
            raise
        _journal_path(directory).unlink(missing_ok=True)
        return True

    try:
        _restore_originals(directory, journal)
    except Exception as exc:
        journal["state"] = "RECOVERY_REQUIRED"
        try:
            _save_journal(directory, journal)
        except Exception:
            pass
        raise TransactionError("Protected bootstrap recovery failed; journal and backups were retained") from exc
    _journal_path(directory).unlink(missing_ok=True)
    return True


def recover_pending_transaction(directory: Path) -> bool:
    with protected_state_lock(directory) as locked:
        return _recover_locked(locked)


def read_protected_state(directory: Path) -> dict:
    with protected_state_lock(directory) as locked:
        _recover_locked(locked)
        tokens = _safe_read(locked / FILES[0], MAX_RUNNER_BYTES, "Runner credential file")
        settings = _safe_read(locked / FILES[1], MAX_SETTINGS_BYTES, "Gateway settings file")
        try:
            token_value = json.loads(tokens.decode("utf-8"), object_pairs_hook=_unique_json_object) if tokens is not None else {}
            settings_value = json.loads(settings.decode("utf-8"), object_pairs_hook=_unique_json_object) if settings is not None else None
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            raise TransactionError("Protected Runner/Gateway JSON is invalid") from None
        _validate_runner_tokens(token_value, allow_empty=True)
        _validate_gateway_settings(settings_value)
        return {"runner_tokens": token_value, "gateway_settings": settings_value}


def commit_protected_state(directory: Path, runner_tokens: dict, gateway_settings: dict | None) -> None:
    _validate_runner_tokens(runner_tokens, allow_empty=False)
    _validate_gateway_settings(gateway_settings)
    token_bytes = json.dumps(runner_tokens, sort_keys=True, separators=(",", ":")).encode("utf-8")
    settings_bytes = (
        json.dumps(gateway_settings, sort_keys=True, separators=(",", ":")).encode("utf-8")
        if gateway_settings is not None else None
    )
    if len(token_bytes) > MAX_RUNNER_BYTES or (settings_bytes is not None and len(settings_bytes) > MAX_SETTINGS_BYTES):
        raise TransactionError("Protected Runner/Gateway state exceeds its size limit")

    with protected_state_lock(directory) as locked:
        _recover_locked(locked)
        desired = {FILES[0]: token_bytes, FILES[1]: settings_bytes}
        journal = {
            "version": 1,
            "transaction_id": secrets.token_hex(16),
            "state": "PREPARED",
            "files": {},
        }
        for name in FILES:
            maximum = MAX_RUNNER_BYTES if name == FILES[0] else MAX_SETTINGS_BYTES
            original = _safe_read(locked / name, maximum, name)
            if name == FILES[1] and settings_bytes is None:
                desired[name] = original
            journal["files"][name] = {
                "original": _snapshot(original),
                "desired": _snapshot(desired[name]),
            }

        _save_journal(locked, journal)
        journal["state"] = "COMMITTING"
        _save_journal(locked, journal)
        try:
            for name in FILES:
                maximum = MAX_RUNNER_BYTES if name == FILES[0] else MAX_SETTINGS_BYTES
                _atomic_write(locked / name, desired[name], maximum, name)
            _verify_desired(locked, journal)
            journal["state"] = "COMMITTED"
            _save_journal(locked, journal)
            _journal_path(locked).unlink(missing_ok=True)
        except BaseException as exc:
            try:
                _restore_originals(locked, journal)
                _journal_path(locked).unlink(missing_ok=True)
            except BaseException as recovery_exc:
                journal["state"] = "RECOVERY_REQUIRED"
                try:
                    _save_journal(locked, journal)
                except BaseException:
                    pass
                raise TransactionError(
                    "Protected bootstrap failed and rollback is incomplete; preserve the journal and backups"
                ) from recovery_exc
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            raise TransactionError("Protected bootstrap transaction failed; original state was restored") from exc


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Recover/read/commit protected DCP bootstrap state")
    parser.add_argument("command", choices=("prepare-directory", "recover", "read-state", "commit-state"))
    parser.add_argument("--directory", required=True)
    args = parser.parse_args()
    directory = Path(args.directory)
    try:
        if args.command == "prepare-directory":
            prepare_private_state_directory(directory, (*FILES, JOURNAL, LOCK))
            print("directory=secured")
        elif args.command == "recover":
            changed = recover_pending_transaction(directory)
            print("recovery=completed" if changed else "recovery=clean")
        elif args.command == "read-state":
            print(json.dumps(read_protected_state(directory), separators=(",", ":")))
        else:
            # Windows PowerShell 5.1 pipes native-command input with a UTF-8 BOM.
            # Decode with utf-8-sig so both PS 5.1 and BOM-less UTF-8 callers work.
            payload_text = sys.stdin.buffer.read().decode("utf-8-sig")
            payload = json.loads(payload_text, object_pairs_hook=_unique_json_object)
            if not isinstance(payload, dict) or set(payload) != {"runner_tokens", "gateway_settings"}:
                raise TransactionError("Protected bootstrap commit payload has an invalid schema")
            commit_protected_state(
                directory,
                payload["runner_tokens"],
                payload["gateway_settings"],
            )
            print("commit=completed")
    except (TransactionError, WindowsPsecAclError, OSError, ValueError) as exc:
        print(f"protected-bootstrap-error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
