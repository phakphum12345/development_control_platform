"""Explicit owner scopes and offline migration for the durable JobStore."""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import stat
import uuid
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from .sqlite_security import prepare_private_sqlite_file


class JobStoreOwnershipMigrationRequired(RuntimeError):
    pass


@dataclass(frozen=True)
class JobOwner:
    owner_kind: str
    tenant_id: str | None = None
    principal_id: str | None = None

    @classmethod
    def platform(cls) -> "JobOwner":
        return cls("platform")

    @classmethod
    def tenant(cls, tenant_id: str, principal_id: str) -> "JobOwner":
        return cls("tenant", tenant_id, principal_id)

    def validate(self) -> None:
        if self.owner_kind == "platform":
            if self.tenant_id is not None or self.principal_id is not None:
                raise ValueError("Platform jobs cannot carry tenant or principal ownership")
            return
        if self.owner_kind != "tenant":
            raise ValueError("Job owner kind must be platform or tenant")
        for value, label in ((self.tenant_id, "tenant ID"), (self.principal_id, "principal ID")):
            try:
                parsed = uuid.UUID(value)
            except (ValueError, TypeError, AttributeError):
                raise ValueError(f"Invalid job {label}") from None
            if str(parsed) != value:
                raise ValueError(f"Job {label} must use canonical lowercase UUID form")


JOB_OWNER_MIGRATION_ID = "job-owner-scope-v1"
_JOB_OWNER_MIGRATION_SPEC = (
    "jobs.owner_kind:tenant|platform|quarantined;"
    "jobs.tenant_id:nullable; jobs.principal_id:nullable;"
    "legacy_rows=quarantined; tenant_owner_requires_tenant_and_principal;"
    "platform_and_quarantined_forbid_tenant_and_principal;owner_scope_immutable;canonical_uuid_shape"
)
JOB_OWNER_MIGRATION_CHECKSUM = hashlib.sha256(_JOB_OWNER_MIGRATION_SPEC.encode("utf-8")).hexdigest()


def scoped_idempotency_key(owner: JobOwner, key: str) -> str:
    owner.validate()
    scope = owner.owner_kind + "\\0" + (owner.tenant_id or "")
    return hashlib.sha256((scope + "\\0" + key).encode("utf-8")).hexdigest()


def tenant_submission_identity(owner: JobOwner, key: str) -> tuple[str, str]:
    """Return a tenant-scoped digest and stable JobStore ID for one API key."""
    owner.validate()
    if owner.owner_kind != "tenant":
        raise ValueError("Tenant submission identity requires a tenant job owner")
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{8,200}", key):
        raise ValueError("Invalid Idempotency-Key")
    digest = scoped_idempotency_key(owner, key)
    job_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:dcp:tenant-submission:" + digest))
    return digest, job_id



def _sqlite_dump_digest(db: sqlite3.Connection) -> str:
    digest = hashlib.sha256()
    for statement in db.iterdump():
        digest.update(statement.encode("utf-8"))
        digest.update(b"\\n")
    return digest.hexdigest()


def ensure_job_owner_schema(db: sqlite3.Connection) -> None:
    columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
    if not {"owner_kind", "tenant_id", "principal_id"}.issubset(columns):
        raise JobStoreOwnershipMigrationRequired(
            "JobStore tenant ownership migration is required before scoped access"
        )
    db.execute("CREATE INDEX IF NOT EXISTS jobs_owner_recent_idx ON jobs(owner_kind,tenant_id,created_at DESC,id DESC)")
    db.execute("CREATE INDEX IF NOT EXISTS jobs_owner_state_idx ON jobs(owner_kind,tenant_id,state,created_at DESC,id DESC)")
    db.execute("""
        CREATE TRIGGER IF NOT EXISTS jobs_owner_scope_insert
        BEFORE INSERT ON jobs
        WHEN NEW.owner_kind IS NULL OR NEW.owner_kind NOT IN ('tenant','platform','quarantined')
          OR (NEW.owner_kind='tenant' AND
              (NEW.tenant_id IS NULL OR NEW.tenant_id NOT GLOB '[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'
               OR NEW.principal_id IS NULL OR NEW.principal_id NOT GLOB '[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'))
          OR (NEW.owner_kind IN ('platform','quarantined')
              AND (NEW.tenant_id IS NOT NULL OR NEW.principal_id IS NOT NULL))
        BEGIN SELECT RAISE(ABORT,'invalid job owner scope'); END
    """)
    db.execute("""
        CREATE TRIGGER IF NOT EXISTS jobs_owner_scope_update
        BEFORE UPDATE OF owner_kind,tenant_id,principal_id ON jobs
        WHEN NEW.owner_kind IS NULL OR NEW.owner_kind NOT IN ('tenant','platform','quarantined')
          OR (NEW.owner_kind='tenant' AND
              (NEW.tenant_id IS NULL OR NEW.tenant_id NOT GLOB '[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'
               OR NEW.principal_id IS NULL OR NEW.principal_id NOT GLOB '[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f]-[0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]'))
          OR (NEW.owner_kind IN ('platform','quarantined')
              AND (NEW.tenant_id IS NOT NULL OR NEW.principal_id IS NOT NULL))
        BEGIN SELECT RAISE(ABORT,'invalid job owner scope'); END
    """)
    db.execute("""
        CREATE TRIGGER IF NOT EXISTS jobs_owner_scope_immutable
        BEFORE UPDATE OF owner_kind,tenant_id,principal_id ON jobs
        WHEN OLD.owner_kind IS NOT NEW.owner_kind
          OR OLD.tenant_id IS NOT NEW.tenant_id
          OR OLD.principal_id IS NOT NEW.principal_id
        BEGIN SELECT RAISE(ABORT,'job owner scope is immutable'); END
    """)
    db.execute("CREATE TABLE IF NOT EXISTS job_store_migrations (migration_id TEXT PRIMARY KEY, checksum TEXT NOT NULL, applied_at TEXT NOT NULL)")
    row = db.execute(
        "SELECT checksum FROM job_store_migrations WHERE migration_id=?",
        (JOB_OWNER_MIGRATION_ID,),
    ).fetchone()
    if row is None:
        db.execute(
            "INSERT INTO job_store_migrations(migration_id,checksum,applied_at) VALUES(?,?,datetime('now'))",
            (JOB_OWNER_MIGRATION_ID, JOB_OWNER_MIGRATION_CHECKSUM),
        )
    elif row[0] != JOB_OWNER_MIGRATION_CHECKSUM:
        raise RuntimeError("JobStore owner migration checksum mismatch")


