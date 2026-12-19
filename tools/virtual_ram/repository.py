"""Isolated SQLite persistence for inert Virtual RAM configuration.

This repository stores configuration, bounded revision history and named Custom
presets only. It never probes hosts or applies ZRAM, swap, pagefile or cache changes.
"""
from __future__ import annotations

import json
from contextlib import closing
import os
import re
import sqlite3
import stat
import tempfile
import time
from pathlib import Path
from typing import Any

from .contract import (
    VirtualRAMConfigError,
    canonical_config_json,
    config_digest,
    validate_config,
)

_REPOSITORY_SCHEMA_VERSION = 1
_PRESET_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$")
_DEFAULT_HISTORY_LIMIT = 20


def _safe_path(path: str | os.PathLike[str], label: str) -> Path:
    """Reject symlink/junction components before repository file operations."""
    target = Path(path).expanduser()
    if not target.is_absolute():
        target = target.absolute()
    current = Path(target.anchor)
    for part in target.parts[1:]:
        current = current / part
        try:
            if current.is_symlink():
                raise ValueError(f"{label} must not contain symlink components")
            is_junction = getattr(current, "is_junction", None)
            if callable(is_junction) and is_junction():
                raise ValueError(f"{label} must not contain junction components")
        except OSError as exc:
            raise ValueError(f"{label} path cannot be safely inspected") from exc
    return target


class VirtualRAMRepositoryError(RuntimeError):
    """Base error for isolated VRAM repository operations."""


class VirtualRAMRevisionConflict(VirtualRAMRepositoryError):
    """Raised when an optimistic revision does not match stored state."""


class VirtualRAMBackupError(VirtualRAMRepositoryError):
    """Raised when a configuration-only backup is invalid or unsafe."""


def _prepare_private_database_file(path: Path) -> None:
    """Create or secure the repository database before SQLite opens it."""
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(str(path), flags, 0o600)
    except FileExistsError:
        descriptor = None
    except OSError as exc:
        raise VirtualRAMRepositoryError("repository database cannot be created safely") from exc
    if descriptor is not None:
        os.close(descriptor)
    try:
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            raise VirtualRAMRepositoryError("repository database must be a regular file")
        if os.name == "posix":
            os.chmod(path, 0o600, follow_symlinks=False)
    except OSError as exc:
        raise VirtualRAMRepositoryError("repository database permissions could not be secured") from exc


