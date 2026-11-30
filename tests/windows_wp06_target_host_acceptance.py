"""Run WP-06 protected-state acceptance on a real Windows NTFS host.

This harness uses disposable directories and synthetic credentials only. It never
reads, modifies, or deletes the user's real DCP credential/settings files.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

# The owner's embedded Python uses a ._pth isolation file. In that mode
# PYTHONPATH and the working directory are not reliable import roots. Resolve
# the checkout from this harness itself before importing repository packages.
_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from tools.protected_bootstrap_transaction import (
    FILES,
    JOURNAL,
    TransactionError,
    commit_protected_state,
    prepare_private_state_directory,
    read_protected_state,
)
from tools.windows_protected_state import (
    WindowsProtectedStateSession,
    WindowsProtectedStateError,
)


def _repository_head() -> str:
    """Read the exact checkout HEAD; never trust caller-supplied environment values."""
    repository_root = Path(__file__).resolve().parents[1]
    completed = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD"],
        cwd=str(repository_root), stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        encoding="utf-8", errors="replace", timeout=10,
        check=False, shell=False,
    )
    head = completed.stdout.strip().lower()
    if completed.returncode != 0 or len(head) != 40 or any(c not in "0123456789abcdef" for c in head):
        detail = completed.stderr.strip() or f"git exited with {completed.returncode}"
        raise RuntimeError(f"could not establish exact repository HEAD: {detail}")
    return head


def _volume_metadata(path: Path) -> dict:
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    get_volume = kernel.GetVolumeInformationW
    get_volume.argtypes = [
        wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR, wintypes.DWORD,
    ]
    get_volume.restype = wintypes.BOOL
    root = Path(path.anchor)
    volume_name = ctypes.create_unicode_buffer(261)
    filesystem = ctypes.create_unicode_buffer(261)
    serial = wintypes.DWORD()
    maximum_component = wintypes.DWORD()
    flags = wintypes.DWORD()
    if not get_volume(
        str(root), volume_name, len(volume_name), ctypes.byref(serial),
        ctypes.byref(maximum_component), ctypes.byref(flags),
        filesystem, len(filesystem),
    ):
        raise OSError(ctypes.get_last_error(), "GetVolumeInformationW failed", str(root))
    return {
        "root": str(root),
        "volume_label": volume_name.value,
        "volume_serial_hex": f"{serial.value:08X}",
        "filesystem": filesystem.value,
        "maximum_component_length": int(maximum_component.value),
        "filesystem_flags_hex": f"{flags.value:08X}",
    }


def _reject_unsafe_parent(parent: Path) -> None:
    resolved = parent.resolve(strict=True)
    if not resolved.is_dir():
        raise ValueError("acceptance parent must be an existing directory")
    denied = [
        os.environ.get("USERPROFILE"),
        os.environ.get("PROGRAMDATA"),
        os.environ.get("PUBLIC"),
        tempfile.gettempdir(),
        str(Path(os.environ["SYSTEMROOT"]) / "Temp") if os.environ.get("SYSTEMROOT") else None,
    ]
    import ntpath
    candidate = ntpath.normcase(ntpath.normpath(str(resolved)))
    for item in denied:
        if not item:
            continue
        try:
            other = ntpath.normcase(ntpath.normpath(str(Path(item).resolve(strict=True))))
            common = ntpath.commonpath((candidate, other))
        except (OSError, ValueError):
            continue
        if common == candidate or common == other:
            raise ValueError(f"acceptance parent overlaps a denied root: {item}")


def _run_unit_acceptance() -> dict:
    # The repository's tests/ directory intentionally has no __init__.py.
    # Import the two test modules as top-level modules from tests/ instead of
    # using tests.<module>, which can resolve to an unrelated installed package.
    test_runner = (
        "import pathlib, sys, unittest\n"
        "root = pathlib.Path.cwd()\n"
        "sys.path.insert(0, str(root))\n"
        "sys.path.insert(0, str(root / 'tests'))\n"
        "loader = unittest.defaultTestLoader\n"
        "suite = unittest.TestSuite()\n"
        "for module in ('test_windows_handle_relative_file_ops', 'test_protected_bootstrap_transaction'):\n"
        "    suite.addTests(loader.loadTestsFromName(module))\n"
        "result = unittest.TextTestRunner(verbosity=2).run(suite)\n"
        "raise SystemExit(0 if result.wasSuccessful() else 1)\n"
    )
    command = [sys.executable, "-c", test_runner]
    completed = subprocess.run(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        errors="replace", timeout=900, check=False, shell=False,
        cwd=str(Path(__file__).resolve().parents[1]),
    )
    return {
        "state": "PASS" if completed.returncode == 0 else "FAIL",
        "returncode": completed.returncode,
        "command": command,
        "output_tail": completed.stdout[-30000:],
    }

def _run_functional_acceptance(root: Path) -> dict:
    prepare_private_state_directory(root, (*FILES, JOURNAL))
    initial = read_protected_state(root)
    if initial != {"runner_tokens": {}, "gateway_settings": None}:
        raise RuntimeError("new protected directory did not start empty")

    synthetic_tokens = {"wp06-acceptance-" + uuid.uuid4().hex: "A" * 48}
    synthetic_settings = {"allowed_repositories": ["acceptance/synthetic-only"]}
    commit_protected_state(root, synthetic_tokens, synthetic_settings)
    observed = read_protected_state(root)
    if observed != {
        "runner_tokens": synthetic_tokens,
        "gateway_settings": synthetic_settings,
    }:
        raise RuntimeError("protected state read-back did not match synthetic payload")
    if (root / JOURNAL).exists():
        raise RuntimeError("transaction journal remained after successful commit")

    # Verify the live directory and file identities through retained native handles.
    api = WindowsProtectedStateSession(root, "dcp-wp06-acceptance.lock")
    try:
        # Enter the session so its lock file is created/opened and the
        # byte-range lock is held while the retained-handle inventory runs.
        api.__enter__()
        parent = api.parent
        entries = api.api.enumerate_directory(parent)
        identities = []
        for entry in entries:
            if entry.name not in (*FILES, JOURNAL, "dcp-wp06-acceptance.lock"):
                continue
            # DirectoryEntry carries the enumerated name, attributes and file ID.
            # Volume serial and link count are available only after reopening that
            # exact identity relative to the retained parent handle.
            opened_entry = api.api.open_child(
                parent,
                entry.name,
                is_directory=False,
                expected_file_id=entry.file_id,
                write_dac=False,
            )
            try:
                identities.append({
                    "name": entry.name,
                    "file_id": int(opened_entry.file_id),
                    "volume_serial": int(opened_entry.volume_serial),
                    "attributes": int(opened_entry.attributes),
                    "link_count": int(opened_entry.link_count),
                    "short_name": entry.short_name,
                })
                if opened_entry.attributes & 0x400:
                    raise RuntimeError(f"reparse attribute found on protected entry: {entry.name}")
                if opened_entry.link_count != 1:
                    raise RuntimeError(f"protected entry has unexpected hard-link count: {entry.name}")
            finally:
                api.api.close_handle(opened_entry.handle)
        required = set(FILES) | {"dcp-wp06-acceptance.lock"}
        found = {item["name"] for item in identities}
        if not required.issubset(found):
            raise RuntimeError("expected protected files/lock were not visible through the retained parent handle")
        return {
            "state": "PASS",
            "synthetic_commit_readback": "PASS",
            "journal_cleanup": "PASS",
            "handle_relative_inventory": identities,
        }
    finally:
        api.close()


def _run_reparse_negative(root: Path, parent: Path) -> dict:
    target = parent / ("wp06-outside-canary-" + uuid.uuid4().hex + ".txt")
    protected = root / FILES[0]
    backup = root / (FILES[0] + ".acceptance-backup")
    hardlink = root / (FILES[0] + ".acceptance-hardlink")
    result = {}
    try:
        target.write_text("outside-canary-unchanged", encoding="utf-8")
        os.link(protected, hardlink)
        try:
            try:
                read_protected_state(root)
            except (TransactionError, WindowsProtectedStateError, OSError) as exc:
                error_text = str(exc).lower()
                # The native guard reports multiply-linked files (or an unknown
                # link count), rather than using the literal phrase "hard link".
                # Either diagnostic is an explicit fail-closed rejection.
                result["hardlink_negative"] = (
                    "PASS"
                    if "hard link" in error_text
                    or "multiply linked" in error_text
                    or "link count is unknown" in error_text
                    else "FAIL"
                )
                if result["hardlink_negative"] != "PASS":
                    result["hardlink_error"] = f"{type(exc).__name__}: {exc}"
            else:
                result["hardlink_negative"] = "FAIL"
        finally:
            hardlink.unlink(missing_ok=True)

        os.replace(protected, backup)
        try:
            try:
                os.symlink(target, protected)
            except (OSError, NotImplementedError) as exc:
                result["reparse_negative"] = {
                    "state": "BLOCKED",
                    "reason": "host cannot create an unprivileged file symlink fixture",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            else:
                try:
                    read_protected_state(root)
                except (TransactionError, WindowsProtectedStateError, OSError) as exc:
                    rejected = any(
                        marker in str(exc).lower()
                        for marker in ("reparse point", "symlink", "reparse")
                    )
                    unchanged = target.read_text(encoding="utf-8") == "outside-canary-unchanged"
                    result["reparse_negative"] = {
                        "state": "PASS" if rejected and unchanged else "FAIL",
                        "protected_reparse_rejected": "PASS" if rejected else "FAIL",
                        "outside_canary_unchanged": "PASS" if unchanged else "FAIL",
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                else:
                    result["reparse_negative"] = {
                        "state": "FAIL",
                        "reason": "protected reparse file was accepted",
                    }
        finally:
            if protected.is_symlink() or protected.exists():
                protected.unlink()
            if backup.exists():
                os.replace(backup, protected)
        result["state"] = (
            "PASS" if result.get("hardlink_negative") == "PASS"
            and result.get("reparse_negative", {}).get("state") == "PASS"
            else "BLOCKED" if result.get("reparse_negative", {}).get("state") == "BLOCKED"
            else "FAIL"
        )
        return result
    finally:
        target.unlink(missing_ok=True)


def run(parent: Path, evidence: Path) -> int:
    if os.name != "nt":
        raise RuntimeError("WP-06 target-host acceptance requires Windows")
    _reject_unsafe_parent(parent)
    volume = _volume_metadata(parent)
    if volume["filesystem"].upper() != "NTFS":
        raise RuntimeError(f"WP-06 acceptance requires NTFS; detected {volume['filesystem']!r}")

    root = Path(tempfile.mkdtemp(prefix="dcp-wp06-acceptance-", dir=str(parent)))
    report = {
        "schema": "dcp.wp06.target-host-acceptance.v1",
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host": {
            "computer_name": os.environ.get("COMPUTERNAME"),
            "user_name": os.environ.get("USERNAME"),
            "windows_release": platform.release(),
            "windows_version": platform.version(),
            "windows_edition": platform.win32_edition(),
            "python_version": platform.python_version(),
            "python_executable": sys.executable,
            "volume": volume,
            "repository_head": _repository_head(),
        },
        "scope": "Disposable test directory and synthetic token/settings only; no real credentials or production state.",
        "results": {},
    }
    try:
        report["results"]["automated_native_regression"] = _run_unit_acceptance()
        if report["results"]["automated_native_regression"]["state"] != "PASS":
            raise RuntimeError("native regression suite failed")
        report["results"]["functional_transaction"] = _run_functional_acceptance(root)
        report["results"]["reparse_negative"] = _run_reparse_negative(root, parent)
        if report["results"]["reparse_negative"]["state"] != "PASS":
            raise RuntimeError("reparse negative test did not pass")
        report["overall"] = "PASS"
    except Exception as exc:
        report["overall"] = "FAIL"
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        report["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        # Only remove the uniquely-created disposable root. If cleanup fails, preserve
        # the directory and report its path instead of recursively forcing deletion.
        try:
            shutil.rmtree(root)
            report["cleanup"] = "PASS"
        except OSError as exc:
            report["cleanup"] = "FAIL"
            report["retained_test_directory"] = str(root)
            report["cleanup_error"] = f"{type(exc).__name__}: {exc}"
        evidence.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "overall": report["overall"],
        "evidence": str(evidence.resolve()),
        "host": report["host"],
        "results": {
            key: value.get("state", "UNKNOWN")
            for key, value in report["results"].items()
        },
        "cleanup": report.get("cleanup", "UNKNOWN"),
        "retained_test_directory": report.get("retained_test_directory"),
    }, indent=2))
    return 0 if report["overall"] == "PASS" and report.get("cleanup") == "PASS" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True, help="Existing NTFS directory outside profile/temp/programdata/public")
    parser.add_argument("--evidence", default="artifacts/wp06-target-host-evidence.json")
    args = parser.parse_args()
    return run(Path(args.parent), Path(args.evidence))


if __name__ == "__main__":
    raise SystemExit(main())
