"""Local artifact storage with lease checks, SHA-256 metadata, and safe file access."""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import stat
import threading
from contextlib import closing, contextmanager
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .job_ownership import JobOwner
from .sqlite_security import prepare_private_sqlite_file


_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_WORKER = re.compile(r"^[A-Za-z0-9_.:-]{1,100}$")
_UUID_GLOB = (
    "[0-9a-f]" * 8 + "-" + "[0-9a-f]" * 4 + "-" + "[0-9a-f]" * 4
    + "-" + "[0-9a-f]" * 4 + "-" + "[0-9a-f]" * 12
)


class ArtifactError(RuntimeError):
    """Artifact upload, lookup, or retention failure."""


class ArtifactStoreOwnershipMigrationRequired(RuntimeError):
    """An existing ArtifactStore requires the explicit offline ownership migration."""


ARTIFACT_OWNER_MIGRATION_ID = "artifact-owner-scope-v1"
_ARTIFACT_OWNER_MIGRATION_SPEC = (
    "artifacts.owner_kind:tenant|platform|quarantined;"
    "artifacts.tenant_id:nullable; artifacts.principal_id:nullable;"
    "legacy_rows=quarantined; tenant_owner_requires_tenant_and_principal;"
    "platform_and_quarantined_forbid_tenant_and_principal;owner_scope_immutable;"
    "all_reads_filter_owner_in_sql"
)
ARTIFACT_OWNER_MIGRATION_CHECKSUM = hashlib.sha256(
    _ARTIFACT_OWNER_MIGRATION_SPEC.encode("utf-8")
).hexdigest()


def _sqlite_dump_digest(db):
    digest = hashlib.sha256()
    for statement in db.iterdump():
        digest.update(statement.encode("utf-8"))
        digest.update(b"\\n")
    return digest.hexdigest()


def _validate_artifact_owner(owner):
    if not isinstance(owner, JobOwner):
        raise ArtifactError("an explicit platform or tenant artifact owner is required")
    try:
        owner.validate()
    except (TypeError, ValueError) as exc:
        raise ArtifactError("invalid artifact owner scope") from exc
    if owner.owner_kind not in ("platform", "tenant"):
        raise ArtifactError("quarantined artifacts are not readable")


