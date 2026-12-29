"""Offline v2 envelope and quarantine migration for legacy local-project registries.

This module deliberately does not grant ownership or tenant access. Legacy v1
records have no independently verifiable owner and are preserved in quarantine.
Migration is an explicit offline copy into a new destination; the source is never
rewritten and existing destinations are never overwritten.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


REGISTRY_V1 = 1
REGISTRY_V2 = 2
QUARANTINE_REASON = "legacy_owner_unverifiable"


class RegistryV2Error(RuntimeError):
    """Registry v2 validation or offline migration failed."""


def _read_v1(source: str | os.PathLike) -> tuple[Path, bytes, dict[str, Any]]:
    path = Path(source).expanduser()
    if not path.is_absolute():
        raise RegistryV2Error("source registry path must be absolute")
    try:
        if path.is_symlink() or not path.is_file():
            raise RegistryV2Error("source registry must be an existing regular file")
        raw = path.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except RegistryV2Error:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise RegistryV2Error("source registry is unreadable or invalid") from None
    if (not isinstance(data, dict) or data.get("version") != REGISTRY_V1
            or not isinstance(data.get("roots"), dict)
            or not isinstance(data.get("projects"), dict)):
        raise RegistryV2Error("source registry is not a valid v1 document")
    if any(not isinstance(k, str) or not isinstance(v, dict)
           for section in ("roots", "projects") for k, v in data[section].items()):
        raise RegistryV2Error("source registry contains an invalid record")
    return path, raw, data


def preview_v1_migration(source: str | os.PathLike) -> dict[str, Any]:
    """Return a deterministic, read-only plan. No file is created or changed."""
    path, raw, data = _read_v1(source)
    return {
        "source": str(path),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "source_bytes": len(raw),
        "source_version": REGISTRY_V1,
        "target_version": REGISTRY_V2,
        "roots_to_quarantine": len(data["roots"]),
        "projects_to_quarantine": len(data["projects"]),
        "active_roots_after_migration": 0,
        "active_projects_after_migration": 0,
        "tenant_adoptions": 0,
        "ownership_assignments": 0,
        "requires_explicit_confirmation": True,
    }


def _build_v2(data: dict[str, Any], source_sha256: str) -> dict[str, Any]:
    roots = {}
    projects = {}
    for record_id, record in sorted(data["roots"].items()):
        roots[record_id] = {
            "record": record,
            "ownership_state": "quarantined",
            "quarantine_reason": QUARANTINE_REASON,
        }
    for record_id, record in sorted(data["projects"].items()):
        projects[record_id] = {
            "record": record,
            "ownership_state": "quarantined",
            "quarantine_reason": QUARANTINE_REASON,
        }
    return {
        "version": REGISTRY_V2,
        "migration": {
            "from_version": REGISTRY_V1,
            "source_sha256": source_sha256,
            "mode": "offline_copy",
            "ownership_verified": False,
            "tenant_adoptions": 0,
        },
        "roots": roots,
        "projects": projects,
        "quarantine": {
            "reason": QUARANTINE_REASON,
            "root_ids": sorted(roots),
            "project_ids": sorted(projects),
        },
    }


def _write_new_file(path: Path, payload: bytes) -> None:
    if path.exists() or path.is_symlink():
        raise RegistryV2Error("migration destination already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".dcp-registry-v2-", dir=path.parent)
    try:
        if os.name != "nt":
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        # Recheck immediately before publication; never replace an existing file.
        if path.exists() or path.is_symlink():
            raise RegistryV2Error("migration destination appeared during migration")
        os.link(temporary, path)
        os.unlink(temporary)
        if os.name != "nt":
            os.chmod(path, 0o600)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def migrate_v1_offline(
    source: str | os.PathLike,
    destination: str | os.PathLike,
    backup: str | os.PathLike,
    *,
    confirm: bool = False,
) -> dict[str, Any]:
    """Create an exact backup and quarantined v2 copy; never mutate the source.

    Call preview_v1_migration first. The caller must pass confirm=True after
    reviewing that preview. Destination and backup must be new, distinct files.
    """
    if confirm is not True:
        raise RegistryV2Error("explicit migration confirmation is required")
    source_path, raw, data = _read_v1(source)
    destination_path = Path(destination).expanduser()
    backup_path = Path(backup).expanduser()
    if not destination_path.is_absolute() or not backup_path.is_absolute():
        raise RegistryV2Error("destination and backup paths must be absolute")
    resolved_source = source_path.resolve()
    if (destination_path.resolve(strict=False) == resolved_source
            or backup_path.resolve(strict=False) == resolved_source
            or destination_path.resolve(strict=False) == backup_path.resolve(strict=False)):
        raise RegistryV2Error("source, destination, and backup must be distinct")
    if destination_path.exists() or destination_path.is_symlink():
        raise RegistryV2Error("migration destination already exists")
    if backup_path.exists() or backup_path.is_symlink():
        raise RegistryV2Error("backup destination already exists")

    source_digest = hashlib.sha256(raw).hexdigest()
    v2 = _build_v2(data, source_digest)
    payload = (json.dumps(v2, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    # Publish backup first. If the v2 write fails, remove only the backup created here.
    _write_new_file(backup_path, raw)
    try:
        _write_new_file(destination_path, payload)
    except Exception:
        try:
            backup_path.unlink()
        except OSError:
            pass
        raise
    # Read-back verifies both artifacts before reporting success.
    if backup_path.read_bytes() != raw:
        destination_path.unlink(missing_ok=True)
        backup_path.unlink(missing_ok=True)
        raise RegistryV2Error("backup read-back verification failed")
    try:
        written = json.loads(destination_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        destination_path.unlink(missing_ok=True)
        backup_path.unlink(missing_ok=True)
        raise RegistryV2Error("v2 read-back verification failed") from None
    if written != v2 or written.get("version") != REGISTRY_V2:
        destination_path.unlink(missing_ok=True)
        backup_path.unlink(missing_ok=True)
        raise RegistryV2Error("v2 read-back verification failed")
    return {
        "source_sha256": source_digest,
        "backup_sha256": hashlib.sha256(backup_path.read_bytes()).hexdigest(),
        "destination_sha256": hashlib.sha256(destination_path.read_bytes()).hexdigest(),
        "roots_quarantined": len(v2["roots"]),
        "projects_quarantined": len(v2["projects"]),
        "tenant_adoptions": 0,
        "source_unchanged": source_path.read_bytes() == raw,
        "backup_verified": True,
        "destination_verified": True,
    }


class LocalProjectRegistryV2:
    """Read-only v2 registry view; quarantined records are never resolvable."""

    def __init__(self, registry_file: str | os.PathLike):
        path = Path(registry_file).expanduser()
        if not path.is_absolute() or path.is_symlink() or not path.is_file():
            raise RegistryV2Error("v2 registry must be an existing regular file")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            raise RegistryV2Error("v2 registry is unreadable or invalid") from None
        if (not isinstance(data, dict) or data.get("version") != REGISTRY_V2
                or not isinstance(data.get("roots"), dict)
                or not isinstance(data.get("projects"), dict)
                or not isinstance(data.get("quarantine"), dict)):
            raise RegistryV2Error("registry v2 schema is invalid")
        self._data = data

    def list_projects(self) -> list[dict[str, Any]]:
        return [
            {"project_id": key, **value}
            for key, value in sorted(self._data["projects"].items())
            if isinstance(value, dict) and value.get("ownership_state") == "active"
        ]

    def get_project(self, project_id: str) -> dict[str, Any]:
        record = self._data["projects"].get(project_id)
        if not isinstance(record, dict) or record.get("ownership_state") != "active":
            raise RegistryV2Error("project is unavailable or quarantined")
        return {"project_id": project_id, **record}

    def resolve_workspace(self, project_id: str, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        # There is intentionally no ownership/adoption verifier in this slice.
        self.get_project(project_id)
        raise RegistryV2Error("workspace resolution is disabled until trusted owner and tenant authorization are wired")