class VirtualRAMConfigRepository:
    """SQLite-backed configuration repository, isolated from DCP operational stores."""

    def __init__(self, database_path: str | os.PathLike[str], history_limit: int = _DEFAULT_HISTORY_LIMIT):
        if isinstance(history_limit, bool) or not isinstance(history_limit, int) or not 1 <= history_limit <= 100:
            raise ValueError("history_limit must be an integer between 1 and 100")
        self.database_path = _safe_path(database_path, "repository database")
        self.history_limit = history_limit
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.database_path = _safe_path(self.database_path, "repository database")
        _prepare_private_database_file(self.database_path)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS repository_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS configurations (
                    config_id TEXT PRIMARY KEY,
                    revision INTEGER NOT NULL CHECK (revision >= 1),
                    config_json TEXT NOT NULL,
                    digest TEXT NOT NULL,
                    updated_at_ns INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS configuration_history (
                    config_id TEXT NOT NULL,
                    revision INTEGER NOT NULL CHECK (revision >= 1),
                    config_json TEXT NOT NULL,
                    digest TEXT NOT NULL,
                    created_at_ns INTEGER NOT NULL,
                    PRIMARY KEY (config_id, revision)
                );
                CREATE TABLE IF NOT EXISTS custom_presets (
                    name TEXT PRIMARY KEY,
                    config_id TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    digest TEXT NOT NULL,
                    updated_at_ns INTEGER NOT NULL
                );
                """
            )
            row = connection.execute(
                "SELECT value FROM repository_meta WHERE key = 'schema_version'"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO repository_meta(key, value) VALUES('schema_version', ?)",
                    (str(_REPOSITORY_SCHEMA_VERSION),),
                )
            elif row["value"] != str(_REPOSITORY_SCHEMA_VERSION):
                raise VirtualRAMRepositoryError("unsupported VRAM repository schema version")

    @staticmethod
    def _decode_and_verify(config_json: str, expected_digest: str) -> dict[str, Any]:
        try:
            value = json.loads(config_json)
            canonical = canonical_config_json(value)
            digest = config_digest(value)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            raise VirtualRAMRepositoryError("stored VRAM configuration is invalid") from exc
        if canonical != config_json or digest != expected_digest:
            raise VirtualRAMRepositoryError("stored VRAM configuration digest mismatch")
        return value

    def load(self, config_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT config_id, revision, config_json, digest FROM configurations WHERE config_id = ?",
                (config_id,),
            ).fetchone()
        if row is None:
            return None
        value = self._decode_and_verify(row["config_json"], row["digest"])
        if value["config_id"] != row["config_id"] or value["revision"] != row["revision"]:
            raise VirtualRAMRepositoryError("stored VRAM configuration identity or revision mismatch")
        return value

    def save(self, config: Any, expected_revision: int) -> dict[str, Any]:
        """Save revision expected_revision+1, rejecting stale writers atomically."""
        value = validate_config(config)
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer")
        next_revision = expected_revision + 1
        if value["revision"] != next_revision:
            raise VirtualRAMConfigError("config revision must equal expected_revision + 1")
        config_json = canonical_config_json(value)
        digest = config_digest(value)
        now = time.time_ns()
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                current = connection.execute(
                    "SELECT revision FROM configurations WHERE config_id = ?",
                    (value["config_id"],),
                ).fetchone()
                actual_revision = current["revision"] if current else 0
                if actual_revision != expected_revision:
                    raise VirtualRAMRevisionConflict(
                        f"expected revision {expected_revision}, found {actual_revision}"
                    )
                connection.execute(
                    """
                    INSERT INTO configurations(config_id, revision, config_json, digest, updated_at_ns)
                    VALUES(?, ?, ?, ?, ?)
                    ON CONFLICT(config_id) DO UPDATE SET
                        revision=excluded.revision,
                        config_json=excluded.config_json,
                        digest=excluded.digest,
                        updated_at_ns=excluded.updated_at_ns
                    """,
                    (value["config_id"], next_revision, config_json, digest, now),
                )
                connection.execute(
                    """
                    INSERT INTO configuration_history(config_id, revision, config_json, digest, created_at_ns)
                    VALUES(?, ?, ?, ?, ?)
                    """,
                    (value["config_id"], next_revision, config_json, digest, now),
                )
                connection.execute(
                    """
                    DELETE FROM configuration_history
                    WHERE config_id = ? AND revision NOT IN (
                        SELECT revision FROM configuration_history
                        WHERE config_id = ? ORDER BY revision DESC LIMIT ?
                    )
                    """,
                    (value["config_id"], value["config_id"], self.history_limit),
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
        return json.loads(config_json)

    def list_history(self, config_id: str) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT revision, config_json, digest, created_at_ns
                FROM configuration_history WHERE config_id = ?
                ORDER BY revision DESC
                """,
                (config_id,),
            ).fetchall()
        result = []
        for row in rows:
            value = self._decode_and_verify(row["config_json"], row["digest"])
            if value["config_id"] != config_id or value["revision"] != row["revision"]:
                raise VirtualRAMRepositoryError("stored VRAM history identity or revision mismatch")
            result.append({
                "revision": row["revision"],
                "config": value,
                "digest": row["digest"],
                "created_at_ns": row["created_at_ns"],
            })
        return result

    def rollback(self, config_id: str, target_revision: int, expected_revision: int) -> dict[str, Any]:
        """Restore prior content as a new revision; history remains monotonic."""
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT config_json, digest FROM configuration_history
                WHERE config_id = ? AND revision = ?
                """,
                (config_id, target_revision),
            ).fetchone()
        if row is None:
            raise VirtualRAMRepositoryError("requested rollback revision is unavailable")
        restored = self._decode_and_verify(row["config_json"], row["digest"])
        restored["revision"] = expected_revision + 1
        return self.save(restored, expected_revision)

    @staticmethod
    def _validate_preset_name(name: str) -> None:
        if not isinstance(name, str) or not _PRESET_NAME.fullmatch(name):
            raise ValueError("preset name must be 1-64 safe ASCII characters")

    def save_preset(self, name: str, config: Any) -> dict[str, Any]:
        """Create or replace a named Custom preset without changing active config."""
        self._validate_preset_name(name)
        value = validate_config(config)
        config_json = canonical_config_json(value)
        digest = config_digest(value)
        with closing(self._connect()) as connection:
            connection.execute(
                """
                INSERT INTO custom_presets(name, config_id, config_json, digest, updated_at_ns)
                VALUES(?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    config_id=excluded.config_id,
                    config_json=excluded.config_json,
                    digest=excluded.digest,
                    updated_at_ns=excluded.updated_at_ns
                """,
                (name, value["config_id"], config_json, digest, time.time_ns()),
            )
        return {"name": name, "config": json.loads(config_json), "digest": digest}

    def load_preset(self, name: str) -> dict[str, Any] | None:
        self._validate_preset_name(name)
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT config_id, config_json, digest FROM custom_presets WHERE name = ?",
                (name,),
            ).fetchone()
        if row is None:
            return None
        value = self._decode_and_verify(row["config_json"], row["digest"])
        if value["config_id"] != row["config_id"]:
            raise VirtualRAMRepositoryError("stored VRAM preset identity mismatch")
        return {"name": name, "config": value, "digest": row["digest"]}

    def list_presets(self) -> list[str]:
        with closing(self._connect()) as connection:
            rows = connection.execute("SELECT name FROM custom_presets ORDER BY name").fetchall()
        return [row["name"] for row in rows]

    def delete_preset(self, name: str) -> bool:
        self._validate_preset_name(name)
        with closing(self._connect()) as connection:
            cursor = connection.execute("DELETE FROM custom_presets WHERE name = ?", (name,))
        return cursor.rowcount == 1

    def backup(self, destination: str | os.PathLike[str]) -> Path:
        """Create a collision-safe SQLite backup containing VRAM config data only."""
        target = _safe_path(destination, "backup destination")
        if target == self.database_path:
            raise VirtualRAMBackupError("backup destination must differ from repository database")
        if target.exists() or target.is_symlink():
            raise VirtualRAMBackupError("backup destination already exists")
        target.parent.mkdir(parents=True, exist_ok=True)
        target = _safe_path(target, "backup destination")
        fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
        # Keep the mkstemp-created file in place: it already has private
        # permissions on POSIX and the intended inherited ACL on Windows.
        os.close(fd)
        temporary = Path(temporary_name)
        try:
            with closing(self._connect()) as source, closing(sqlite3.connect(temporary)) as backup:
                source.backup(backup)
                result = backup.execute("PRAGMA integrity_check").fetchone()[0]
                if result != "ok":
                    raise VirtualRAMBackupError("backup integrity check failed")
                self._verify_database(backup)
            try:
                os.link(temporary, target)
            except FileExistsError as exc:
                raise VirtualRAMBackupError("backup destination appeared during backup") from exc
            except OSError as exc:
                raise VirtualRAMBackupError("backup cannot be published safely on this filesystem") from exc
            temporary.unlink()
            return target
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    @staticmethod
    def _verify_database(connection: sqlite3.Connection) -> None:
        version = connection.execute(
            "SELECT value FROM repository_meta WHERE key = 'schema_version'"
        ).fetchone()
        if version is None or version[0] != str(_REPOSITORY_SCHEMA_VERSION):
            raise VirtualRAMBackupError("backup repository schema is missing or unsupported")
        try:
            objects = connection.execute(
                "SELECT type, name FROM sqlite_master WHERE type IN ('table', 'view', 'trigger') "
                "AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            expected_tables = {
                ("table", "repository_meta"),
                ("table", "configurations"),
                ("table", "configuration_history"),
                ("table", "custom_presets"),
            }
            if {(row[0], row[1]) for row in objects} != expected_tables:
                raise VirtualRAMBackupError("backup contains unexpected database objects")
            for row in connection.execute("SELECT config_id, revision, config_json, digest FROM configurations"):
                value = VirtualRAMConfigRepository._decode_and_verify(row[2], row[3])
                if value["config_id"] != row[0] or value["revision"] != row[1]:
                    raise VirtualRAMBackupError("backup configuration identity or revision mismatch")
            for row in connection.execute("SELECT config_id, revision, config_json, digest FROM configuration_history"):
                value = VirtualRAMConfigRepository._decode_and_verify(row[2], row[3])
                if value["config_id"] != row[0] or value["revision"] != row[1]:
                    raise VirtualRAMBackupError("backup history identity or revision mismatch")
            for row in connection.execute("SELECT config_id, config_json, digest FROM custom_presets"):
                value = VirtualRAMConfigRepository._decode_and_verify(row[1], row[2])
                if value["config_id"] != row[0]:
                    raise VirtualRAMBackupError("backup preset identity mismatch")
        except (sqlite3.DatabaseError, VirtualRAMRepositoryError) as exc:
            raise VirtualRAMBackupError("backup contains invalid or corrupted VRAM configuration data") from exc

    @classmethod
    def restore_backup(
        cls,
        backup_path: str | os.PathLike[str],
        destination_database: str | os.PathLike[str],
        history_limit: int = _DEFAULT_HISTORY_LIMIT,
    ) -> "VirtualRAMConfigRepository":
        """Restore a verified config-only backup into a new, non-existing repository."""
        source_path = _safe_path(backup_path, "backup source")
        target = _safe_path(destination_database, "restore destination")
        if source_path == target:
            raise VirtualRAMBackupError("restore destination must differ from backup source")
        if not source_path.is_file():
            raise VirtualRAMBackupError("backup source does not exist")
        if target.exists() or target.is_symlink():
            raise VirtualRAMBackupError("restore destination already exists")
        target.parent.mkdir(parents=True, exist_ok=True)
        target = _safe_path(target, "restore destination")
        source_path = _safe_path(source_path, "backup source")
        fd, temporary_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".restore", dir=target.parent)
        # Keep the mkstemp-created file in place: it already has private
        # permissions on POSIX and the intended inherited ACL on Windows.
        os.close(fd)
        temporary = Path(temporary_name)
        try:
            with closing(sqlite3.connect(source_path.as_uri() + "?mode=ro", uri=True)) as source:
                try:
                    if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise VirtualRAMBackupError("backup integrity check failed")
                    cls._verify_database(source)
                except sqlite3.DatabaseError as exc:
                    raise VirtualRAMBackupError("backup database is corrupt or unreadable") from exc
                with closing(sqlite3.connect(temporary)) as destination:
                    source.backup(destination)
                    if destination.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise VirtualRAMBackupError("restored database integrity check failed")
                    cls._verify_database(destination)
            try:
                os.link(temporary, target)
            except FileExistsError as exc:
                raise VirtualRAMBackupError("restore destination appeared during restore") from exc
            except OSError as exc:
                raise VirtualRAMBackupError("restore cannot be published safely on this filesystem") from exc
            temporary.unlink()
            return cls(target, history_limit=history_limit)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
