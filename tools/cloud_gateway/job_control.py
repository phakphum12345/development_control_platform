"""Local-first durable job queue. This module never executes repository code."""
import hashlib
import json
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .job_ownership import (
    JOB_OWNER_MIGRATION_CHECKSUM, JOB_OWNER_MIGRATION_ID,
    JobOwner, JobStoreOwnershipMigrationRequired,
    ensure_job_owner_schema, scoped_idempotency_key,
)

from .sqlite_security import prepare_private_sqlite_file
from .terminal_catalog import preview_template
from .terminal_execution_contract import template_version_digest
from .terminal_grants import TerminalGrantStore

class JobConflict(RuntimeError):
    pass

class JobNotFound(KeyError):
    pass

def utcnow():
    return datetime.now(timezone.utc)

class JobStore:
    """SQLite job lifecycle: queued, running, cancel_requested, and terminal states."""
    def __init__(self, path="dcp-jobs.sqlite3"):
        self.path = str(path)
        self.lock = threading.RLock()
        database_existed = Path(self.path).is_file() and Path(self.path).stat().st_size > 0
        prepare_private_sqlite_file(self.path)
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, idem TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL,
                    repository TEXT NOT NULL, commit_sha TEXT NOT NULL, target TEXT NOT NULL,
                    state TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL, worker TEXT, last_worker TEXT, lease_until TEXT,
                    lease_generation INTEGER NOT NULL DEFAULT 0,
                    cancel_at TEXT, result TEXT, error_code TEXT,
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL DEFAULT 3,
                    checkpoint_json TEXT,
                    checkpoint_seq INTEGER NOT NULL DEFAULT 0,
                    checkpoint_sha256 TEXT,
                    retry_after TEXT,
                    owner_kind TEXT NOT NULL CHECK(owner_kind IN ('tenant','platform','quarantined')),
                    tenant_id TEXT,
                    principal_id TEXT,
                    CHECK((owner_kind='tenant' AND tenant_id IS NOT NULL AND principal_id IS NOT NULL) OR
                          (owner_kind IN ('platform','quarantined') AND tenant_id IS NULL AND principal_id IS NULL))
                );
                CREATE INDEX IF NOT EXISTS jobs_queue_idx ON jobs(state, created_at);
                CREATE TABLE IF NOT EXISTS job_events (
                    id INTEGER PRIMARY KEY, job_id TEXT NOT NULL, event TEXT NOT NULL,
                    detail TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS job_logs (
                    id INTEGER PRIMARY KEY, job_id TEXT NOT NULL, stream TEXT NOT NULL,
                    message TEXT NOT NULL, created_at TEXT NOT NULL
                );
            """)
            # Preserve execution provenance separately from the active lease owner.
            columns = {row["name"] for row in db.execute("PRAGMA table_info(jobs)")}
            if "last_worker" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN last_worker TEXT")
            if "lease_generation" not in columns:
                # Additive-only migration preserves every pre-existing job row.
                db.execute("ALTER TABLE jobs ADD COLUMN lease_generation INTEGER NOT NULL DEFAULT 0")
            if "attempt_count" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0")
            if "max_attempts" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 3")
            if "checkpoint_json" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN checkpoint_json TEXT")
            if "checkpoint_seq" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN checkpoint_seq INTEGER NOT NULL DEFAULT 0")
            if "checkpoint_sha256" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN checkpoint_sha256 TEXT")
            if "retry_after" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN retry_after TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS jobs_retry_idx ON jobs(state,retry_after,created_at)")
            owner_columns = {row["name"] for row in db.execute("PRAGMA table_info(jobs)")}
            self.ownership_ready = {"owner_kind", "tenant_id", "principal_id"}.issubset(owner_columns)
            if self.ownership_ready and not database_existed:
                # Fresh database initialization is distinct from migrating an
                # existing legacy database. Existing databases are read-only here.
                ensure_job_owner_schema(db)
            elif self.ownership_ready:
                ledger_table = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='job_store_migrations'"
                ).fetchone()
                if ledger_table is None:
                    raise JobStoreOwnershipMigrationRequired(
                        "JobStore owner migration ledger is missing; run the explicit offline migration"
                    )
                ledger = db.execute(
                    "SELECT checksum FROM job_store_migrations WHERE migration_id=?",
                    (JOB_OWNER_MIGRATION_ID,),
                ).fetchone()
                if ledger is None:
                    raise JobStoreOwnershipMigrationRequired(
                        "JobStore owner migration ledger is missing; run the explicit offline migration"
                    )
                if ledger["checksum"] != JOB_OWNER_MIGRATION_CHECKSUM:
                    raise RuntimeError("JobStore owner migration checksum mismatch")
                objects = {
                    (row["type"], row["name"])
                    for row in db.execute(
                        "SELECT type,name FROM sqlite_master WHERE name IN "
                        "('jobs_owner_recent_idx','jobs_owner_state_idx',"
                        "'jobs_owner_scope_insert','jobs_owner_scope_update','jobs_owner_scope_immutable')"
                    )
                }
                required_objects = {
                    ("index", "jobs_owner_recent_idx"), ("index", "jobs_owner_state_idx"),
                    ("trigger", "jobs_owner_scope_insert"), ("trigger", "jobs_owner_scope_update"),
                    ("trigger", "jobs_owner_scope_immutable"),
                }
                if not required_objects.issubset(objects):
                    raise JobStoreOwnershipMigrationRequired(
                        "JobStore owner schema is incomplete; run the explicit offline migration"
                    )

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            conn.close()
            raise RuntimeError("JobStore SQLite foreign-key enforcement is unavailable")
        try:
            yield conn
        finally:
            conn.close()

    @staticmethod
    def _decode_checkpoint(checkpoint_json, checkpoint_sha256):
        if checkpoint_json is None:
            return None, "absent"
        if not isinstance(checkpoint_json, str):
            return None, "invalid_encoding"
        if len(checkpoint_json) > 32768:
            return None, "oversized"
        if checkpoint_sha256 is None:
            return None, "missing_digest"
        if not isinstance(checkpoint_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint_sha256):
            return None, "malformed_digest"
        try:
            checkpoint_bytes = checkpoint_json.encode("utf-8")
        except UnicodeError:
            return None, "invalid_encoding"
        if len(checkpoint_bytes) > 32768:
            return None, "oversized"
        if hashlib.sha256(checkpoint_bytes).hexdigest() != checkpoint_sha256:
            return None, "digest_mismatch"
        try:
            checkpoint = json.loads(checkpoint_json)
        except (ValueError, RecursionError):
            return None, "malformed_json"
        if not isinstance(checkpoint, dict):
            return None, "non_object"
        return checkpoint, "verified"

    @staticmethod
    def _decode(row):
        if row is None:
            return None
        item = dict(row)
        for key in ("payload", "result"):
            item[key] = json.loads(item[key]) if item[key] else None
        checkpoint, integrity = JobStore._decode_checkpoint(
            item.pop("checkpoint_json", None), item.get("checkpoint_sha256")
        )
        item["checkpoint"] = checkpoint
        item["checkpoint_integrity"] = integrity
        return item

    @staticmethod
    def _event(db, job_id, event, detail=None):
        db.execute(
            "INSERT INTO job_events(job_id,event,detail,created_at) VALUES(?,?,?,?)",
            (job_id, event, json.dumps(detail or {}, sort_keys=True), utcnow().isoformat()),
        )

    def create(self, payload, idempotency_key, *, owner: JobOwner, job_id=None, event_detail=None, initial_state="queued"):
        if not isinstance(owner, JobOwner):
            raise ValueError("Explicit JobOwner is required")
        owner.validate()
        if not self.ownership_ready:
            raise JobStoreOwnershipMigrationRequired("JobStore owner migration is required before creating jobs")
        if not isinstance(idempotency_key, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{8,200}", idempotency_key):
            raise ValueError("Invalid Idempotency-Key")
        if not isinstance(payload, dict):
            raise ValueError("Job payload must be an object")
        if event_detail is not None:
            if not isinstance(event_detail, dict) or len(event_detail) > 16:
                raise ValueError("Job event detail must be a bounded object")
            try:
                encoded_event_detail = json.dumps(
                    event_detail, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            except (TypeError, ValueError):
                raise ValueError("Job event detail must be JSON serializable") from None
            if len(encoded_event_detail) > 4096:
                raise ValueError("Job event detail exceeds the allowed size")
        if initial_state not in {"queued", "authorization_pending"}:
            raise ValueError("Invalid initial job state")
        if initial_state == "authorization_pending" and owner.owner_kind != "tenant":
            raise ValueError("Authorization-pending jobs must be tenant-owned")
        source_type = payload.get("source_type", "github")
        target = payload.get("target", "test")
        if target not in ("test", "build", "package", "build_android", "build_web", "build_windows",
                          "build_linux", "build_macos", "build_ios", "build_static_web", "build_vite", "build_next", "build_angular", "test_static_web", "terminal_script"):
            raise ValueError("Unsupported target")
        if source_type == "github":
            if target == "terminal_script":
                raise ValueError("Terminal script jobs require an app-authorized local project workspace")
            if not set(payload).issubset({"source_type", "repository", "commit_sha", "target"}):
                raise ValueError("Unsupported GitHub job payload fields")
            repository, sha = payload.get("repository"), payload.get("commit_sha")
            if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", repository):
                raise ValueError("Invalid repository")
            if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
                raise ValueError("Invalid commit SHA")
            normalized = {
                "source_type": "github", "source_id": repository, "source_sha256": None,
                "repository": repository, "commit_sha": sha, "target": target,
            }
        elif source_type == "local_folder":
            if set(payload) != {"source_type", "project_id", "snapshot_sha256", "target"}:
                raise ValueError("Local Folder jobs require only project_id, snapshot_sha256, and target")
            project_id, snapshot_sha = payload.get("project_id"), payload.get("snapshot_sha256")
            try:
                parsed_project_id = uuid.UUID(project_id)
            except (ValueError, TypeError, AttributeError):
                raise ValueError("Invalid local project ID") from None
            if str(parsed_project_id) != project_id:
                raise ValueError("Local project ID must use canonical lowercase UUID form")
            if not isinstance(snapshot_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", snapshot_sha):
                raise ValueError("Invalid local project snapshot SHA-256")
            if target not in ("build_static_web", "test_static_web"):
                raise ValueError("Local Folder jobs support static web build or Playwright test targets only; dependency-managed frameworks are deferred")
            repository = "local-folder/" + project_id
            sha = hashlib.sha1(("dcp-local-folder:" + project_id + ":" + snapshot_sha).encode("utf-8")).hexdigest()
            normalized = {
                "source_type": "local_folder", "source_id": project_id,
                "source_sha256": snapshot_sha, "repository": repository,
                "commit_sha": sha, "target": target,
            }
        elif source_type == "terminal_script":
            required = {
                "source_type", "project_id", "workspace_id", "snapshot_sha256",
                "target", "template_id", "parameters", "authorization_id",
                "template_digest", "parameters_sha256",
            }
            if set(payload) != required or target != "terminal_script":
                raise ValueError("Terminal jobs require only the typed, app-authorized execution fields")
            identifiers = ("project_id", "workspace_id", "authorization_id")
            for field in identifiers:
                try:
                    parsed = uuid.UUID(payload[field])
                except (ValueError, TypeError, AttributeError):
                    raise ValueError(f"Invalid Terminal {field}") from None
                if str(parsed) != payload[field]:
                    raise ValueError(f"Terminal {field} must use canonical lowercase UUID form")
            project_id = payload["project_id"]
            workspace_id = payload["workspace_id"]
            snapshot_sha = payload["snapshot_sha256"]
            if not isinstance(snapshot_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", snapshot_sha):
                raise ValueError("Invalid Terminal workspace snapshot SHA-256")
            template_id = payload["template_id"]
            if not isinstance(template_id, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", template_id):
                raise ValueError("Invalid Terminal template ID")
            parameters = payload["parameters"]
            if not isinstance(parameters, dict) or len(parameters) > 16:
                raise ValueError("Terminal parameters must be a bounded object")
            try:
                preview = preview_template(template_id, parameters)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"Invalid Terminal template parameters: {exc}") from None
            if (preview.get("execution_enabled") is not True
                    or preview.get("mutation_class") != "read-only"
                    or preview.get("network") != "denied"
                    or preview.get("approval_required") is not False):
                raise ValueError("Terminal execution is disabled or outside the read-only MVP policy")
            normalized_parameters = preview.get("parameter_values")
            if not isinstance(normalized_parameters, dict):
                raise ValueError("Terminal template parameter normalization failed")
            expected_template_digest = template_version_digest(template_id, parameters)
            expected_parameters_digest = TerminalGrantStore.parameters_digest(normalized_parameters)
            if payload["template_digest"] != expected_template_digest:
                raise ValueError("Terminal template version digest does not match the trusted catalog")
            if payload["parameters_sha256"] != expected_parameters_digest:
                raise ValueError("Terminal parameter digest does not match normalized parameters")
            repository = "local-terminal/" + project_id
            sha = hashlib.sha1(
                ("dcp-terminal:" + project_id + ":" + workspace_id + ":" + snapshot_sha).encode("utf-8")
            ).hexdigest()
            normalized = {
                "source_type": "terminal_script",
                "source_id": project_id,
                "source_sha256": snapshot_sha,
                "repository": repository,
                "commit_sha": sha,
                "target": "terminal_script",
                "project_id": project_id,
                "workspace_id": workspace_id,
                "snapshot_sha256": snapshot_sha,
                "template_id": template_id,
                "parameters": normalized_parameters,
                "authorization_id": payload["authorization_id"],
                "template_digest": expected_template_digest,
                "parameters_sha256": expected_parameters_digest,
            }
        else:
            raise ValueError("Unsupported job source type")
        fingerprint = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
        if job_id is None:
            job_id = str(uuid.uuid4())
        else:
            try:
                parsed_job_id = uuid.UUID(job_id)
            except (ValueError, TypeError, AttributeError):
                raise ValueError("Invalid supplied Job ID") from None
            if str(parsed_job_id) != job_id:
                raise ValueError("Supplied Job ID must use canonical lowercase UUID form")
        timestamp = utcnow().isoformat()
        scoped_idem = scoped_idempotency_key(owner, idempotency_key)
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT * FROM jobs WHERE idem=? AND owner_kind=? AND tenant_id IS ?",
                (scoped_idem, owner.owner_kind, owner.tenant_id),
            ).fetchone()
            if old:
                if old["fingerprint"] != fingerprint:
                    raise JobConflict("Idempotency key conflict")
                db.execute("COMMIT")
                return self._decode(old), False
            max_attempts = 1 if source_type == "terminal_script" else 3
            db.execute(
                "INSERT INTO jobs(id,idem,fingerprint,repository,commit_sha,target,state,payload,created_at,updated_at,max_attempts,owner_kind,tenant_id,principal_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (job_id, scoped_idem, fingerprint, repository, sha, target, initial_state,
                 json.dumps(normalized), timestamp, timestamp, max_attempts,
                 owner.owner_kind, owner.tenant_id, owner.principal_id),
            )
            queued_detail = dict(event_detail or {})
            queued_detail["source_type"] = normalized["source_type"]
            self._event(db, job_id, initial_state, queued_detail)
            db.execute("COMMIT")
        return self.get_for_owner(job_id, owner), True

    def create_platform(self, payload, idempotency_key, *, job_id=None):
        return self.create(payload, idempotency_key, owner=JobOwner.platform(), job_id=job_id)

    def create_for_tenant(self, payload, idempotency_key, *, tenant_id, principal_id, job_id=None):
        owner = JobOwner.tenant(tenant_id, principal_id)
        return self.create(payload, idempotency_key, owner=owner, job_id=job_id)

    def get(self, job_id):
        with self.lock, self.db() as db:
            return self._decode(db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone())

    def list_recent(self, limit=50):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("Invalid limit")
        with self.lock, self.db() as db:
            rows = db.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,))
            return [self._decode(row) for row in rows]


    def _require_owner_scope(self, owner):
        if not isinstance(owner, JobOwner):
            raise ValueError("Explicit JobOwner is required")
        owner.validate()
        if not self.ownership_ready:
            raise JobStoreOwnershipMigrationRequired("JobStore owner migration is required before scoped access")

    def get_for_owner(self, job_id, owner):
        self._require_owner_scope(owner)
        with self.lock, self.db() as db:
            row = db.execute(
                "SELECT * FROM jobs WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                (job_id, owner.owner_kind, owner.tenant_id),
            ).fetchone()
            if row is None:
                raise JobNotFound(job_id)
            return self._decode(row)

    def get_by_idempotency_key_for_owner(self, idempotency_key, owner):
        self._require_owner_scope(owner)
        if not isinstance(idempotency_key, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{8,200}", idempotency_key):
            raise ValueError("Invalid Idempotency-Key")
        scoped_key = scoped_idempotency_key(owner, idempotency_key)
        with self.lock, self.db() as db:
            row = db.execute(
                "SELECT * FROM jobs WHERE idem=? AND owner_kind=? AND tenant_id IS ?",
                (scoped_key, owner.owner_kind, owner.tenant_id),
            ).fetchone()
            return self._decode(row) if row is not None else None

    def list_for_owner(self, owner, limit=50, *, before_created_at=None, before_id=None,
                       state=None, target=None, search=None):
        self._require_owner_scope(owner)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("Invalid limit")
        if (before_created_at is None) != (before_id is None):
            raise ValueError("Both pagination cursor fields are required")
        clauses = ["owner_kind=?", "tenant_id IS ?"]
        params = [owner.owner_kind, owner.tenant_id]
        if state is not None:
            if not isinstance(state, str) or state not in {
                "queued", "authorization_pending", "running", "cancel_requested", "retry_wait", "unknown",
                "succeeded", "failed", "cancelled"
            }:
                raise ValueError("Invalid state filter")
            clauses.append("state=?")
            params.append(state)
        if target is not None:
            if not isinstance(target, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", target):
                raise ValueError("Invalid target filter")
            clauses.append("target=?")
            params.append(target)
        if search is not None:
            if not isinstance(search, str) or not 1 <= len(search) <= 100:
                raise ValueError("Invalid search")
            clauses.append("(repository LIKE ? OR target LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])
        if before_created_at is not None:
            if not isinstance(before_created_at, str) or not isinstance(before_id, str):
                raise ValueError("Invalid pagination cursor")
            clauses.append("(created_at < ? OR (created_at=? AND id < ?))")
            params.extend([before_created_at, before_created_at, before_id])
        params.append(limit)
        with self.lock, self.db() as db:
            rows = db.execute(
                "SELECT * FROM jobs WHERE " + " AND ".join(clauses) +
                " ORDER BY created_at DESC,id DESC LIMIT ?",
                params,
            )
            return [self._decode(row) for row in rows]

    def count_for_owner(self, owner, *, state=None, target=None):
        self._require_owner_scope(owner)
        clauses = ["owner_kind=?", "tenant_id IS ?"]
        params = [owner.owner_kind, owner.tenant_id]
        if state is not None:
            if not isinstance(state, str) or state not in {
                "queued", "authorization_pending", "running", "cancel_requested", "retry_wait", "unknown",
                "succeeded", "failed", "cancelled"
            }:
                raise ValueError("Invalid state filter")
            clauses.append("state=?")
            params.append(state)
        if target is not None:
            if not isinstance(target, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", target):
                raise ValueError("Invalid target filter")
            clauses.append("target=?")
            params.append(target)
        with self.lock, self.db() as db:
            return db.execute(
                "SELECT COUNT(*) FROM jobs WHERE " + " AND ".join(clauses), params
            ).fetchone()[0]

    def events_for_owner(self, job_id, owner):
        self._require_owner_scope(owner)
        with self.lock, self.db() as db:
            rows = db.execute(
                "SELECT j.id AS parent_id,e.id,e.event,e.detail,e.created_at "
                "FROM jobs j LEFT JOIN job_events e ON e.job_id=j.id "
                "WHERE j.id=? AND j.owner_kind=? AND j.tenant_id IS ? ORDER BY e.id",
                (job_id, owner.owner_kind, owner.tenant_id),
            ).fetchall()
            if not rows:
                raise JobNotFound(job_id)
            return [{"id": row["id"], "event": row["event"],
                     "detail": json.loads(row["detail"]), "created_at": row["created_at"]}
                    for row in rows if row["id"] is not None]

    def logs_for_owner(self, job_id, owner, after_id=0, limit=500):
        self._require_owner_scope(owner)
        if isinstance(after_id, bool) or not isinstance(after_id, int) or after_id < 0:
            raise ValueError("Invalid after_id")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("Invalid limit")
        with self.lock, self.db() as db:
            rows = db.execute(
                "SELECT l.id,l.job_id,l.stream,l.message,l.created_at "
                "FROM jobs j LEFT JOIN job_logs l ON l.job_id=j.id AND l.id>? "
                "WHERE j.id=? AND j.owner_kind=? AND j.tenant_id IS ? "
                "ORDER BY l.id LIMIT ?",
                (after_id, job_id, owner.owner_kind, owner.tenant_id, limit),
            ).fetchall()
            if not rows:
                raise JobNotFound(job_id)
            return [dict(row) for row in rows if row["id"] is not None]

    def record_authorization_reservation(self, job_id, owner, event_detail):
        """Journal each tenant submission reservation while its job remains inert."""
        self._require_owner_scope(owner)
        if owner.owner_kind != "tenant":
            raise ValueError("Only tenant jobs can record repository authorization reservations")
        if not isinstance(event_detail, dict) or len(event_detail) > 16:
            raise ValueError("Reservation event detail must be a bounded object")
        required = {
            "actor_principal_id", "issuer", "audience", "tenant_id", "action",
            "grant_id", "grant_version", "repository_id", "installation_id",
            "reservation_id", "reservation_expires_at",
            "submission_intent_id", "submission_intent_expires_at",
        }
        if not required.issubset(event_detail):
            raise ValueError("Reservation event detail is incomplete")
        if event_detail.get("tenant_id") != owner.tenant_id or event_detail.get("action") != "jobs.submit":
            raise ValueError("Reservation event detail does not match the tenant submission scope")
        actor_id = event_detail.get("actor_principal_id")
        try:
            parsed_actor = uuid.UUID(actor_id) if isinstance(actor_id, str) else None
        except (TypeError, ValueError, AttributeError):
            parsed_actor = None
        if parsed_actor is None or str(parsed_actor) != actor_id:
            raise ValueError("Reservation actor must be a canonical principal UUID")
        for key in ("issuer", "audience"):
            if not isinstance(event_detail.get(key), str) or not event_detail[key]:
                raise ValueError("Verified reservation identity is required")
        for key in ("grant_id", "reservation_id"):
            value = event_detail.get(key)
            try:
                parsed = uuid.UUID(value) if isinstance(value, str) else None
            except (ValueError, TypeError, AttributeError):
                parsed = None
            if parsed is None or str(parsed) != value:
                raise ValueError("Reservation identifiers must be canonical UUIDs")
        for key in ("grant_version", "repository_id", "installation_id", "reservation_expires_at"):
            value = event_detail.get(key)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError("Reservation numeric metadata must be positive integers")
        if "submission_intent_id" in event_detail:
            try:
                intent_id = uuid.UUID(event_detail["submission_intent_id"])
            except (TypeError, ValueError, AttributeError):
                raise ValueError("Submission intent ID must be a canonical UUID") from None
            if str(intent_id) != event_detail["submission_intent_id"]:
                raise ValueError("Submission intent ID must be a canonical UUID")
            expires = event_detail.get("submission_intent_expires_at")
            if isinstance(expires, bool) or not isinstance(expires, int) or expires < 1:
                raise ValueError("Submission intent expiry must be a positive integer")
        try:
            encoded = json.dumps(event_detail, sort_keys=True, separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError):
            raise ValueError("Reservation event detail must be JSON serializable") from None
        if len(encoded) > 4096:
            raise ValueError("Reservation event detail exceeds the allowed size")
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state FROM jobs WHERE id=? AND owner_kind='tenant' AND tenant_id=?",
                (job_id, owner.tenant_id),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise JobNotFound(job_id)
            if row["state"] == "authorization_pending":
                pending_event = db.execute(
                    "SELECT detail FROM job_events WHERE job_id=? AND event='authorization_pending' ORDER BY id LIMIT 1",
                    (job_id,),
                ).fetchone()
                if pending_event is None:
                    db.execute("ROLLBACK")
                    raise JobConflict("Authorization-pending provenance is unavailable")
                try:
                    pending_detail = json.loads(pending_event["detail"])
                except (TypeError, ValueError):
                    db.execute("ROLLBACK")
                    raise JobConflict("Authorization-pending provenance is invalid") from None
                if not isinstance(pending_detail, dict):
                    db.execute("ROLLBACK")
                    raise JobConflict("Authorization-pending provenance is invalid")
                pending_intent = pending_detail.get("submission_intent_id")
                if pending_intent is not None and pending_intent != event_detail["submission_intent_id"]:
                    db.execute("ROLLBACK")
                    raise JobConflict("Reservation does not match the job submission intent")
                existing = db.execute(
                    "SELECT detail FROM job_events WHERE job_id=? AND event='authorization_reservation'",
                    (job_id,),
                ).fetchall()
                for item in existing:
                    try:
                        recorded = json.loads(item["detail"])
                    except (TypeError, ValueError):
                        db.execute("ROLLBACK")
                        raise JobConflict("Recorded reservation provenance is invalid") from None
                    if not isinstance(recorded, dict):
                        db.execute("ROLLBACK")
                        raise JobConflict("Recorded reservation provenance is invalid")
                    if recorded.get("submission_intent_id") != event_detail["submission_intent_id"]:
                        db.execute("ROLLBACK")
                        raise JobConflict("Job is already bound to a different submission intent")
                    if recorded.get("reservation_id") == event_detail["reservation_id"]:
                        if recorded != event_detail:
                            db.execute("ROLLBACK")
                            raise JobConflict("Reservation ID was replayed with different provenance")
                        db.execute("COMMIT")
                        return self.get_for_owner(job_id, owner)
                self._event(db, job_id, "authorization_reservation", event_detail)
            elif row["state"] not in {
                "queued", "running", "cancel_requested", "retry_wait", "unknown",
                "succeeded", "failed", "cancelled",
            }:
                db.execute("ROLLBACK")
                raise JobConflict("Job is not in a recognized authorization state")
            db.execute("COMMIT")
        return self.get_for_owner(job_id, owner)

    def expire_authorization_pending(self, job_id, owner, *, intent_id, expired_at):
        """Terminalize only an inert pending job after the canonical intent tombstone exists."""
        self._require_owner_scope(owner)
        if owner.owner_kind != "tenant":
            raise ValueError("Only tenant submissions can expire authorization-pending jobs")
        if not isinstance(intent_id, str) or not intent_id:
            raise ValueError("A durable submission intent ID is required")
        if isinstance(expired_at, bool) or not isinstance(expired_at, int) or expired_at < 0:
            raise ValueError("expired_at must be a non-negative integer")
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                """SELECT state FROM jobs
                   WHERE id=? AND owner_kind='tenant' AND tenant_id=? AND principal_id=?""",
                (job_id, owner.tenant_id, owner.principal_id),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise JobNotFound(job_id)
            if row["state"] == "authorization_pending":
                pending_event = db.execute(
                    """SELECT detail FROM job_events
                       WHERE job_id=? AND event='authorization_pending'
                       ORDER BY id LIMIT 1""",
                    (job_id,),
                ).fetchone()
                try:
                    pending_detail = json.loads(pending_event["detail"]) if pending_event else None
                except (TypeError, ValueError):
                    pending_detail = None
                if (
                    not isinstance(pending_detail, dict)
                    or pending_detail.get("submission_intent_id") != intent_id
                ):
                    db.execute("ROLLBACK")
                    raise JobConflict(
                        "Authorization-pending job does not match the expired submission intent"
                    )
                db.execute(
                    """UPDATE jobs SET state='cancelled',updated_at=?
                       WHERE id=? AND owner_kind='tenant' AND tenant_id=?
                         AND principal_id=? AND state='authorization_pending'""",
                    (utcnow().isoformat(), job_id, owner.tenant_id, owner.principal_id),
                )
                self._event(
                    db, job_id, "authorization_expired",
                    {"intent_id": intent_id, "expired_at": expired_at},
                )
            elif row["state"] not in {
                "queued", "running", "cancel_requested", "retry_wait", "unknown",
                "succeeded", "failed", "cancelled",
            }:
                db.execute("ROLLBACK")
                raise JobConflict("Job is not in a recognized authorization state")
            db.execute("COMMIT")
        return self.get_for_owner(job_id, owner)

    def reconcile_authorization_pending(self, grant_store, *, now: int, limit: int = 50):
        """Reconcile a bounded batch after the canonical grant-store fence is durable."""
        if isinstance(now, bool) or not isinstance(now, int) or now < 0:
            raise ValueError("now must be a non-negative integer")
        intents = grant_store.reconcile_pending_submission_intents(now=now, limit=limit)
        reconciled = []
        for intent in intents:
            with self.db() as db:
                job = db.execute(
                    "SELECT state,owner_kind,tenant_id,principal_id FROM jobs WHERE id=?",
                    (intent["job_id"],),
                ).fetchone()
            if job is None:
                if intent["state"] == "accepted":
                    # An accepted canonical intent without its JobStore row is
                    # a recovery incident, not a successful reconciliation.
                    # Keep the intent unmarked so an operator can restore the
                    # correct JobStore backup and retry without losing work.
                    raise JobConflict(
                        "accepted submission intent has no matching JobStore row"
                    )
                grant_store.mark_submission_intent_reconciled(
                    intent_id=intent["intent_id"], now=now
                )
                reconciled.append({**intent, "job_state": "missing"})
                continue
            if (
                job["owner_kind"] != "tenant"
                or str(job["tenant_id"]) != intent["tenant_id"]
                or not job["principal_id"]
            ):
                raise JobConflict("Submission intent does not match the stored tenant job owner")
            owner = JobOwner.tenant(str(job["tenant_id"]), str(job["principal_id"]))
            if intent["state"] == "accepted":
                if job["state"] == "authorization_pending":
                    events = self.events_for_owner(intent["job_id"], owner)
                    accepted = next(
                        (
                            event["detail"] for event in events
                            if event["event"] in {"authorization_pending", "authorization_reservation"}
                            and isinstance(event.get("detail"), dict)
                            and event["detail"].get("reservation_id") == intent["reservation_id"]
                            and event["detail"].get("submission_intent_id") == intent["intent_id"]
                        ),
                        None,
                    )
                    if accepted is None:
                        raise JobConflict("Accepted reservation provenance is missing from the pending job")
                    job = self.activate_authorized_for_owner(
                        intent["job_id"], owner, event_detail=accepted
                    )
                    job_state = job["state"]
                else:
                    job_state = str(job["state"])
            elif intent["state"] == "expired":
                job = self.expire_authorization_pending(
                    intent["job_id"], owner,
                    intent_id=intent["intent_id"], expired_at=now,
                )
                job_state = job["state"]
            else:
                raise JobConflict("Unknown submission intent recovery state")
            grant_store.mark_submission_intent_reconciled(
                intent_id=intent["intent_id"], now=now
            )
            reconciled.append({**intent, "job_state": job_state})
        return reconciled

    def activate_authorized_for_owner(self, job_id, owner, *, event_detail=None):
        """Make a tenant job runnable only after its repository reservation commits.

        A replay may have already activated the same idempotent job. In that
        case activation is a no-op; a failed sibling reservation must never
        cancel or downgrade work accepted by another request.
        """
        self._require_owner_scope(owner)
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state FROM jobs WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                (job_id, owner.owner_kind, owner.tenant_id),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise JobNotFound(job_id)
            if row["state"] == "authorization_pending":
                if event_detail is not None:
                    if not isinstance(event_detail, dict) or len(event_detail) > 16:
                        db.execute("ROLLBACK")
                        raise ValueError("Accepted job event detail must be a bounded object")
                    try:
                        encoded_detail = json.dumps(
                            event_detail, sort_keys=True, separators=(",", ":")
                        ).encode("utf-8")
                    except (TypeError, ValueError):
                        db.execute("ROLLBACK")
                        raise ValueError("Accepted job event detail must be JSON serializable") from None
                    if len(encoded_detail) > 4096:
                        db.execute("ROLLBACK")
                        raise ValueError("Accepted job event detail exceeds the allowed size")
                    accepted_detail = dict(event_detail)
                else:
                    # Legacy callers can omit the override; route integrations
                    # must pass the actor/grant context of the reservation that
                    # actually committed acceptance, not the original creator.
                    pending_event = db.execute(
                        "SELECT detail FROM job_events "
                        "WHERE job_id=? AND event='authorization_pending' ORDER BY id LIMIT 1",
                        (job_id,),
                    ).fetchone()
                    if pending_event is None:
                        db.execute("ROLLBACK")
                        raise JobConflict("authorization-pending job provenance is unavailable")
                    try:
                        accepted_detail = json.loads(pending_event["detail"])
                    except (TypeError, ValueError):
                        db.execute("ROLLBACK")
                        raise JobConflict("authorization-pending job provenance is invalid") from None
                    if not isinstance(accepted_detail, dict):
                        db.execute("ROLLBACK")
                        raise JobConflict("authorization-pending job provenance is invalid")
                db.execute(
                    "UPDATE jobs SET state='queued',updated_at=? WHERE id=? AND owner_kind=? AND tenant_id IS ? AND state='authorization_pending'",
                    (utcnow().isoformat(), job_id, owner.owner_kind, owner.tenant_id),
                )
                # Carry the verified submission actor/grant context forward
                # so the authorization-accepted event remains attributable.
                self._event(db, job_id, "authorization_accepted", accepted_detail)
            elif row["state"] not in {
                "queued", "running", "cancel_requested", "retry_wait", "unknown",
                "succeeded", "failed", "cancelled",
            }:
                db.execute("ROLLBACK")
                raise JobConflict("Job is not in a recognized authorization state")
            db.execute("COMMIT")
        return self.get_for_owner(job_id, owner)

    def cancel_for_owner(self, job_id, owner):
        self._require_owner_scope(owner)
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state FROM jobs WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                (job_id, owner.owner_kind, owner.tenant_id),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise JobNotFound(job_id)
            if row["state"] in ("queued", "authorization_pending", "retry_wait"):
                db.execute(
                    "UPDATE jobs SET state='cancelled',retry_after=NULL,updated_at=? "
                    "WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                    (utcnow().isoformat(), job_id, owner.owner_kind, owner.tenant_id),
                )
                self._event(db, job_id, "cancelled")
            elif row["state"] == "running":
                timestamp = utcnow().isoformat()
                db.execute(
                    "UPDATE jobs SET state='cancel_requested',cancel_at=?,updated_at=? "
                    "WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                    (timestamp, timestamp, job_id, owner.owner_kind, owner.tenant_id),
                )
                self._event(db, job_id, "cancel_requested")
            db.execute("COMMIT")
        return self.get_for_owner(job_id, owner)

    def retry_for_owner(self, job_id, actor, owner):
        """Explicitly requeue a failed job only while its attempt budget remains."""
        self._require_owner_scope(owner)
        if (not isinstance(actor, str) or not actor or len(actor) > 200
                or any(ord(char) < 32 for char in actor)):
            raise ValueError("Invalid retry actor")
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state,attempt_count,max_attempts FROM jobs "
                "WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                (job_id, owner.owner_kind, owner.tenant_id),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise JobNotFound(job_id)
            if row["state"] != "failed":
                db.execute("ROLLBACK")
                raise JobConflict("Only FAILED jobs can be explicitly retried")
            if row["attempt_count"] >= row["max_attempts"]:
                db.execute("ROLLBACK")
                raise JobConflict("Job exhausted its maximum attempt count")
            db.execute(
                "UPDATE jobs SET state='queued',retry_after=NULL,error_code=NULL,updated_at=? "
                "WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                (utcnow().isoformat(), job_id, owner.owner_kind, owner.tenant_id),
            )
            self._event(db, job_id, "owner_retried_failed", {"actor": actor})
            db.execute("COMMIT")
        return self.get_for_owner(job_id, owner)

    def resume_unknown_for_owner(self, job_id, actor, owner):
        self._require_owner_scope(owner)
        if (not isinstance(actor, str) or not actor or len(actor) > 200
                or any(ord(char) < 32 for char in actor)):
            raise ValueError("Invalid resume actor")
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state,attempt_count,max_attempts FROM jobs "
                "WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                (job_id, owner.owner_kind, owner.tenant_id),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise JobNotFound(job_id)
            if row["state"] != "unknown":
                db.execute("ROLLBACK")
                raise JobConflict("Only UNKNOWN jobs can be explicitly resumed")
            if row["attempt_count"] >= row["max_attempts"]:
                db.execute("ROLLBACK")
                raise JobConflict("Job exhausted its maximum attempt count")
            db.execute(
                "UPDATE jobs SET state='queued',retry_after=NULL,error_code=NULL,updated_at=? "
                "WHERE id=? AND owner_kind=? AND tenant_id IS ?",
                (utcnow().isoformat(), job_id, owner.owner_kind, owner.tenant_id),
            )
            self._event(db, job_id, "owner_resumed_unknown", {"actor": actor})
            db.execute("COMMIT")
        return self.get_for_owner(job_id, owner)

    @staticmethod
    def _retry_delay_seconds(job_id, attempt_count):
        base = min(300, 5 * (2 ** max(0, attempt_count - 1)))
        jitter_byte = hashlib.sha256(f"{job_id}:{attempt_count}".encode("utf-8")).digest()[0]
        return min(300, base + (jitter_byte / 255.0) * 2.0)

    @staticmethod
    def _validate_lease_generation(lease_generation):
        if (isinstance(lease_generation, bool) or not isinstance(lease_generation, int)
                or lease_generation < 1):
            raise ValueError("Lease generation must be a positive integer")

    @contextmanager
    def lease_guard(self, job_id, worker, lease_generation):
        """Hold the JobStore write lock while a lease-bound side effect commits."""
        self._validate_lease_generation(lease_generation)
        current = utcnow().isoformat()
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise JobNotFound(job_id)
            if row["owner_kind"] != "platform":
                db.execute("ROLLBACK")
                raise JobConflict("Tenant-owned jobs require an explicit tenant Runner execution grant")
            if (row["state"] not in ("running", "cancel_requested")
                    or row["worker"] != worker
                    or row["lease_generation"] != lease_generation
                    or not row["lease_until"] or row["lease_until"] <= current):
                db.execute("ROLLBACK")
                raise JobConflict("Worker does not own the current fenced Job lease")
            try:
                yield self._decode(row)
            except Exception:
                db.execute("ROLLBACK")
                raise
            else:
                db.execute("COMMIT")

    def recover_expired_leases(self):
        """Recover only from a declared safe checkpoint; otherwise preserve UNKNOWN."""
        if not self.ownership_ready:
            return []
        current_dt = utcnow()
        current = current_dt.isoformat()
        recovered = []
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                "SELECT id,state,worker,attempt_count,max_attempts,checkpoint_json,checkpoint_seq,checkpoint_sha256 "
                "FROM jobs WHERE owner_kind IN ('tenant','platform') "
                "AND state IN ('running','cancel_requested') "
                "AND lease_until IS NOT NULL AND lease_until<=? ORDER BY lease_until,id",
                (current,),
            ).fetchall()
            for row in rows:
                retry_after = None
                if row["state"] == "cancel_requested":
                    state, event, error_code = "cancelled", "cancelled_after_lease_expiry", None
                elif row["attempt_count"] >= row["max_attempts"]:
                    state, event, error_code = "failed", "lease_expired_failed", "LEASE_EXPIRED"
                else:
                    checkpoint, _ = self._decode_checkpoint(
                        row["checkpoint_json"], row["checkpoint_sha256"]
                    )
                    replay_data = checkpoint.get("data") if isinstance(checkpoint, dict) else None
                    replayable = (
                        checkpoint
                        and checkpoint.get("safe_to_resume") is True
                        and checkpoint.get("step") == "ready-to-finish"
                        and isinstance(replay_data, dict)
                        and replay_data.get("outcome") in ("succeeded", "failed", "cancelled")
                        and isinstance(replay_data.get("result"), dict)
                    )
                    if replayable:
                        state, event, error_code = "retry_wait", "lease_expired_retry_wait", None
                        retry_after = (
                            current_dt + timedelta(
                                seconds=self._retry_delay_seconds(row["id"], row["attempt_count"])
                            )
                        ).isoformat()
                    else:
                        state, event, error_code = "unknown", "lease_expired_unknown", "OUTCOME_UNKNOWN"
                db.execute(
                    "UPDATE jobs SET state=?,last_worker=worker,worker=NULL,lease_until=NULL,"
                    "retry_after=?,updated_at=?,error_code=? WHERE id=?",
                    (state, retry_after, current, error_code, row["id"]),
                )
                self._event(db, row["id"], event, {
                    "worker": row["worker"],
                    "attempt_count": row["attempt_count"],
                    "max_attempts": row["max_attempts"],
                    "checkpoint_seq": row["checkpoint_seq"],
                    "retry_after": retry_after,
                })
                recovered.append({"id": row["id"], "state": state, "retry_after": retry_after})
            db.execute("COMMIT")
        return recovered

    def claim(self, worker, lease_seconds=30, allowed_targets=None):
        if not self.ownership_ready:
            return None
        if not isinstance(worker, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}", worker):
            raise ValueError("Invalid worker")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or not 5 <= lease_seconds <= 300:
            raise ValueError("Invalid lease")
        if allowed_targets is not None:
            supported = {"test", "build", "package", "build_android", "build_web",
                         "build_windows", "build_linux", "build_macos", "build_ios",
                         "build_static_web", "build_vite", "build_next", "build_angular", "test_static_web",
                         "terminal_script"}
            if (not isinstance(allowed_targets, (list, tuple, set, frozenset))
                    or any(not isinstance(item, str) or item not in supported for item in allowed_targets)):
                raise ValueError("Invalid allowed target list")
            allowed_targets = sorted(set(allowed_targets))
            if not allowed_targets:
                return None
        current = utcnow()
        expiry = (current + timedelta(seconds=lease_seconds)).isoformat()
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if allowed_targets is None:
                row = db.execute(
                    "SELECT * FROM jobs WHERE owner_kind='platform' "
                    "AND state IN ('queued','retry_wait') "
                    "AND (retry_after IS NULL OR retry_after<=?) ORDER BY created_at,id LIMIT 1",
                    (current.isoformat(),),
                ).fetchone()
            else:
                placeholders = ",".join("?" for _ in allowed_targets)
                row = db.execute(
                    f"SELECT * FROM jobs WHERE owner_kind='platform' "
                    f"AND state IN ('queued','retry_wait') AND target IN ({placeholders}) "
                    "AND (retry_after IS NULL OR retry_after<=?) ORDER BY created_at,id LIMIT 1",
                    (*allowed_targets, current.isoformat()),
                ).fetchone()
            if row is None:
                db.execute("COMMIT")
                return None
            changed = db.execute(
                "UPDATE jobs SET state='running',worker=?,lease_until=?,lease_generation=lease_generation+1,updated_at=?,attempt_count=attempt_count+1,"
                "retry_after=NULL WHERE id=? AND state IN ('queued','retry_wait')",
                (worker, expiry, current.isoformat(), row["id"]),
            ).rowcount
            if changed != 1:
                db.execute("ROLLBACK")
                return None
            self._event(db, row["id"], "running", {
                "worker": worker,
                "attempt_count": row["attempt_count"] + 1,
                "max_attempts": row["max_attempts"],
                "lease_generation": row["lease_generation"] + 1,
            })
            db.execute("COMMIT")
        return self.get(row["id"])

    def checkpoint(self, job_id, worker, lease_generation, sequence, checkpoint):
        self._validate_lease_generation(lease_generation)
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            raise ValueError("Checkpoint sequence must be a positive integer")
        if not isinstance(checkpoint, dict) or set(checkpoint) != {"version", "step", "safe_to_resume", "data"}:
            raise ValueError("Checkpoint must contain version, step, safe_to_resume, and data only")
        if checkpoint.get("version") != 1 or isinstance(checkpoint.get("version"), bool):
            raise ValueError("Unsupported checkpoint version")
        step = checkpoint.get("step")
        if not isinstance(step, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", step):
            raise ValueError("Invalid checkpoint step")
        if not isinstance(checkpoint.get("safe_to_resume"), bool) or not isinstance(checkpoint.get("data"), dict):
            raise ValueError("Invalid checkpoint safety flag or data")
        def reject_sensitive_keys(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if not isinstance(key, str) or re.search(
                        r"(?:secret|password|token|credential|authorization|private.?key)", key, re.I
                    ):
                        raise ValueError("Checkpoint contains a prohibited sensitive field")
                    reject_sensitive_keys(child)
            elif isinstance(value, list):
                for child in value:
                    reject_sensitive_keys(child)
        reject_sensitive_keys(checkpoint)
        encoded = json.dumps(checkpoint, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if len(encoded.encode("utf-8")) > 32768:
            raise ValueError("Checkpoint exceeds the 32 KiB limit")
        digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        current = utcnow().isoformat()
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT owner_kind,state,worker,lease_until,lease_generation,checkpoint_seq,checkpoint_sha256 FROM jobs WHERE id=?",
                (job_id,),
            ).fetchone()
            if row is None:
                raise JobNotFound(job_id)
            if row["owner_kind"] != "platform":
                raise JobConflict("Tenant-owned jobs require an explicit tenant Runner execution grant")
            if (row["state"] not in ("running", "cancel_requested") or row["worker"] != worker
                    or row["lease_generation"] != lease_generation
                    or not row["lease_until"] or row["lease_until"] <= current):
                raise JobConflict("Worker does not own an active job lease")
            if row["state"] == "cancel_requested" and checkpoint["safe_to_resume"]:
                raise JobConflict("A cancellation-requested job cannot be checkpointed as resumable")
            current_seq = row["checkpoint_seq"]
            if sequence == current_seq and row["checkpoint_sha256"] == digest:
                db.execute("COMMIT")
                return self.get(job_id)
            if sequence != current_seq + 1:
                raise JobConflict("Checkpoint sequence must advance by exactly one")
            db.execute(
                "UPDATE jobs SET checkpoint_json=?,checkpoint_seq=?,checkpoint_sha256=?,updated_at=? WHERE id=? AND lease_generation=?",
                (encoded, sequence, digest, current, job_id, lease_generation),
            )
            self._event(db, job_id, "checkpoint_saved", {
                "sequence": sequence, "sha256": digest,
                "step": step, "safe_to_resume": checkpoint["safe_to_resume"],
            })
            db.execute("COMMIT")
        return self.get(job_id)

    def resume_unknown(self, job_id, actor):
        if (not isinstance(actor, str) or not actor or len(actor) > 200
                or any(ord(char) < 32 for char in actor)):
            raise ValueError("Invalid resume actor")
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state,attempt_count,max_attempts FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise JobNotFound(job_id)
            if row["state"] != "unknown":
                raise JobConflict("Only UNKNOWN jobs can be explicitly resumed")
            if row["attempt_count"] >= row["max_attempts"]:
                raise JobConflict("Job exhausted its maximum attempt count")
            db.execute(
                "UPDATE jobs SET state='queued',retry_after=NULL,error_code=NULL,updated_at=? WHERE id=?",
                (utcnow().isoformat(), job_id),
            )
            self._event(db, job_id, "owner_resumed_unknown", {
                "actor": actor, "attempt_count": row["attempt_count"],
                "checkpoint_seq": db.execute(
                    "SELECT checkpoint_seq FROM jobs WHERE id=?", (job_id,)
                ).fetchone()["checkpoint_seq"],
            })
            db.execute("COMMIT")
        return self.get(job_id)

    def heartbeat(self, job_id, worker, lease_generation, lease_seconds=30):
        self._validate_lease_generation(lease_generation)
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or not 5 <= lease_seconds <= 300:
            raise ValueError("Invalid lease")
        current = utcnow()
        expiry = (current + timedelta(seconds=lease_seconds)).isoformat()
        with self.lock, self.db() as db:
            changed = db.execute(
                "UPDATE jobs SET lease_until=?,updated_at=? WHERE id=? AND owner_kind='platform' AND state IN ('running','cancel_requested') AND worker=? AND lease_generation=? AND lease_until>?",
                (expiry, current.isoformat(), job_id, worker, lease_generation, current.isoformat()),
            ).rowcount
            if not changed:
                raise JobConflict("Worker does not own active job lease")
        return self.get(job_id)

    def cancel(self, job_id):
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise JobNotFound(job_id)
            if row["state"] in ("queued", "retry_wait"):
                db.execute(
                    "UPDATE jobs SET state='cancelled',retry_after=NULL,updated_at=? WHERE id=?",
                    (utcnow().isoformat(), job_id),
                )
                self._event(db, job_id, "cancelled")
            elif row["state"] == "running":
                timestamp = utcnow().isoformat()
                db.execute("UPDATE jobs SET state='cancel_requested',cancel_at=?,updated_at=? WHERE id=?", (timestamp, timestamp, job_id))
                self._event(db, job_id, "cancel_requested")
            db.execute("COMMIT")
        return self.get(job_id)

    def finish(self, job_id, worker, lease_generation, outcome, result=None, error_code=None):
        self._validate_lease_generation(lease_generation)
        if outcome not in ("succeeded", "failed", "cancelled"):
            raise ValueError("Invalid terminal outcome")
        if result is not None and not isinstance(result, dict):
            raise ValueError("result must be an object")
        if error_code is not None and (not isinstance(error_code, str) or not re.fullmatch(r"[A-Z0-9_]{1,64}", error_code)):
            raise ValueError("Invalid error code")
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise JobNotFound(job_id)
            if row["owner_kind"] != "platform":
                raise JobConflict("Tenant-owned jobs require an explicit tenant Runner execution grant")
            if (row["state"] not in ("running", "cancel_requested") or row["worker"] != worker
                    or row["lease_generation"] != lease_generation
                    or not row["lease_until"] or row["lease_until"] <= utcnow().isoformat()):
                raise JobConflict("Worker does not own an active job lease")
            if row["state"] == "cancel_requested" and outcome == "succeeded":
                raise JobConflict("Cancellation must be acknowledged")
            db.execute(
                "UPDATE jobs SET state=?,updated_at=?,worker=NULL,last_worker=?,lease_until=NULL,result=?,error_code=? WHERE id=? AND lease_generation=?",
                (outcome, utcnow().isoformat(), worker,
                 json.dumps(result) if result is not None else None, error_code, job_id, lease_generation),
            )
            self._event(db, job_id, outcome, {"error_code": error_code} if error_code else {})
            db.execute("COMMIT")
        return self.get(job_id)

    def append_log(self, job_id, worker, lease_generation, message, stream="stdout"):
        self._validate_lease_generation(lease_generation)
        if stream not in ("stdout", "stderr", "system"):
            raise ValueError("Invalid stream")
        if not isinstance(message, str) or not message or len(message.encode("utf-8")) > 8192:
            raise ValueError("Log message must be 1..8192 bytes")
        with self.lock, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT owner_kind,state,worker,lease_until,lease_generation FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise JobNotFound(job_id)
            if row["owner_kind"] != "platform":
                db.execute("ROLLBACK")
                raise JobConflict("Tenant-owned jobs require an explicit tenant Runner execution grant")
            if (row["state"] not in ("running", "cancel_requested") or row["worker"] != worker
                    or row["lease_generation"] != lease_generation
                    or not row["lease_until"] or row["lease_until"] <= utcnow().isoformat()):
                db.execute("ROLLBACK")
                raise JobConflict("Worker does not own the current fenced Job lease")
            db.execute("INSERT INTO job_logs(job_id,stream,message,created_at) VALUES(?,?,?,?)",
                       (job_id, stream, message, utcnow().isoformat()))
            db.execute("COMMIT")

    def events(self, job_id):
        with self.lock, self.db() as db:
            if not db.execute("SELECT 1 FROM jobs WHERE id=?", (job_id,)).fetchone():
                raise JobNotFound(job_id)
            return [{"id": r["id"], "event": r["event"], "detail": json.loads(r["detail"]),
                     "created_at": r["created_at"]}
                    for r in db.execute("SELECT * FROM job_events WHERE job_id=? ORDER BY id", (job_id,))]

    def logs(self, job_id, after_id=0, limit=500):
        if isinstance(after_id, bool) or not isinstance(after_id, int) or after_id < 0:
            raise ValueError("Invalid after_id")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("Invalid limit")
        with self.lock, self.db() as db:
            if not db.execute("SELECT 1 FROM jobs WHERE id=?", (job_id,)).fetchone():
                raise JobNotFound(job_id)
            return [dict(row) for row in db.execute(
                "SELECT * FROM job_logs WHERE job_id=? AND id>? ORDER BY id LIMIT ?",
                (job_id, after_id, limit),
            )]
