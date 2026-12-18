"""Create and verify a non-overwriting SQLite online backup.

The source is opened read-only. The backup is verified and restored into a
temporary isolated database; the original source is never restored over.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence


class BackupSafetyError(RuntimeError):
    """A backup request cannot proceed without risking ambiguous source/destination state."""


def _has_link_component(path: Path) -> bool:
    path = path.absolute()
    candidate = Path(path.anchor)
    for part in path.parts[1:]:
        candidate = candidate / part
        try:
            if candidate.is_symlink():
                return True
            is_junction = getattr(candidate, "is_junction", None)
            if callable(is_junction) and is_junction():
                return True
        except OSError:
            return True
    return False


def _require_absolute(path: Path, label: str) -> Path:
    if not path.is_absolute():
        raise BackupSafetyError(f"{label} must be an absolute path")
    if _has_link_component(path):
        raise BackupSafetyError(f"{label} contains a symlink or junction")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            block = stream.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _sqlite_snapshot(path: Path) -> dict:
    uri = path.resolve(strict=True).as_uri() + "?mode=ro&immutable=1"
    connection = sqlite3.connect(uri, uri=True, timeout=10)
    try:
        connection.execute("PRAGMA query_only = ON")
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        violations = list(connection.execute("PRAGMA foreign_key_check"))
        user_version = connection.execute("PRAGMA user_version").fetchone()[0]
        schema_version = connection.execute("PRAGMA schema_version").fetchone()[0]
        tables = [
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        # Compare restored logical contents without exposing any row values.
        row_counts = {}
        for table in tables:
            quoted = '"' + str(table).replace('"', '""') + '"'
            row_counts[str(table)] = connection.execute(
                f"SELECT count(*) FROM {quoted}"
            ).fetchone()[0]
    finally:
        connection.close()
    return {
        "integrity_check": integrity,
        "foreign_key_violations": len(violations),
        "user_version": user_version,
        "schema_version": schema_version,
        "table_names": tables,
        "row_counts": row_counts,
    }


def _source_sidecars(source: Path) -> dict[str, bool]:
    return {
        suffix: source.with_name(source.name + suffix).exists()
        for suffix in ("-wal", "-shm", "-journal")
    }


def _validate_source_state(source: Path) -> dict[str, bool]:
    for suffix in ("-wal", "-shm", "-journal"):
        if _has_link_component(source.with_name(source.name + suffix)):
            raise BackupSafetyError("SQLite sidecar contains a symlink or junction")
    sidecars = _source_sidecars(source)
    if sidecars["-journal"]:
        raise BackupSafetyError("SQLite rollback journal exists; stop writers and review source state")
    if sidecars["-wal"] != sidecars["-shm"]:
        raise BackupSafetyError("WAL/SHM sidecars are incomplete; stop writers and review source state")
    return sidecars


def _online_backup(source: Path, destination: Path) -> None:
    source_uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    source_connection = sqlite3.connect(source_uri, uri=True, timeout=15)
    destination_connection = None
    try:
        source_connection.execute("PRAGMA query_only = ON")
        source_connection.execute("PRAGMA busy_timeout = 15000")
        destination_connection = sqlite3.connect(str(destination), timeout=15)
        destination_connection.execute("PRAGMA busy_timeout = 15000")
        source_connection.backup(destination_connection, pages=256, sleep=0.05)
        destination_connection.commit()
    finally:
        if destination_connection is not None:
            destination_connection.close()
        source_connection.close()


def _restore_rehearsal(backup: Path, destination_parent: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix=".dcp-restore-check-", dir=destination_parent) as temp_dir:
        restored = Path(temp_dir) / "restored.sqlite3"
        source_uri = backup.resolve(strict=True).as_uri() + "?mode=ro&immutable=1"
        source_connection = sqlite3.connect(source_uri, uri=True, timeout=10)
        restored_connection = sqlite3.connect(str(restored), timeout=10)
        try:
            source_connection.execute("PRAGMA query_only = ON")
            source_connection.backup(restored_connection, pages=256, sleep=0.05)
            restored_connection.commit()
        finally:
            restored_connection.close()
            source_connection.close()
        return _sqlite_snapshot(restored)


def create_verified_backup(
    source_path: str | os.PathLike,
    destination_path: str | os.PathLike,
    manifest_path: str | os.PathLike | None = None,
) -> dict:
    source = _require_absolute(Path(source_path), "source")
    destination = _require_absolute(Path(destination_path), "destination")
    manifest = _require_absolute(
        Path(manifest_path) if manifest_path is not None else Path(str(destination) + ".manifest.json"),
        "manifest",
    )

    if not source.exists() or not source.is_file():
        raise BackupSafetyError("source must be an existing regular file")
    if destination.exists():
        raise BackupSafetyError("destination already exists; refusing to overwrite")
    if manifest.exists():
        raise BackupSafetyError("manifest already exists; refusing to overwrite")
    if source.resolve(strict=True) == destination.resolve(strict=False):
        raise BackupSafetyError("source and destination must be different files")
    if source.resolve(strict=True) == manifest.resolve(strict=False):
        raise BackupSafetyError("manifest cannot overwrite the source")
    if destination.resolve(strict=False) == manifest.resolve(strict=False):
        raise BackupSafetyError("backup and manifest paths must be different")
    if not destination.parent.exists() or not destination.parent.is_dir():
        raise BackupSafetyError("destination parent directory must already exist")
    if not manifest.parent.exists() or not manifest.parent.is_dir():
        raise BackupSafetyError("manifest parent directory must already exist")

    sidecars = _validate_source_state(source)
    source_stat = source.stat()
    source_identity = {
        "size_bytes_before": source_stat.st_size,
        "modified_time_ns_before": source_stat.st_mtime_ns,
    }
    backup_created = False
    manifest_created = False
    try:
        # O_EXCL prevents accidental overwrite. On POSIX, create with owner-only mode;
        # on Windows, inherit the ACL from the caller-protected destination directory.
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        backup_created = True
        _online_backup(source, destination)

        backup_snapshot = _sqlite_snapshot(destination)
        if backup_snapshot["integrity_check"] != ["ok"]:
            raise BackupSafetyError("backup integrity_check did not return exactly ok")
        if backup_snapshot["foreign_key_violations"] != 0:
            raise BackupSafetyError("backup contains foreign-key violations")

        restored_snapshot = _restore_rehearsal(destination, destination.parent)
        if restored_snapshot["integrity_check"] != ["ok"]:
            raise BackupSafetyError("isolated restore integrity_check failed")
        if restored_snapshot["foreign_key_violations"] != 0:
            raise BackupSafetyError("isolated restore has foreign-key violations")
        for key in ("user_version", "schema_version", "table_names", "row_counts"):
            if restored_snapshot[key] != backup_snapshot[key]:
                raise BackupSafetyError(f"isolated restore mismatch: {key}")

        source_after = source.stat()
        manifest_payload = {
            "schema": "dcp.sqlite-backup-manifest.v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source": {
                "path": str(source),
                **source_identity,
                "size_bytes_after": source_after.st_size,
                "modified_time_ns_after": source_after.st_mtime_ns,
                "sidecars_observed": sidecars,
                "opened_read_only": True,
            },
            "backup": {
                "path": str(destination),
                "size_bytes": destination.stat().st_size,
                "sha256": _sha256(destination),
                **backup_snapshot,
            },
            "restore_rehearsal": {
                "passed": True,
                "temporary_location": "isolated temporary directory; removed after verification",
                "integrity_check": restored_snapshot["integrity_check"],
                "foreign_key_violations": restored_snapshot["foreign_key_violations"],
                "user_version": restored_snapshot["user_version"],
                "table_names": restored_snapshot["table_names"],
                "row_counts": restored_snapshot["row_counts"],
            },
            "safety": {
                "source_rows_or_schema_modified": False,
                "source_checkpoint_or_vacuum_performed": False,
                "original_database_overwritten": False,
                "cloud_or_production_changed": False,
            },
        }
        encoded = (json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
        fd = os.open(manifest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        manifest_created = True
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        return manifest_payload
    except BaseException:
        # Remove only files exclusively created by this invocation. Never touch source.
        if manifest_created:
            try:
                manifest.unlink()
            except OSError:
                pass
        if backup_created:
            try:
                destination.unlink()
            except OSError:
                pass
        raise



def restore_verified_backup(
    backup_path: str | os.PathLike,
    destination_path: str | os.PathLike,
    manifest_path: str | os.PathLike | None = None,
) -> dict:
    """Restore one verified SQLite backup to a new, non-existing destination.

    The manifest checksum is a consistency check, not a digital signature.
    This operation never overwrites an existing database or modifies the backup.
    """
    backup = _require_absolute(Path(backup_path), "backup")
    destination = _require_absolute(Path(destination_path), "destination")
    manifest = _require_absolute(
        Path(manifest_path) if manifest_path is not None
        else Path(str(backup) + ".manifest.json"),
        "manifest",
    )

    if not backup.exists() or not backup.is_file():
        raise BackupSafetyError("backup must be an existing regular file")
    if destination.exists():
        raise BackupSafetyError("restore destination already exists; refusing to overwrite")
    if not manifest.exists() or not manifest.is_file():
        raise BackupSafetyError("backup manifest must be an existing regular file")
    if backup.resolve(strict=True) == destination.resolve(strict=False):
        raise BackupSafetyError("backup and restore destination must be different files")
    if manifest.resolve(strict=True) == destination.resolve(strict=False):
        raise BackupSafetyError("restore destination cannot overwrite the manifest")
    if backup.resolve(strict=True) == manifest.resolve(strict=True):
        raise BackupSafetyError("backup and manifest must be different files")
    if not destination.parent.exists() or not destination.parent.is_dir():
        raise BackupSafetyError("restore destination parent directory must already exist")

    sidecars = _validate_source_state(backup)
    if sidecars["-wal"] or sidecars["-shm"]:
        raise BackupSafetyError("backup must be a self-contained SQLite file without WAL/SHM sidecars")

    try:
        manifest_payload = json.loads(manifest.read_text(encoding="utf-8"))
        backup_metadata = manifest_payload["backup"]
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise BackupSafetyError("backup manifest is unreadable or incomplete") from exc

    if not isinstance(manifest_payload, dict) or not isinstance(backup_metadata, dict):
        raise BackupSafetyError("backup manifest structure is invalid")
    if manifest_payload.get("schema") != "dcp.sqlite-backup-manifest.v1":
        raise BackupSafetyError("unsupported backup manifest schema")
    expected_sha256 = backup_metadata.get("sha256")
    expected_size = backup_metadata.get("size_bytes")
    if (
        not isinstance(expected_sha256, str)
        or len(expected_sha256) != 64
        or any(char not in "0123456789abcdef" for char in expected_sha256)
        or isinstance(expected_size, bool)
        or not isinstance(expected_size, int)
        or expected_size < 0
    ):
        raise BackupSafetyError("backup manifest digest metadata is invalid")
    if backup.stat().st_size != expected_size or _sha256(backup) != expected_sha256:
        raise BackupSafetyError("backup size or SHA-256 does not match its manifest")

    backup_snapshot = _sqlite_snapshot(backup)
    if backup_snapshot["integrity_check"] != ["ok"]:
        raise BackupSafetyError("backup integrity_check did not return exactly ok")
    if backup_snapshot["foreign_key_violations"] != 0:
        raise BackupSafetyError("backup contains foreign-key violations")
    for key in (
        "integrity_check", "foreign_key_violations", "user_version",
        "schema_version", "table_names", "row_counts",
    ):
        if backup_metadata.get(key) != backup_snapshot[key]:
            raise BackupSafetyError(f"backup manifest metadata mismatch: {key}")

    staging: Path | None = None
    destination_published = False
    try:
        # Build and verify in a private same-directory staging file. Hard-link
        # publication is atomic and fails rather than overwriting a raced destination.
        fd, staging_name = tempfile.mkstemp(
            prefix=".dcp-restore-", suffix=".sqlite3", dir=destination.parent
        )
        staging = Path(staging_name)
        os.close(fd)
        _online_backup(backup, staging)

        restored_snapshot = _sqlite_snapshot(staging)
        if restored_snapshot["integrity_check"] != ["ok"]:
            raise BackupSafetyError("restored database integrity_check did not return exactly ok")
        if restored_snapshot["foreign_key_violations"] != 0:
            raise BackupSafetyError("restored database contains foreign-key violations")
        for key in ("user_version", "schema_version", "table_names", "row_counts"):
            if restored_snapshot[key] != backup_snapshot[key]:
                raise BackupSafetyError(f"restored database mismatch: {key}")

        os.link(staging, destination)
        destination_published = True
        staging.unlink()
        staging = None

        return {
            "status": "RESTORED_VERIFIED",
            "backup_path": str(backup),
            "destination_path": str(destination),
            "sha256": expected_sha256,
            "integrity_check": restored_snapshot["integrity_check"],
            "foreign_key_violations": restored_snapshot["foreign_key_violations"],
            "user_version": restored_snapshot["user_version"],
            "schema_version": restored_snapshot["schema_version"],
            "table_names": restored_snapshot["table_names"],
            "row_counts": restored_snapshot["row_counts"],
            "safety": {
                "backup_modified": False,
                "existing_destination_overwritten": False,
                "production_or_cloud_changed": False,
            },
        }
    except BaseException:
        if staging is not None:
            try:
                staging.unlink()
            except OSError:
                pass
        if destination_published:
            try:
                destination.unlink()
            except OSError:
                pass
        raise

def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Create a verified, non-overwriting SQLite backup.")
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--source", help="Absolute path to the existing SQLite database to back up.")
    operation.add_argument("--restore-from", help="Absolute path to a verified SQLite backup to restore.")
    parser.add_argument("--destination", required=True, help="New absolute backup or restore file path; must not exist.")
    parser.add_argument("--manifest", help="Optional manifest path; defaults to DESTINATION.manifest.json for backup or BACKUP.manifest.json for restore.")
    args = parser.parse_args(argv)
    try:
        if args.restore_from:
            result = restore_verified_backup(args.restore_from, args.destination, args.manifest)
            print(json.dumps({
                "status": result["status"],
                "backup_path": result["backup_path"],
                "destination_path": result["destination_path"],
                "sha256": result["sha256"],
                "source_backup_modified": result["safety"]["backup_modified"],
            }, sort_keys=True))
            return 0
        result = create_verified_backup(args.source, args.destination, args.manifest)
    except (BackupSafetyError, OSError, sqlite3.Error) as exc:
        print(json.dumps({"status": "FAILED", "error_type": type(exc).__name__, "message": "Backup or restore operation failed; inspect the protected local diagnostic context."}))
        return 1
    print(json.dumps({
        "status": "VERIFIED",
        "backup_path": result["backup"]["path"],
        "manifest_path": args.manifest or (args.destination + ".manifest.json"),
        "sha256": result["backup"]["sha256"],
        "restore_rehearsal_passed": result["restore_rehearsal"]["passed"],
        "source_rows_or_schema_modified": result["safety"]["source_rows_or_schema_modified"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