def migrate_job_store_ownership(database: str) -> bool:
    """Explicit offline migration. Legacy jobs are quarantined; no tenant is inferred."""
    if not isinstance(database, str) or not database or database == ":memory:":
        raise ValueError("A durable existing JobStore database path is required")
    path = Path(database)
    if not path.is_file():
        raise FileNotFoundError("JobStore database does not exist; refusing to create it")
    prepare_private_sqlite_file(database)
    with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as db:
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("BEGIN IMMEDIATE")
        backup_path = Path(str(path) + ".pre-tenant-ownership.bak")
        backup_created = False
        backup_complete = False
        try:
            rows = db.execute("PRAGMA table_info(jobs)").fetchall()
            if not rows:
                raise RuntimeError("JobStore jobs table does not exist")
            names = {row[1] for row in rows}
            required = {"owner_kind", "tenant_id", "principal_id"}
            if required.issubset(names):
                ensure_job_owner_schema(db)
                db.commit()
                return False
            if required.intersection(names):
                raise RuntimeError("Partial JobStore owner schema; manual recovery required")
            if backup_path.exists() or backup_path.is_symlink():
                info = backup_path.lstat()
                if not stat.S_ISREG(info.st_mode):
                    raise FileExistsError("Existing JobStore backup is not a regular file")
                try:
                    with closing(sqlite3.connect(str(backup_path), timeout=10)) as backup:
                        check = backup.execute("PRAGMA integrity_check").fetchone()[0]
                        if check != "ok" or _sqlite_dump_digest(db) != _sqlite_dump_digest(backup):
                            raise FileExistsError(
                                "Existing JobStore backup does not match the current database; manual review required"
                            )
                except sqlite3.DatabaseError as exc:
                    raise FileExistsError(
                        "Existing JobStore backup is not a valid SQLite snapshot; manual review required"
                    ) from exc
                # A prior interrupted attempt may leave a complete backup while
                # SQLite rolls the schema transaction back. Reuse only an exact,
                # integrity-checked snapshot; never overwrite a colliding backup.
                backup_complete = True
            else:
                flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW
                fd = os.open(str(backup_path), flags, 0o600)
                backup_created = True
                os.close(fd)
                with closing(sqlite3.connect(database, timeout=10, isolation_level=None)) as source, closing(
                    sqlite3.connect(str(backup_path), timeout=10)
                ) as backup:
                    source.backup(backup)
                    check = backup.execute("PRAGMA integrity_check").fetchone()[0]
                    if check != "ok":
                        raise RuntimeError("JobStore pre-migration backup failed integrity_check")
                    if _sqlite_dump_digest(db) != _sqlite_dump_digest(backup):
                        raise RuntimeError("JobStore pre-migration backup does not match the source snapshot")
                backup_complete = True
            db.execute(
                "ALTER TABLE jobs ADD COLUMN owner_kind TEXT NOT NULL DEFAULT 'quarantined' "
                "CHECK(owner_kind IN ('tenant','platform','quarantined'))"
            )
            db.execute("ALTER TABLE jobs ADD COLUMN tenant_id TEXT")
            db.execute("ALTER TABLE jobs ADD COLUMN principal_id TEXT")
            ensure_job_owner_schema(db)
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
