"""Local Runner inventory, capability registry, drain controls, and liveness."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import stat
import threading
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .sqlite_security import prepare_private_sqlite_file


_WORKER = re.compile(r"^[A-Za-z0-9_.:-]{1,100}$")
_OS = {"linux", "windows", "macos"}
_CAPABILITIES = {"flutter", "android", "web", "linux", "windows", "macos", "ios", "playwright", "terminal"}


_PREFLIGHT_TOOLS = frozenset({
    "python", "git", "flutter", "node", "playwright", "java", "android_sdk",
    "adb", "visual_studio", "xcodebuild", "xcrun", "cocoapods",
    "clang", "cmake", "ninja",
})


def _safe_preflight_version(value: str | None, installed: bool) -> str | None:
    """Keep version-like text only; never persist host paths or path-bearing output."""
    if not isinstance(value, str) or not value:
        return None
    safe = (
        len(value) <= 120
        and value[0].isascii()
        and value[0].isalnum()
        and value.isascii()
        and all(char.isalnum() or char in " ._+()-" for char in value)
    )
    return value if safe else ("present" if installed else None)


class WorkerNotFound(KeyError):
    pass


class WorkerConflict(RuntimeError):
    pass


class RunnerRegistryOwnershipMigrationRequired(RuntimeError):
    """A legacy Runner Registry needs the explicit offline owner migration."""


RUNNER_OWNER_MIGRATION_ID = "runner-registry-platform-owner-v1"
_RUNNER_OWNER_MIGRATION_SPEC = (
    "local_runners.owner_kind:platform|quarantined;"
    "legacy_rows=quarantined; new_credentialed_enrollment=platform;"
    "owner_kind_immutable; reads_and_mutations_filter_platform"
)
RUNNER_OWNER_MIGRATION_CHECKSUM = hashlib.sha256(
    _RUNNER_OWNER_MIGRATION_SPEC.encode("utf-8")
).hexdigest()


def _runner_db_digest(db):
    digest = hashlib.sha256()
    for statement in db.iterdump():
        digest.update(statement.encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def _ensure_runner_owner_schema(db, *, initialize_ledger=False):
    columns = {row[1] for row in db.execute("PRAGMA table_info(local_runners)")}
    if "owner_kind" not in columns:
        raise RunnerRegistryOwnershipMigrationRequired(
            "Runner Registry platform-owner migration is required"
        )
    ledger_exists = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='runner_registry_migrations'"
    ).fetchone()
    if ledger_exists is None:
        if not initialize_ledger:
            raise RunnerRegistryOwnershipMigrationRequired(
                "Runner Registry migration ledger is missing"
            )
        db.execute(
            "CREATE TABLE runner_registry_migrations("
            "migration_id TEXT PRIMARY KEY,checksum TEXT NOT NULL,applied_at TEXT NOT NULL)"
        )
    row = db.execute(
        "SELECT checksum FROM runner_registry_migrations WHERE migration_id=?",
        (RUNNER_OWNER_MIGRATION_ID,),
    ).fetchone()
    if row is None:
        if not initialize_ledger:
            raise RunnerRegistryOwnershipMigrationRequired(
                "Runner Registry platform-owner migration is not recorded"
            )
        db.execute(
            "INSERT INTO runner_registry_migrations(migration_id,checksum,applied_at) "
            "VALUES(?,?,datetime('now'))",
            (RUNNER_OWNER_MIGRATION_ID, RUNNER_OWNER_MIGRATION_CHECKSUM),
        )
    elif row[0] != RUNNER_OWNER_MIGRATION_CHECKSUM:
        raise RuntimeError("Runner Registry owner migration checksum mismatch")

    db.execute(
        "CREATE INDEX IF NOT EXISTS local_runners_owner_seen_idx "
        "ON local_runners(owner_kind,last_seen,worker_id)"
    )
    db.execute("""
        CREATE TRIGGER IF NOT EXISTS local_runners_owner_insert
        BEFORE INSERT ON local_runners
        WHEN NEW.owner_kind NOT IN ('platform','quarantined')
        BEGIN SELECT RAISE(ABORT,'invalid Runner Registry owner scope'); END
    """)
    db.execute("""
        CREATE TRIGGER IF NOT EXISTS local_runners_owner_immutable
        BEFORE UPDATE OF owner_kind ON local_runners
        WHEN OLD.owner_kind IS NOT NEW.owner_kind
        BEGIN SELECT RAISE(ABORT,'Runner Registry owner scope is immutable'); END
    """)


def migrate_runner_registry_ownership(database):
    """Explicit offline migration; all legacy Runner rows are quarantined."""
    if not isinstance(database, (str, os.PathLike)) or str(database) in ("", ":memory:"):
        raise ValueError("A durable Runner Registry database path is required")
    path = Path(database).expanduser()
    if not path.is_file() or path.is_symlink():
        raise FileNotFoundError("Runner Registry database must be an existing regular file")
    prepare_private_sqlite_file(str(path))
    with closing(sqlite3.connect(str(path), timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        backup_path = Path(str(path) + ".pre-platform-owner.bak")
        backup_created = False
        backup_complete = False
        try:
            columns = {row[1] for row in db.execute("PRAGMA table_info(local_runners)")}
            if not columns:
                raise RuntimeError("Runner Registry local_runners table does not exist")
            if "owner_kind" in columns:
                _ensure_runner_owner_schema(db, initialize_ledger=False)
                db.commit()
                return False
            if columns.intersection({"tenant_id", "principal_id"}):
                raise RuntimeError("Partial Runner Registry owner schema; manual recovery required")

            if backup_path.exists() or backup_path.is_symlink():
                info = backup_path.lstat()
                if not stat.S_ISREG(info.st_mode):
                    raise FileExistsError("Existing Runner Registry backup is not a regular file")
                if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
                    raise PermissionError(
                        "Existing Runner Registry backup must have owner-only permissions"
                    )
                try:
                    with closing(sqlite3.connect(str(backup_path), timeout=10)) as backup:
                        if (backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                                or _runner_db_digest(db) != _runner_db_digest(backup)):
                            raise FileExistsError(
                                "Existing Runner Registry backup does not match source"
                            )
                except sqlite3.DatabaseError as exc:
                    raise FileExistsError("Existing Runner Registry backup is invalid") from exc
                backup_complete = True
            else:
                flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW
                fd = os.open(str(backup_path), flags, 0o600)
                backup_created = True
                os.close(fd)
                with closing(sqlite3.connect(str(path), timeout=10)) as source, closing(
                    sqlite3.connect(str(backup_path), timeout=10)
                ) as backup:
                    source.backup(backup)
                    if (backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                            or _runner_db_digest(db) != _runner_db_digest(backup)):
                        raise RuntimeError("Runner Registry pre-migration backup verification failed")
                backup_complete = True

            db.execute(
                "ALTER TABLE local_runners ADD COLUMN owner_kind TEXT NOT NULL "
                "DEFAULT 'quarantined' CHECK(owner_kind IN ('platform','quarantined'))"
            )
            _ensure_runner_owner_schema(db, initialize_ledger=True)
            db.commit()
        except Exception:
            db.rollback()
            if backup_created and not backup_complete:
                try:
                    backup_path.unlink()
                except OSError:
                    pass
            raise
    return True


def _now():
    return datetime.now(timezone.utc)


class RunnerRegistry:
    """SQLite registry; worker identity is always supplied by the credential verifier."""

    def __init__(
        self,
        path="dcp-runners.sqlite3",
        stale_after_seconds: int = 60,
        preflight_max_age_seconds: int = 86400,
    ):
        if isinstance(stale_after_seconds, bool) or not isinstance(stale_after_seconds, int) or not 15 <= stale_after_seconds <= 3600:
            raise ValueError("stale_after_seconds must be between 15 and 3600")
        if (
            isinstance(preflight_max_age_seconds, bool)
            or not isinstance(preflight_max_age_seconds, int)
            or not 60 <= preflight_max_age_seconds <= 2592000
        ):
            raise ValueError("preflight_max_age_seconds must be between 60 and 2592000")
        self.path = str(path)
        prepare_private_sqlite_file(self.path)
        self.stale_after_seconds = stale_after_seconds
        self.preflight_max_age_seconds = preflight_max_age_seconds
        self.lock = threading.RLock()
        with self.db() as conn:
            existing = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='local_runners'"
            ).fetchone()
            conn.execute("""
                CREATE TABLE IF NOT EXISTS local_runners (
                    worker_id TEXT PRIMARY KEY,
                    host_os TEXT NOT NULL,
                    capabilities TEXT NOT NULL,
                    state TEXT NOT NULL,
                    registered_at TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    preflight_json TEXT,
                    preflight_reported_at TEXT,
                    owner_kind TEXT NOT NULL CHECK(owner_kind IN ('platform','quarantined'))
                )
            """)
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(local_runners)")}
            if existing is not None and "owner_kind" not in columns:
                raise RunnerRegistryOwnershipMigrationRequired(
                    "Existing Runner Registry requires migrate_runner_registry_ownership() before startup"
                )
            _ensure_runner_owner_schema(conn, initialize_ledger=existing is None)
            if "preflight_json" not in columns:
                conn.execute("ALTER TABLE local_runners ADD COLUMN preflight_json TEXT")
            if "preflight_reported_at" not in columns:
                conn.execute("ALTER TABLE local_runners ADD COLUMN preflight_reported_at TEXT")
            conn.execute("CREATE INDEX IF NOT EXISTS local_runners_seen_idx ON local_runners(last_seen)")

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _validate(worker_id: str, host_os: str, capabilities):
        if not isinstance(worker_id, str) or not _WORKER.fullmatch(worker_id):
            raise ValueError("invalid worker ID")
        if not isinstance(host_os, str) or host_os not in _OS:
            raise ValueError("host_os must be linux, windows, or macos")
        if not isinstance(capabilities, list) or not 1 <= len(capabilities) <= 8:
            raise ValueError("capabilities must be a non-empty array")
        if any(not isinstance(item, str) or item not in _CAPABILITIES for item in capabilities):
            raise ValueError("unsupported Runner capability")
        if len(set(capabilities)) != len(capabilities) or not ({"flutter", "web", "terminal"} & set(capabilities)):
            raise ValueError("capabilities must be unique and include a supported build toolchain")
        # Host identity is stored separately from verified build capabilities.
        # A Windows host without Visual Studio may still build Android/Web, but
        # must not advertise the Windows desktop target.
        if any(item in capabilities and item != host_os for item in _OS):
            raise ValueError("Runner cannot claim another host operating system capability")

    def _decode(self, row):
        if row is None:
            return None
        item = dict(row)
        item.pop("owner_kind", None)
        item["capabilities"] = json.loads(item["capabilities"])
        item["preflight_report"] = (
            json.loads(item["preflight_json"]) if item.get("preflight_json") else None
        )
        item.pop("preflight_json", None)

        # Status is observed at read time. Registration, heartbeat connection,
        # preflight freshness and authorization remain separate signals.
        observed_at = _now()
        item["status_observed_at"] = observed_at.isoformat()
        last_seen = datetime.fromisoformat(item["last_seen"])
        connection_age = (observed_at - last_seen).total_seconds()
        fresh = 0 <= connection_age <= self.stale_after_seconds
        item["connection_age_seconds"] = max(0, int(connection_age))
        item["connection_state"] = (
            "connected" if fresh and item["state"] in ("online", "draining")
            else "disconnected"
        )
        if item["state"] != "draining" and not fresh:
            item["state"] = "offline"

        report_at = item.get("preflight_reported_at")
        has_report = item["preflight_report"] is not None
        item["preflight_age_seconds"] = None
        if not has_report and not report_at:
            item["preflight_evidence_state"] = "not_reported"
        elif has_report and report_at:
            try:
                parsed_report_at = datetime.fromisoformat(report_at)
                report_age = (observed_at - parsed_report_at).total_seconds()
                if report_age < 0:
                    item["preflight_evidence_state"] = "unknown"
                else:
                    item["preflight_age_seconds"] = int(report_age)
                    item["preflight_evidence_state"] = (
                        "fresh" if report_age <= self.preflight_max_age_seconds else "stale"
                    )
            except (TypeError, ValueError, OverflowError):
                item["preflight_evidence_state"] = "unknown"
        else:
            # A report without its receipt time (or vice versa) is incomplete.
            item["preflight_evidence_state"] = "unknown"
        item["preflight_max_age_seconds"] = self.preflight_max_age_seconds
        return item

    def register(
        self, worker_id: str, host_os: str, capabilities: list[str], *, online: bool = True
    ) -> dict:
        if not isinstance(online, bool):
            raise ValueError("online must be a boolean")
        self._validate(worker_id, host_os, capabilities)
        now = _now().isoformat()
        with self.lock, self.db() as conn:
            old = conn.execute(
                "SELECT state,registered_at FROM local_runners WHERE worker_id=? AND owner_kind='platform'", (worker_id,)
            ).fetchone()
            # Enrollment records an installed host without claiming it is live.
            # A currently draining runner remains draining until an owner enables it.
            if old is None:
                conn.execute(
                    "DELETE FROM local_runners WHERE worker_id=? AND owner_kind='quarantined'",
                    (worker_id,),
                )
            state = "draining" if old and old["state"] == "draining" else ("online" if online else "offline")
            registered_at = old["registered_at"] if old else now
            conn.execute("""
                INSERT INTO local_runners(worker_id,host_os,capabilities,state,registered_at,last_seen,owner_kind)
                VALUES(?,?,?,?,?,?, 'platform')
                ON CONFLICT(worker_id) DO UPDATE SET
                    host_os=excluded.host_os, capabilities=excluded.capabilities,
                    state=excluded.state, last_seen=excluded.last_seen
            """, (worker_id, host_os, json.dumps(sorted(capabilities)), state, registered_at, now))
        return self.get(worker_id)

    def record_preflight(self, worker_id: str, report: dict) -> dict:
        """Persist a bounded, credential-free host report from an authenticated agent."""
        expected_report_keys = {
            "schema_version", "host_os", "tools", "detected_capabilities",
            "missing_required_tools", "minimum_agent_prerequisites_met",
            "execution_enabled", "gateway_contacted",
        }
        if (
            not isinstance(worker_id, str) or not _WORKER.fullmatch(worker_id)
            or not isinstance(report, dict)
            or set(report) != expected_report_keys
            or isinstance(report.get("schema_version"), bool)
            or report.get("schema_version") != 1
        ):
            raise ValueError("unsupported Runner preflight report")
        if report.get("execution_enabled") is not False or report.get("gateway_contacted") is not False:
            raise ValueError("preflight report must describe the read-only, non-executing check")
        host_os = report.get("host_os")
        tools = report.get("tools")
        capabilities = report.get("detected_capabilities")
        missing = report.get("missing_required_tools")
        prerequisites = report.get("minimum_agent_prerequisites_met")
        if (
            not isinstance(host_os, str) or host_os not in _OS
            or not isinstance(tools, dict) or len(tools) > 24
            or not isinstance(capabilities, list) or len(capabilities) > 16
            or any(not isinstance(value, str) or value not in _CAPABILITIES for value in capabilities)
            or len(set(capabilities)) != len(capabilities)
            or not isinstance(missing, list) or len(missing) > 16
            or any(not isinstance(value, str) or value not in _PREFLIGHT_TOOLS for value in missing)
            or len(set(missing)) != len(missing)
            or not isinstance(prerequisites, bool)
        ):
            raise ValueError("Runner preflight report fields are invalid")

        sanitized_tools = {}
        for name, value in tools.items():
            if (
                not isinstance(name, str) or name not in _PREFLIGHT_TOOLS
                or not isinstance(value, dict)
                or not set(value).issubset({
                    "installed", "version", "browser_installed", "websocket_routing"
                })
            ):
                raise ValueError("Runner preflight contains an unsupported tool")
            installed = value.get("installed")
            version = value.get("version")
            if not isinstance(installed, bool) or (
                version is not None and (not isinstance(version, str) or len(version) > 240)
            ):
                raise ValueError("Runner preflight tool status is invalid")
            item = {
                "installed": installed,
                "version": _safe_preflight_version(version, installed),
            }
            for extra in ("browser_installed", "websocket_routing"):
                if extra in value:
                    if not isinstance(value[extra], bool):
                        raise ValueError("Runner preflight tool detail is invalid")
                    item[extra] = value[extra]
            sanitized_tools[name] = item

        safe_report = {
            "schema_version": 1,
            "host_os": host_os,
            "tools": sanitized_tools,
            "detected_capabilities": sorted(set(capabilities)),
            "missing_required_tools": list(missing),
            "minimum_agent_prerequisites_met": prerequisites,
            "execution_enabled": False,
            "gateway_contacted": False,
        }
        with self.lock, self.db() as conn:
            row = conn.execute(
                "SELECT host_os,capabilities FROM local_runners WHERE worker_id=? AND owner_kind='platform'",
                (worker_id,),
            ).fetchone()
            if row is None:
                raise WorkerNotFound(worker_id)
            registered_capabilities = set(json.loads(row["capabilities"]))
            if row["host_os"] != host_os or not registered_capabilities.issubset(set(capabilities)):
                raise ValueError("preflight report does not match registered host capabilities")
            conn.execute(
                "UPDATE local_runners SET preflight_json=?,preflight_reported_at=? WHERE worker_id=? AND owner_kind='platform'",
                (json.dumps(safe_report, separators=(",", ":"), sort_keys=True), _now().isoformat(), worker_id),
            )
        return self.get(worker_id)

    def heartbeat(self, worker_id: str) -> dict:
        now = _now().isoformat()
        with self.lock, self.db() as conn:
            row = conn.execute(
                "SELECT state FROM local_runners WHERE worker_id=? AND owner_kind='platform'", (worker_id,)
            ).fetchone()
            if row is None:
                raise WorkerNotFound(worker_id)
            state = "draining" if row["state"] == "draining" else "online"
            conn.execute(
                "UPDATE local_runners SET state=?,last_seen=? WHERE worker_id=? AND owner_kind='platform'",
                (state, now, worker_id),
            )
        return self.get(worker_id)

    def get(self, worker_id: str) -> dict | None:
        with self.lock, self.db() as conn:
            row = conn.execute(
                "SELECT * FROM local_runners WHERE worker_id=? AND owner_kind='platform'", (worker_id,)
            ).fetchone()
        return self._decode(row)

    def list_workers(self) -> list[dict]:
        with self.lock, self.db() as conn:
            rows = conn.execute(
                "SELECT * FROM local_runners WHERE owner_kind='platform' ORDER BY worker_id"
            ).fetchall()
        return [self._decode(row) for row in rows]

    def allowed_targets(self, worker_id: str) -> list[str]:
        worker = self.get(worker_id)
        if not worker or worker["state"] != "online":
            return []
        caps = set(worker["capabilities"])
        targets = []
        if "flutter" in caps:
            targets.append("test")
        if "android" in caps:
            targets.extend(("build", "build_android", "package"))
        if "web" in caps:
            targets.extend(("build_web", "build_static_web", "build_vite", "build_next", "build_angular"))
        if "web" in caps and "playwright" in caps:
            targets.append("test_static_web")
        if "terminal" in caps:
            targets.append("terminal_script")
        if "windows" in caps:
            targets.append("build_windows")
        if "linux" in caps:
            targets.append("build_linux")
        if "macos" in caps:
            targets.append("build_macos")
        if "macos" in caps and "ios" in caps:
            targets.append("build_ios")
        return sorted(set(targets))

    def drain(self, worker_id: str) -> dict:
        with self.lock, self.db() as conn:
            changed = conn.execute(
                "UPDATE local_runners SET state='draining' WHERE worker_id=? AND owner_kind='platform'", (worker_id,)
            ).rowcount
            if not changed:
                raise WorkerNotFound(worker_id)
        return self.get(worker_id)

    def enable(self, worker_id: str) -> dict:
        with self.lock, self.db() as conn:
            changed = conn.execute(
                "UPDATE local_runners SET state='online' WHERE worker_id=? AND owner_kind='platform'", (worker_id,)
            ).rowcount
            if not changed:
                raise WorkerNotFound(worker_id)
        return self.get(worker_id)