def _ensure_artifact_owner_objects(db, *, initialize_ledger=False):
    columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
    if not {"owner_kind", "tenant_id", "principal_id"}.issubset(columns):
        raise ArtifactStoreOwnershipMigrationRequired(
            "ArtifactStore owner migration is required before scoped access"
        )
    ledger_exists = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='artifact_store_migrations'"
    ).fetchone()
    if ledger_exists is None:
        if not initialize_ledger:
            raise ArtifactStoreOwnershipMigrationRequired(
                "ArtifactStore owner migration ledger is missing"
            )
        db.execute(
            "CREATE TABLE artifact_store_migrations (migration_id TEXT PRIMARY KEY, "
            "checksum TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
    ledger = db.execute(
        "SELECT checksum FROM artifact_store_migrations WHERE migration_id=?",
        (ARTIFACT_OWNER_MIGRATION_ID,),
    ).fetchone()
    if ledger is None:
        if not initialize_ledger:
            raise ArtifactStoreOwnershipMigrationRequired(
                "ArtifactStore owner migration ledger is missing"
            )
        db.execute(
            "INSERT INTO artifact_store_migrations(migration_id,checksum,applied_at) "
            "VALUES(?,?,datetime('now'))",
            (ARTIFACT_OWNER_MIGRATION_ID, ARTIFACT_OWNER_MIGRATION_CHECKSUM),
        )
    elif ledger[0] != ARTIFACT_OWNER_MIGRATION_CHECKSUM:
        raise RuntimeError("ArtifactStore owner migration checksum mismatch")

    db.execute(
        "CREATE INDEX IF NOT EXISTS artifacts_owner_job_idx "
        "ON artifacts(owner_kind,tenant_id,job_id,created_at,id)"
    )
    db.execute(
        "CREATE INDEX IF NOT EXISTS artifacts_owner_id_idx "
        "ON artifacts(owner_kind,tenant_id,id)"
    )
    db.execute(f"""
        CREATE TRIGGER IF NOT EXISTS artifacts_owner_scope_insert
        BEFORE INSERT ON artifacts
        WHEN NEW.owner_kind NOT IN ('tenant','platform','quarantined')
          OR (NEW.owner_kind='tenant' AND
              (NEW.tenant_id IS NULL OR NEW.tenant_id NOT GLOB '{_UUID_GLOB}'
               OR NEW.principal_id IS NULL OR NEW.principal_id NOT GLOB '{_UUID_GLOB}'))
          OR (NEW.owner_kind IN ('platform','quarantined')
              AND (NEW.tenant_id IS NOT NULL OR NEW.principal_id IS NOT NULL))
        BEGIN SELECT RAISE(ABORT,'invalid artifact owner scope'); END
    """)
    db.execute(f"""
        CREATE TRIGGER IF NOT EXISTS artifacts_owner_scope_update
        BEFORE UPDATE OF owner_kind,tenant_id,principal_id ON artifacts
        WHEN NEW.owner_kind NOT IN ('tenant','platform','quarantined')
          OR (NEW.owner_kind='tenant' AND
              (NEW.tenant_id IS NULL OR NEW.tenant_id NOT GLOB '{_UUID_GLOB}'
               OR NEW.principal_id IS NULL OR NEW.principal_id NOT GLOB '{_UUID_GLOB}'))
          OR (NEW.owner_kind IN ('platform','quarantined')
              AND (NEW.tenant_id IS NOT NULL OR NEW.principal_id IS NOT NULL))
        BEGIN SELECT RAISE(ABORT,'invalid artifact owner scope'); END
    """)
    db.execute("""
        CREATE TRIGGER IF NOT EXISTS artifacts_owner_scope_immutable
        BEFORE UPDATE OF owner_kind,tenant_id,principal_id ON artifacts
        WHEN OLD.owner_kind IS NOT NEW.owner_kind
          OR OLD.tenant_id IS NOT NEW.tenant_id
          OR OLD.principal_id IS NOT NEW.principal_id
        BEGIN SELECT RAISE(ABORT,'artifact owner scope is immutable'); END
    """)


def migrate_artifact_store_ownership(database):
    """Explicit offline migration; legacy rows are quarantined, never inferred."""
    if not isinstance(database, (str, os.PathLike)) or str(database) in ("", ":memory:"):
        raise ValueError("A durable existing ArtifactStore database path is required")
    path = Path(database).expanduser()
    if not path.is_file() or path.is_symlink():
        raise FileNotFoundError("ArtifactStore database does not exist or is not a regular file")
    prepare_private_sqlite_file(str(path))
    with closing(sqlite3.connect(str(path), timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        backup_path = Path(str(path) + ".pre-tenant-ownership.bak")
        backup_created = False
        backup_complete = False
        try:
            columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
            if not columns:
                raise RuntimeError("ArtifactStore artifacts table does not exist")
            required = {"owner_kind", "tenant_id", "principal_id"}
            if required.issubset(columns):
                _ensure_artifact_owner_objects(db, initialize_ledger=False)
                db.commit()
                return False
            if required.intersection(columns):
                raise RuntimeError("Partial ArtifactStore owner schema; manual recovery required")

            if backup_path.exists() or backup_path.is_symlink():
                info = backup_path.lstat()
                if not stat.S_ISREG(info.st_mode):
                    raise FileExistsError("Existing ArtifactStore backup is not a regular file")
                if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
                    raise PermissionError(
                        "Existing ArtifactStore backup must have owner-only permissions"
                    )
                try:
                    with closing(sqlite3.connect(str(backup_path), timeout=10)) as backup:
                        if (backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                                or _sqlite_dump_digest(db) != _sqlite_dump_digest(backup)):
                            raise FileExistsError(
                                "Existing ArtifactStore backup does not match source; manual review required"
                            )
                except sqlite3.DatabaseError as exc:
                    raise FileExistsError(
                        "Existing ArtifactStore backup is not a valid SQLite snapshot"
                    ) from exc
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
                            or _sqlite_dump_digest(db) != _sqlite_dump_digest(backup)):
                        raise RuntimeError("ArtifactStore pre-migration backup verification failed")
                backup_complete = True

            db.execute(
                "ALTER TABLE artifacts ADD COLUMN owner_kind TEXT NOT NULL DEFAULT 'quarantined' "
                "CHECK(owner_kind IN ('tenant','platform','quarantined'))"
            )
            db.execute("ALTER TABLE artifacts ADD COLUMN tenant_id TEXT")
            db.execute("ALTER TABLE artifacts ADD COLUMN principal_id TEXT")
            _ensure_artifact_owner_objects(db, initialize_ledger=True)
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


class ArtifactStore:
    """Store immutable artifact blobs beneath a private root and index their hashes."""

    def __init__(self, root: str | os.PathLike, max_artifact_bytes: int = 100 * 1024 * 1024):
        raw = Path(root).expanduser()
        if not raw.is_absolute():
            raise ValueError("artifact root must be an absolute path")
        if isinstance(max_artifact_bytes, bool) or not isinstance(max_artifact_bytes, int) or not 1024 <= max_artifact_bytes <= 1024 * 1024 * 1024:
            raise ValueError("max_artifact_bytes must be between 1 KiB and 1 GiB")
        if raw.exists() and raw.is_symlink():
            raise ArtifactError("artifact root must not be a symlink")
        raw.mkdir(parents=True, exist_ok=True, mode=0o700)
        if raw.is_symlink() or not raw.is_dir():
            raise ArtifactError("artifact root is not a safe directory")
        self.root = raw.resolve(strict=True)
        if self.root in (Path("/"), Path.home().resolve()):
            raise ArtifactError("artifact root cannot be a filesystem or home root")
        os.chmod(self.root, 0o700)
        self.max_artifact_bytes = max_artifact_bytes
        self.database = self.root / "metadata.sqlite3"
        self.lock = threading.RLock()
        with self._db() as db:
            existing = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='artifacts'"
            ).fetchone()
            db.execute("""
                CREATE TABLE IF NOT EXISTS artifacts (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    worker_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    storage_key TEXT NOT NULL UNIQUE,
                    size INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    owner_kind TEXT NOT NULL CHECK(owner_kind IN ('tenant','platform','quarantined')),
                    tenant_id TEXT,
                    principal_id TEXT,
                    CHECK((owner_kind='tenant' AND tenant_id IS NOT NULL AND principal_id IS NOT NULL) OR
                          (owner_kind IN ('platform','quarantined') AND tenant_id IS NULL AND principal_id IS NULL))
                )
            """)
            if existing is None:
                _ensure_artifact_owner_objects(db, initialize_ledger=True)
            else:
                columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
                if not {"owner_kind", "tenant_id", "principal_id"}.issubset(columns):
                    raise ArtifactStoreOwnershipMigrationRequired(
                        "Existing ArtifactStore requires migrate_artifact_store_ownership() before startup"
                    )
                _ensure_artifact_owner_objects(db, initialize_ledger=False)
            db.execute("CREATE INDEX IF NOT EXISTS artifacts_job_idx ON artifacts(job_id,created_at)")
        try:
            os.chmod(self.database, 0o600)
        except OSError:
            pass

    @contextmanager
    def _db(self):
        conn = sqlite3.connect(self.database, timeout=10)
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
    def _validate_identity(job_id: str, worker_id: str, name: str, size: int):
        try:
            if str(uuid.UUID(job_id)) != job_id:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise ArtifactError("invalid job ID") from None
        if not isinstance(worker_id, str) or not _WORKER.fullmatch(worker_id):
            raise ArtifactError("invalid worker identity")
        if not isinstance(name, str) or not _NAME.fullmatch(name) or name in (".", ".."):
            raise ArtifactError("invalid artifact filename")
        if isinstance(size, bool) or not isinstance(size, int) or size < 1:
            raise ArtifactError("artifact size must be positive")

    @staticmethod
    def _assert_lease(job_store, job_id: str, worker_id: str, lease_generation: int):
        try:
            with job_store.lease_guard(job_id, worker_id, lease_generation) as row:
                return row
        except (ValueError, RuntimeError) as exc:
            raise ArtifactError("Runner does not own the current fenced Job lease") from exc

    def store(self, job_store, job_id: str, worker_id: str, lease_generation: int, name: str, source, size: int) -> dict:
        self._validate_identity(job_id, worker_id, name, size)
        if size > self.max_artifact_bytes:
            raise ArtifactError("artifact exceeds configured size limit")
        job = self._assert_lease(job_store, job_id, worker_id, lease_generation)
        owner = self._owner_from_job(job)
        job_dir = self.root / job_id
        if job_dir.exists() and job_dir.is_symlink():
            raise ArtifactError("artifact job directory must not be a symlink")
        job_dir.mkdir(mode=0o700, exist_ok=True)
        if job_dir.resolve(strict=True).parent != self.root:
            raise ArtifactError("artifact path escaped configured root")
        artifact_id = str(uuid.uuid4())
        storage_key = artifact_id + ".blob"
        final_path = job_dir / storage_key
        temp_path = job_dir / (artifact_id + ".tmp")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        digest = hashlib.sha256()
        remaining = size
        try:
            fd = os.open(temp_path, flags, 0o600)
            with os.fdopen(fd, "wb") as output:
                while remaining:
                    chunk = source.read(min(1024 * 1024, remaining))
                    if not chunk:
                        raise ArtifactError("artifact upload ended before Content-Length")
                    if not isinstance(chunk, bytes) or len(chunk) > remaining:
                        raise ArtifactError("artifact upload stream returned invalid data")
                    output.write(chunk)
                    digest.update(chunk)
                    remaining -= len(chunk)
                output.flush()
                os.fsync(output.fileno())
            try:
                with job_store.lease_guard(job_id, worker_id, lease_generation) as leased_job:
                    if self._owner_from_job(leased_job) != owner:
                        raise ArtifactError("parent Job owner changed before artifact commit")
                    os.replace(temp_path, final_path)
                    metadata = {
                        "id": artifact_id, "job_id": job_id, "worker_id": worker_id,
                        "name": name, "size": size, "sha256": digest.hexdigest(),
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    }
                    with self.lock, self._db() as db:
                        db.execute(
                            "INSERT INTO artifacts(id,job_id,worker_id,name,storage_key,size,sha256,created_at,owner_kind,tenant_id,principal_id) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (artifact_id, job_id, worker_id, name, storage_key, size,
                             metadata["sha256"], metadata["created_at"], owner.owner_kind,
                             owner.tenant_id, owner.principal_id),
                        )
            except (ValueError, RuntimeError) as exc:
                raise ArtifactError("Runner does not own the current fenced Job lease") from exc
            return {key: value for key, value in metadata.items() if key != "worker_id"}
        except Exception:
            for path in (temp_path, final_path):
                try:
                    path.unlink()
                except FileNotFoundError:
                    pass
            try:
                job_dir.rmdir()
            except OSError:
                # Another upload may already be using this job directory.
                pass
            raise

    @staticmethod
    def _owner_from_job(job):
        if not isinstance(job, dict):
            raise ArtifactError("parent Job ownership is unavailable")
        if job.get("owner_kind") == "platform":
            return JobOwner.platform()
        if job.get("owner_kind") == "tenant":
            try:
                return JobOwner.tenant(job["tenant_id"], job["principal_id"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ArtifactError("parent Job owner scope is invalid") from exc
        raise ArtifactError("parent Job is quarantined or has no verified owner")

    @staticmethod
    def _metadata(row):
        return {
            "id": row["id"], "job_id": row["job_id"], "name": row["name"],
            "size": row["size"], "sha256": row["sha256"],
            "created_at": row["created_at"],
        }

    @staticmethod
    def _validate_job_id(job_id):
        try:
            if str(uuid.UUID(job_id)) != job_id:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise ArtifactError("invalid job ID") from None

    @staticmethod
    def _validate_artifact_id(artifact_id):
        try:
            if str(uuid.UUID(artifact_id)) != artifact_id:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise ArtifactError("invalid artifact ID") from None

    def list_for_owner(self, job_id, owner):
        self._validate_job_id(job_id)
        _validate_artifact_owner(owner)
        with self.lock, self._db() as db:
            rows = db.execute(
                "SELECT id,job_id,name,size,sha256,created_at FROM artifacts "
                "WHERE job_id=? AND owner_kind=? AND tenant_id IS ? ORDER BY created_at,id",
                (job_id, owner.owner_kind, owner.tenant_id),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_for_job(self, job_id):
        """Compatibility API intentionally limited to platform-owned artifacts."""
        return self.list_for_owner(job_id, JobOwner.platform())

    def get_for_owner(self, artifact_id, owner):
        self._validate_artifact_id(artifact_id)
        _validate_artifact_owner(owner)
        with self.lock, self._db() as db:
            row = db.execute(
                "SELECT * FROM artifacts WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                (artifact_id, owner.owner_kind, owner.tenant_id),
            ).fetchone()
        if row is None:
            raise ArtifactError("artifact not found")
        job_dir = self.root / row["job_id"]
        path = job_dir / row["storage_key"]
        if job_dir.is_symlink() or path.is_symlink() or not path.is_file():
            raise ArtifactError("artifact storage entry is missing or unsafe")
        if path.resolve(strict=True).parent != job_dir.resolve(strict=True):
            raise ArtifactError("artifact path escaped storage root")
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_size != row["size"]:
            raise ArtifactError("artifact storage integrity check failed")
        return self._metadata(row), path

    def get(self, artifact_id):
        """Compatibility API intentionally limited to platform-owned artifacts."""
        return self.get_for_owner(artifact_id, JobOwner.platform())

    def open_for_owner(self, artifact_id, owner):
        metadata, path = self.get_for_owner(artifact_id, owner)
        flags = os.O_RDONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(path, flags)
        handle = os.fdopen(fd, "rb")
        digest = hashlib.sha256()
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
        if digest.hexdigest() != metadata["sha256"]:
            handle.close()
            raise ArtifactError("artifact SHA-256 integrity check failed")
        handle.seek(0)
        return metadata, handle

    def open(self, artifact_id):
        """Compatibility API intentionally limited to platform-owned artifacts."""
        return self.open_for_owner(artifact_id, JobOwner.platform())

    def prune(self, retention_days: int = 30) -> int:
        if isinstance(retention_days, bool) or not isinstance(retention_days, int) or not 1 <= retention_days <= 3650:
            raise ValueError("retention_days must be between 1 and 3650")
        cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
        removed = 0
        with self.lock, self._db() as db:
            rows = db.execute(
                "SELECT id,job_id,storage_key FROM artifacts WHERE created_at<?", (cutoff,)
            ).fetchall()
            for row in rows:
                path = self.root / row["job_id"] / row["storage_key"]
                try:
                    if not path.is_symlink():
                        path.unlink(missing_ok=True)
                finally:
                    db.execute("DELETE FROM artifacts WHERE id=?", (row["id"],))
                    removed += 1
        return removed
