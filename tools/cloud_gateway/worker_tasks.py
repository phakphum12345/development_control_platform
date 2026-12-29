"""Durable, fenced dry-run tasks sharing the existing Gateway JobStore database.

This module persists planning state only. It never executes repository code or
creates branches, commits, pull requests, Runner jobs, or merge actions.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from .job_control import JobConflict, JobNotFound


class WorkerTaskPolicyError(ValueError):
    """Raised when an automation task violates its fail-closed policy."""


class WorkerTaskIntegrityError(RuntimeError):
    """Raised when the durable task audit hash chain fails verification."""


def _now():
    return datetime.now(timezone.utc)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def make_idempotency_key(*, repository: str, issue: int, revision: str,
                         source_sha: str, policy_version: str) -> str:
    if not isinstance(repository, str) or not re.fullmatch(
        r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", repository
    ):
        raise WorkerTaskPolicyError("invalid repository")
    if isinstance(issue, bool) or not isinstance(issue, int) or issue < 1:
        raise WorkerTaskPolicyError("invalid Issue number")
    if not isinstance(revision, str) or not revision or len(revision) > 200:
        raise WorkerTaskPolicyError("invalid task revision")
    if not isinstance(source_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise WorkerTaskPolicyError("invalid source SHA")
    if not isinstance(policy_version, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", policy_version):
        raise WorkerTaskPolicyError("invalid policy version")
    material = {
        "repository": repository.lower(), "issue": issue, "revision": revision,
        "source_sha": source_sha, "policy_version": policy_version,
    }
    return hashlib.sha256(_canonical(material).encode("utf-8")).hexdigest()


class WorkerTaskStore:
    """A durable planning-task table in the existing JobStore SQLite database."""

    def __init__(self, job_store):
        if not all(hasattr(job_store, name) for name in ("path", "lock", "db")):
            raise TypeError("an existing Gateway JobStore instance is required")
        self.job_store = job_store
        with self.job_store.lock, self.job_store.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS automation_tasks (
                    task_id TEXT PRIMARY KEY,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    fingerprint TEXT NOT NULL,
                    repository TEXT NOT NULL,
                    issue_number INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    issue_url TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    source_sha TEXT NOT NULL,
                    policy_version TEXT NOT NULL,
                    dependencies_json TEXT NOT NULL,
                    state TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    worker TEXT,
                    lease_until TEXT,
                    lease_generation INTEGER NOT NULL DEFAULT 0,
                    checkpoint_json TEXT,
                    checkpoint_seq INTEGER NOT NULL DEFAULT 0,
                    checkpoint_sha256 TEXT,
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL DEFAULT 3,
                    retry_after TEXT,
                    cancel_requested_at TEXT,
                    last_error_code TEXT,
                    dead_lettered_at TEXT,
                    origin_delivery_id TEXT,
                    origin_actor_id INTEGER,
                    origin_actor_login TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS automation_tasks_queue_idx
                    ON automation_tasks(state, lease_until, created_at);
                CREATE TABLE IF NOT EXISTS automation_task_events (
                    id INTEGER PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    event TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS automation_task_audit (
                    id INTEGER PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    event TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    origin_delivery_id TEXT,
                    origin_actor_id INTEGER,
                    origin_actor_login TEXT,
                    policy_version TEXT NOT NULL,
                    source_sha TEXT NOT NULL,
                    lease_generation INTEGER NOT NULL,
                    prev_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS automation_task_audit_meta (
                    singleton_id INTEGER PRIMARY KEY CHECK(singleton_id=1),
                    initialized_at TEXT NOT NULL,
                    head_id INTEGER NOT NULL DEFAULT 0,
                    head_hash TEXT NOT NULL DEFAULT '0000000000000000000000000000000000000000000000000000000000000000'
                );
            """)
            audit_meta_columns = {
                row["name"] for row in db.execute("PRAGMA table_info(automation_task_audit_meta)")
            }
            audit_head_migrated = False
            if "head_id" not in audit_meta_columns:
                db.execute(
                    "ALTER TABLE automation_task_audit_meta "
                    "ADD COLUMN head_id INTEGER NOT NULL DEFAULT 0"
                )
                audit_head_migrated = True
            if "head_hash" not in audit_meta_columns:
                db.execute(
                    "ALTER TABLE automation_task_audit_meta "
                    "ADD COLUMN head_hash TEXT NOT NULL DEFAULT '0000000000000000000000000000000000000000000000000000000000000000'"
                )
                audit_head_migrated = True

            columns = {row["name"] for row in db.execute("PRAGMA table_info(automation_tasks)")}
            migrations = {
                "checkpoint_seq": "INTEGER NOT NULL DEFAULT 0",
                "attempt_count": "INTEGER NOT NULL DEFAULT 0",
                "max_attempts": "INTEGER NOT NULL DEFAULT 3",
                "retry_after": "TEXT",
                "cancel_requested_at": "TEXT",
                "last_error_code": "TEXT",
                "dead_lettered_at": "TEXT",
                "origin_delivery_id": "TEXT",
                "origin_actor_id": "INTEGER",
                "origin_actor_login": "TEXT",
            }
            for name, definition in migrations.items():
                if name not in columns:
                    db.execute(f"ALTER TABLE automation_tasks ADD COLUMN {name} {definition}")
            db.execute(
                "CREATE INDEX IF NOT EXISTS automation_tasks_retry_idx "
                "ON automation_tasks(state,retry_after,created_at)"
            )
            db.execute("BEGIN IMMEDIATE")
            try:
                audit_count = db.execute(
                    "SELECT COUNT(*) FROM automation_task_audit"
                ).fetchone()[0]
                marker = db.execute(
                    "SELECT initialized_at FROM automation_task_audit_meta WHERE singleton_id=1"
                ).fetchone()
                if marker is None:
                    # One-time migration of legacy events into the first hash
                    # chain. The marker prevents a later empty/deleted chain
                    # from being silently reconstructed on every restart.
                    if audit_count == 0:
                        legacy_events = db.execute(
                            "SELECT * FROM automation_task_events ORDER BY id"
                        ).fetchall()
                        for legacy in legacy_events:
                            detail = json.loads(legacy["detail"])
                            generation = detail.get("lease_generation", 0) if isinstance(detail, dict) else 0
                            if isinstance(generation, bool) or not isinstance(generation, int) or generation < 0:
                                generation = 0
                            WorkerTaskStore._append_audit(
                                db, legacy["task_id"], legacy["event"], legacy["detail"],
                                legacy["created_at"], lease_generation=generation,
                            )
                    db.execute(
                        "INSERT INTO automation_task_audit_meta(singleton_id,initialized_at) VALUES(1,?)",
                        (_now().isoformat(),),
                    )
                    audit_head_migrated = True
                elif audit_count == 0:
                    task_count = db.execute(
                        "SELECT COUNT(*) FROM automation_tasks"
                    ).fetchone()[0]
                    legacy_count = db.execute(
                        "SELECT COUNT(*) FROM automation_task_events"
                    ).fetchone()[0]
                    if task_count or legacy_count:
                        raise WorkerTaskIntegrityError(
                            "worker task audit chain is missing after initialization"
                        )
                if audit_head_migrated:
                    # Bootstrap a separate persisted head once for stores
                    # predating this anchor. This detects future suffix deletion.
                    last = db.execute(
                        "SELECT id,event_hash FROM automation_task_audit ORDER BY id DESC LIMIT 1"
                    ).fetchone()
                    head_id = last["id"] if last is not None else 0
                    head_hash = last["event_hash"] if last is not None else "0000000000000000000000000000000000000000000000000000000000000000"
                    db.execute(
                        "UPDATE automation_task_audit_meta SET head_id=?,head_hash=? WHERE singleton_id=1",
                        (head_id, head_hash),
                    )
                WorkerTaskStore._verify_audit_chain(db)
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise

    @staticmethod
    def _decode(row):
        if row is None:
            return None
        item = dict(row)
        item["dependencies"] = json.loads(item.pop("dependencies_json"))
        encoded = item.pop("checkpoint_json")
        digest = item.get("checkpoint_sha256")
        item["checkpoint"] = None
        item["checkpoint_integrity"] = "absent"
        if encoded is not None:
            if (not isinstance(encoded, str) or not isinstance(digest, str)
                    or hashlib.sha256(encoded.encode("utf-8")).hexdigest() != digest):
                item["checkpoint_integrity"] = "invalid"
            else:
                try:
                    item["checkpoint"] = json.loads(encoded)
                    item["checkpoint_integrity"] = "verified"
                except (ValueError, RecursionError):
                    item["checkpoint_integrity"] = "invalid"
        return item

    @staticmethod
    def _verify_audit_chain(db):
        previous = "0" * 64
        rows = db.execute("SELECT * FROM automation_task_audit ORDER BY id").fetchall()
        for row in rows:
            material = {
                "id": row["id"], "task_id": row["task_id"], "event": row["event"],
                "detail": row["detail"], "created_at": row["created_at"],
                "origin_delivery_id": row["origin_delivery_id"],
                "origin_actor_id": row["origin_actor_id"],
                "origin_actor_login": row["origin_actor_login"],
                "policy_version": row["policy_version"], "source_sha": row["source_sha"],
                "lease_generation": row["lease_generation"], "prev_hash": row["prev_hash"],
            }
            expected = hashlib.sha256(_canonical(material).encode("utf-8")).hexdigest()
            if row["prev_hash"] != previous or row["event_hash"] != expected:
                raise WorkerTaskIntegrityError("worker task audit hash chain is invalid")
            previous = row["event_hash"]

        meta = db.execute(
            "SELECT head_id,head_hash FROM automation_task_audit_meta WHERE singleton_id=1"
        ).fetchone()
        if meta is None:
            raise WorkerTaskIntegrityError("worker task audit head metadata is missing")
        last_id = rows[-1]["id"] if rows else 0
        if meta["head_id"] != last_id or meta["head_hash"] != previous:
            raise WorkerTaskIntegrityError("worker task audit chain head does not match persisted anchor")

    @staticmethod
    def _append_audit(db, task_id, event, encoded, created, *, lease_generation=None):
        task = db.execute(
            """SELECT origin_delivery_id,origin_actor_id,origin_actor_login,
                      policy_version,source_sha,lease_generation
               FROM automation_tasks WHERE task_id=?""",
            (task_id,),
        ).fetchone()
        if task is None:
            raise WorkerTaskIntegrityError("task provenance is missing for audit append")
        last = db.execute(
            "SELECT event_hash FROM automation_task_audit ORDER BY id DESC LIMIT 1"
        ).fetchone()
        previous = last["event_hash"] if last else "0" * 64
        audit_id = db.execute("SELECT COALESCE(MAX(id),0)+1 FROM automation_task_audit").fetchone()[0]
        generation = task["lease_generation"] if lease_generation is None else lease_generation
        material = {
            "id": audit_id, "task_id": task_id, "event": event, "detail": encoded,
            "created_at": created, "origin_delivery_id": task["origin_delivery_id"],
            "origin_actor_id": task["origin_actor_id"],
            "origin_actor_login": task["origin_actor_login"],
            "policy_version": task["policy_version"], "source_sha": task["source_sha"],
            "lease_generation": generation, "prev_hash": previous,
        }
        digest = hashlib.sha256(_canonical(material).encode("utf-8")).hexdigest()
        db.execute(
            """INSERT INTO automation_task_audit(
                id,task_id,event,detail,created_at,origin_delivery_id,origin_actor_id,
                origin_actor_login,policy_version,source_sha,lease_generation,prev_hash,event_hash
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (audit_id, task_id, event, encoded, created, task["origin_delivery_id"],
             task["origin_actor_id"], task["origin_actor_login"], task["policy_version"],
             task["source_sha"], generation, previous, digest),
        )
        db.execute(
            "UPDATE automation_task_audit_meta SET head_id=?,head_hash=? WHERE singleton_id=1",
            (audit_id, digest),
        )

    @staticmethod
    def _event(db, task_id, event, detail=None):
        encoded = _canonical(detail or {})
        created = _now().isoformat()
        db.execute(
            "INSERT INTO automation_task_events(task_id,event,detail,created_at) VALUES(?,?,?,?)",
            (task_id, event, encoded, created),
        )
        WorkerTaskStore._verify_audit_chain(db)
        WorkerTaskStore._append_audit(db, task_id, event, encoded, created)

    def enqueue(self, queue: dict[str, Any], *, repository: str,
                source_sha: str, policy_version: str = "dcp-worker-durable-v1",
                provenance: dict[str, Any] | None = None):
        if not isinstance(queue, dict) or queue.get("mode") != "read-only-planning":
            raise WorkerTaskPolicyError("queue is not read-only planning input")
        policy = queue.get("policy")
        if not isinstance(policy, dict) or policy.get("ready_label") != "dcp:automation-ready" or any(
            policy.get(flag) is not False
            for flag in ("mutations_enabled", "code_execution_enabled", "merge_enabled")
        ):
            raise WorkerTaskPolicyError("queue policy is not fully read-only or has an unknown readiness label")
        ready = queue.get("ready_queue")
        summary = queue.get("summary")
        if not isinstance(ready, list) or not isinstance(summary, dict):
            raise WorkerTaskPolicyError("queue ready list or summary is missing")
        if summary.get("ready_candidates") != len(ready):
            raise WorkerTaskPolicyError("queue summary does not match ready_queue")
        if provenance is None:
            provenance_values = {
                "origin_delivery_id": None, "origin_actor_id": None, "origin_actor_login": None,
            }
        else:
            if not isinstance(provenance, dict) or set(provenance) != {"delivery_id", "actor_id", "actor_login"}:
                raise WorkerTaskPolicyError("invalid event provenance")
            delivery_id = provenance.get("delivery_id")
            actor_id = provenance.get("actor_id")
            actor_login = provenance.get("actor_login")
            try:
                if str(uuid.UUID(delivery_id)) != delivery_id:
                    raise ValueError
            except (ValueError, TypeError, AttributeError):
                raise WorkerTaskPolicyError("invalid event delivery provenance") from None
            if isinstance(actor_id, bool) or not isinstance(actor_id, int) or actor_id < 1:
                raise WorkerTaskPolicyError("invalid event actor provenance")
            if (not isinstance(actor_login, str) or not actor_login or len(actor_login) > 100
                    or any(ord(char) < 32 for char in actor_login)):
                raise WorkerTaskPolicyError("invalid event actor login provenance")
            provenance_values = {
                "origin_delivery_id": delivery_id,
                "origin_actor_id": actor_id,
                "origin_actor_login": actor_login,
            }

        prepared = []
        seen = set()
        for item in ready:
            if not isinstance(item, dict):
                raise WorkerTaskPolicyError("malformed queue item")
            issue = item.get("number")
            if isinstance(issue, bool) or not isinstance(issue, int) or issue < 1:
                raise WorkerTaskPolicyError("invalid Issue number")
            if issue in seen:
                raise WorkerTaskPolicyError(f"duplicate Issue #{issue}")
            seen.add(issue)
            title, url = item.get("title"), item.get("url")
            if not isinstance(title, str) or not title.strip() or len(title) > 500:
                raise WorkerTaskPolicyError(f"Issue #{issue} has invalid title")
            expected_url = f"https://github.com/{repository}/issues/{issue}"
            if not isinstance(url, str) or url != expected_url:
                raise WorkerTaskPolicyError(f"Issue #{issue} URL does not match the configured repository and Issue number")
            labels = item.get("labels")
            if (item.get("status") != "READY" or not isinstance(labels, list)
                    or "dcp:automation-ready" not in labels
                    or item.get("openDependencies") != []
                    or item.get("missingDependencies") != []
                    or item.get("pullRequests") != []):
                raise WorkerTaskPolicyError(f"Issue #{issue} does not meet the explicit automation-ready gate")
            revision = str(item.get("revision") or item.get("updated_at") or "")
            dependencies = item.get("dependencies") or []
            if (not isinstance(dependencies, list)
                    or any(isinstance(x, bool) or not isinstance(x, int) or x < 1 for x in dependencies)):
                raise WorkerTaskPolicyError(f"Issue #{issue} has invalid dependencies")
            idem = make_idempotency_key(
                repository=repository, issue=issue, revision=revision,
                source_sha=source_sha, policy_version=policy_version,
            )
            values = {
                "repository": repository, "issue_number": issue, "title": title,
                "issue_url": url, "revision": revision, "source_sha": source_sha,
                "policy_version": policy_version,
                "dependencies_json": _canonical(sorted(set(dependencies))),
                **provenance_values,
            }
            fingerprint = _canonical({
                key: value for key, value in values.items()
                if key not in {"origin_delivery_id", "origin_actor_id", "origin_actor_login"}
            })
            prepared.append((idem, fingerprint, values))

        created = []
        timestamp = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            for idem, fingerprint, values in prepared:
                old = db.execute(
                    "SELECT * FROM automation_tasks WHERE idempotency_key=?", (idem,)
                ).fetchone()
                if old:
                    if old["fingerprint"] != fingerprint:
                        raise JobConflict("worker task idempotency conflict")
                    if provenance is not None and old["origin_delivery_id"] is None:
                        db.execute(
                            """UPDATE automation_tasks SET origin_delivery_id=?,
                                   origin_actor_id=?,origin_actor_login=?,updated_at=?
                               WHERE task_id=? AND origin_delivery_id IS NULL""",
                            (values["origin_delivery_id"], values["origin_actor_id"],
                             values["origin_actor_login"], timestamp, old["task_id"]),
                        )
                        self._event(db, old["task_id"], "origin_provenance_attached", {
                            "delivery_id": values["origin_delivery_id"],
                            "actor_id": values["origin_actor_id"],
                            "actor_login": values["origin_actor_login"],
                        })
                        old = db.execute(
                            "SELECT * FROM automation_tasks WHERE task_id=?", (old["task_id"],)
                        ).fetchone()
                    created.append(self._decode(old))
                    continue
                task_id = str(uuid.uuid4())
                db.execute(
                    """INSERT INTO automation_tasks(
                        task_id,idempotency_key,fingerprint,repository,issue_number,title,
                        issue_url,revision,source_sha,policy_version,dependencies_json,
                        origin_delivery_id,origin_actor_id,origin_actor_login,
                        state,version,created_at,updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,'ELIGIBLE',1,?,?)""",
                    (task_id, idem, fingerprint, values["repository"], values["issue_number"],
                     values["title"], values["issue_url"], values["revision"],
                     values["source_sha"], values["policy_version"],
                     values["dependencies_json"], values["origin_delivery_id"],
                     values["origin_actor_id"], values["origin_actor_login"], timestamp, timestamp),
                )
                self._event(db, task_id, "eligible", {
                    "issue": values["issue_number"], "source_sha": source_sha,
                    "policy_version": policy_version,
                })
                row = db.execute(
                    "SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)
                ).fetchone()
                created.append(self._decode(row))
            db.execute("COMMIT")
        return created

    @staticmethod
    def _retry_delay_seconds(task_id: str, attempt_count: int) -> float:
        base = min(300, 5 * (2 ** max(0, attempt_count - 1)))
        jitter = hashlib.sha256(f"{task_id}:{attempt_count}".encode("utf-8")).digest()[0] / 255.0
        return min(300, base + jitter * 2.0)

    def recover_expired_leases(self):
        """Recover expired planning leases only from a verified safe checkpoint."""
        now = _now()
        current = now.isoformat()
        recovered = []
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            rows = db.execute(
                """SELECT * FROM automation_tasks
                   WHERE state IN ('CLAIMED','PLANNING','CANCEL_REQUESTED')
                     AND worker IS NOT NULL AND lease_until IS NOT NULL AND lease_until<=?
                   ORDER BY lease_until,task_id""",
                (current,),
            ).fetchall()
            for row in rows:
                if row["state"] == "CANCEL_REQUESTED":
                    state, event, retry_after, dead_at = "CANCELLED", "cancelled_after_lease_expiry", None, None
                elif row["attempt_count"] >= row["max_attempts"]:
                    state, event, retry_after, dead_at = "DEAD_LETTER", "lease_expired_dead_lettered", None, current
                else:
                    task = self._decode(row)
                    checkpoint = task.get("checkpoint")
                    safe = (
                        task.get("checkpoint_integrity") == "verified"
                        and isinstance(checkpoint, dict)
                        and set(checkpoint) == {"version", "step", "safe_to_resume", "data"}
                        and checkpoint.get("version") == 1
                        and isinstance(checkpoint.get("step"), str)
                        and re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", checkpoint["step"])
                        and checkpoint.get("safe_to_resume") is True
                        and isinstance(checkpoint.get("data"), dict)
                    )
                    if safe:
                        delay = self._retry_delay_seconds(row["task_id"], row["attempt_count"])
                        retry_after = (now + timedelta(seconds=delay)).isoformat()
                        state, event, dead_at = "RETRY_WAIT", "lease_expired_retry_wait", None
                    else:
                        state, event, retry_after, dead_at = "UNKNOWN", "lease_expired_unknown", None, None
                if state == "DEAD_LETTER":
                    error_code = "LEASE_EXPIRED_RETRY_BUDGET_EXHAUSTED"
                elif state == "UNKNOWN":
                    error_code = "LEASE_EXPIRED_WITHOUT_SAFE_CHECKPOINT"
                else:
                    error_code = None
                db.execute(
                    """UPDATE automation_tasks SET state=?,worker=NULL,lease_until=NULL,
                           retry_after=?,dead_lettered_at=?,last_error_code=?,
                           version=version+1,updated_at=?
                       WHERE task_id=? AND lease_generation=?""",
                    (
                        state, retry_after, dead_at, error_code, current,
                        row["task_id"], row["lease_generation"],
                    ),
                )
                self._event(db, row["task_id"], event, {
                    "attempt_count": row["attempt_count"], "max_attempts": row["max_attempts"],
                    "lease_generation": row["lease_generation"], "checkpoint_seq": row["checkpoint_seq"],
                    "retry_after": retry_after, "last_error_code": error_code,
                })
                recovered.append({"task_id": row["task_id"], "state": state, "retry_after": retry_after})
            db.execute("COMMIT")
        return recovered

    def claim(self, worker: str, lease_seconds: int = 30):
        if not isinstance(worker, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}", worker):
            raise ValueError("invalid worker identity")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or not 5 <= lease_seconds <= 300:
            raise ValueError("invalid worker task lease")
        self.recover_expired_leases()
        now = _now()
        expiry = (now + timedelta(seconds=lease_seconds)).isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            row = db.execute(
                """SELECT * FROM automation_tasks
                   WHERE state IN ('ELIGIBLE','RETRY_WAIT','CLAIMED','PLANNING')
                     AND (worker IS NULL OR worker='')
                     AND (retry_after IS NULL OR retry_after<=?)
                     AND attempt_count < max_attempts
                   ORDER BY created_at,issue_number LIMIT 1""",
                (now.isoformat(),),
            ).fetchone()
            if row is None:
                db.execute("COMMIT")
                return None
            new_state = "CLAIMED" if row["state"] in ("ELIGIBLE", "RETRY_WAIT") else row["state"]
            next_attempt = row["attempt_count"] + 1
            changed = db.execute(
                """UPDATE automation_tasks SET state=?,worker=?,lease_until=?,
                       lease_generation=lease_generation+1,version=version+1,
                       attempt_count=?,retry_after=NULL,updated_at=?
                   WHERE task_id=? AND version=? AND (worker IS NULL OR worker='')""",
                (new_state, worker, expiry, next_attempt, now.isoformat(), row["task_id"], row["version"]),
            ).rowcount
            if changed != 1:
                db.execute("ROLLBACK")
                raise JobConflict("worker task claim raced with another claimant")
            self._event(db, row["task_id"], "claimed", {
                "worker": worker, "attempt_count": next_attempt,
                "max_attempts": row["max_attempts"], "lease_generation": row["lease_generation"] + 1,
            })
            claimed = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (row["task_id"],)).fetchone()
            db.execute("COMMIT")
            return self._decode(claimed)

    def _assert_lease(self, db, task_id, worker, lease_generation):
        if isinstance(lease_generation, bool) or not isinstance(lease_generation, int) or lease_generation < 1:
            raise ValueError("lease generation must be a positive integer")
        row = db.execute(
            "SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)
        ).fetchone()
        if row is None:
            raise JobNotFound(task_id)
        if (row["worker"] != worker or row["lease_generation"] != lease_generation
                or not row["lease_until"] or row["lease_until"] <= _now().isoformat()
                or row["state"] not in ("CLAIMED", "PLANNING")):
            raise JobConflict("worker does not own the current fenced task lease")
        return row

    def heartbeat(self, task_id: str, worker: str, lease_generation: int,
                  lease_seconds: int = 30):
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or not 5 <= lease_seconds <= 300:
            raise ValueError("invalid worker task lease")
        now = _now()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            row = self._assert_lease(db, task_id, worker, lease_generation)
            db.execute(
                "UPDATE automation_tasks SET lease_until=?,version=version+1,updated_at=? WHERE task_id=?",
                ((now + timedelta(seconds=lease_seconds)).isoformat(), now.isoformat(), task_id),
            )
            self._event(db, task_id, "heartbeat", {"lease_generation": lease_generation})
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def transition(self, task_id: str, worker: str, lease_generation: int,
                   target: str, *, expected_version: int):
        allowed = {"CLAIMED": {"PLANNING", "BLOCKED", "FAILED", "CANCELLED"},
                   "PLANNING": {"BLOCKED", "FAILED", "CANCELLED"}}
        now = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            row = self._assert_lease(db, task_id, worker, lease_generation)
            if isinstance(expected_version, bool) or not isinstance(expected_version, int) or expected_version != row["version"]:
                db.execute("ROLLBACK")
                raise JobConflict("stale worker task version")
            if target not in allowed.get(row["state"], set()):
                db.execute("ROLLBACK")
                raise WorkerTaskPolicyError(f"transition {row['state']} -> {target} is not allowed")
            next_state, retry_after, dead_lettered_at = target, None, None
            error_code = None if target == "PLANNING" else row["last_error_code"]
            if target == "FAILED":
                error_code = "PLANNING_FAILED"
                if row["attempt_count"] < row["max_attempts"]:
                    next_state = "RETRY_WAIT"
                    retry_after = (_now() + timedelta(
                        seconds=self._retry_delay_seconds(task_id, row["attempt_count"])
                    )).isoformat()
                else:
                    next_state, dead_lettered_at = "DEAD_LETTER", now
            clear_lease = next_state != "PLANNING"
            db.execute(
                """UPDATE automation_tasks SET state=?,retry_after=?,last_error_code=?,
                       dead_lettered_at=?,
                       worker=CASE WHEN ? THEN NULL ELSE worker END,
                       lease_until=CASE WHEN ? THEN NULL ELSE lease_until END,
                       version=version+1,updated_at=? WHERE task_id=? AND version=?""",
                (next_state, retry_after, error_code, dead_lettered_at,
                 clear_lease, clear_lease, now, task_id, expected_version),
            )
            self._event(db, task_id, next_state.lower(), {
                "worker": worker, "lease_generation": lease_generation,
                "attempt_count": row["attempt_count"], "max_attempts": row["max_attempts"],
                "retry_after": retry_after, "error_code": error_code,
            })
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def checkpoint(self, task_id: str, worker: str, lease_generation: int,
                   sequence: int, checkpoint: dict):
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            raise ValueError("checkpoint sequence must be a positive integer")
        if not isinstance(checkpoint, dict) or set(checkpoint) != {"version", "step", "safe_to_resume", "data"}:
            raise ValueError("checkpoint must contain version, step, safe_to_resume, and data only")
        if checkpoint.get("version") != 1 or isinstance(checkpoint.get("version"), bool):
            raise ValueError("unsupported checkpoint version")
        if not isinstance(checkpoint.get("step"), str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", checkpoint["step"]):
            raise ValueError("invalid checkpoint step")
        if not isinstance(checkpoint.get("safe_to_resume"), bool) or not isinstance(checkpoint.get("data"), dict):
            raise ValueError("invalid checkpoint")
        def reject_sensitive(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if not isinstance(key, str) or re.search(r"(?:secret|password|token|credential|authorization|private.?key)", key, re.I):
                        raise ValueError("checkpoint contains prohibited sensitive field")
                    reject_sensitive(child)
            elif isinstance(value, list):
                for child in value:
                    reject_sensitive(child)
        reject_sensitive(checkpoint)
        encoded = _canonical(checkpoint)
        if len(encoded.encode("utf-8")) > 32768:
            raise ValueError("checkpoint exceeds 32 KiB")
        digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        now = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            row = self._assert_lease(db, task_id, worker, lease_generation)
            if sequence == row["checkpoint_seq"] and row["checkpoint_sha256"] == digest:
                db.execute("COMMIT")
                return self._decode(row)
            if sequence != row["checkpoint_seq"] + 1:
                db.execute("ROLLBACK")
                raise JobConflict("checkpoint sequence must advance exactly once")
            db.execute("UPDATE automation_tasks SET checkpoint_json=?,checkpoint_seq=?,checkpoint_sha256=?,version=version+1,updated_at=? WHERE task_id=?",
                       (encoded, sequence, digest, now, task_id))
            self._event(db, task_id, "checkpoint", {"sequence": sequence, "sha256": digest, "lease_generation": lease_generation})
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def release(self, task_id: str, worker: str, lease_generation: int):
        now = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            row = self._assert_lease(db, task_id, worker, lease_generation)
            if row["attempt_count"] >= row["max_attempts"]:
                db.execute(
                    """UPDATE automation_tasks
                       SET state='DEAD_LETTER',worker=NULL,lease_until=NULL,
                           retry_after=NULL,dead_lettered_at=?,
                           last_error_code='RETRY_BUDGET_EXHAUSTED',
                           version=version+1,updated_at=?
                       WHERE task_id=? AND version=?""",
                    (now, now, task_id, row["version"]),
                )
                self._event(db, task_id, "dead_lettered", {
                    "reason_code": "RETRY_BUDGET_EXHAUSTED",
                    "lease_generation": lease_generation,
                    "attempt_count": row["attempt_count"],
                    "max_attempts": row["max_attempts"],
                    "release_reason": "worker_released_final_attempt",
                })
            else:
                db.execute(
                    "UPDATE automation_tasks SET worker=NULL,lease_until=NULL,version=version+1,updated_at=? WHERE task_id=?",
                    (now, task_id),
                )
                self._event(db, task_id, "lease_released", {"lease_generation": lease_generation})
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def cancel(self, task_id: str, actor: str):
        if not isinstance(actor, str) or not actor.strip() or len(actor) > 200 or any(ord(c) < 32 for c in actor):
            raise ValueError("invalid cancellation actor")
        now = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            row = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            if row is None:
                raise JobNotFound(task_id)
            if row["state"] in ("CANCELLED", "CANCEL_REQUESTED", "DEAD_LETTER", "BLOCKED", "FAILED"):
                db.execute("COMMIT")
                return self._decode(row)
            if row["state"] in ("ELIGIBLE", "RETRY_WAIT", "UNKNOWN"):
                state = "CANCELLED"
                worker = lease_until = None
            elif row["state"] in ("CLAIMED", "PLANNING"):
                active_lease = (
                    isinstance(row["worker"], str) and bool(row["worker"])
                    and isinstance(row["lease_until"], str) and row["lease_until"] > now
                )
                if active_lease:
                    state, worker, lease_until = "CANCEL_REQUESTED", row["worker"], row["lease_until"]
                else:
                    state = "CANCELLED"
                    worker = lease_until = None
            else:
                db.execute("ROLLBACK")
                raise WorkerTaskPolicyError("task cannot be cancelled from its current state")
            db.execute(
                """UPDATE automation_tasks SET state=?,worker=?,lease_until=?,retry_after=NULL,
                       cancel_requested_at=?,version=version+1,updated_at=?
                   WHERE task_id=? AND version=?""",
                (state, worker, lease_until, now, now, task_id, row["version"]),
            )
            self._event(db, task_id, state.lower(), {"actor": actor, "lease_generation": row["lease_generation"]})
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def acknowledge_cancel(self, task_id: str, worker: str, lease_generation: int):
        if (isinstance(lease_generation, bool) or not isinstance(lease_generation, int)
                or lease_generation < 1):
            raise ValueError("lease generation must be a positive integer")
        now = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            row = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            if row is None:
                raise JobNotFound(task_id)
            if (row["state"] != "CANCEL_REQUESTED" or row["worker"] != worker
                    or row["lease_generation"] != lease_generation
                    or not row["lease_until"] or row["lease_until"] <= now):
                raise JobConflict("worker does not own the active cancellation lease")
            db.execute(
                """UPDATE automation_tasks SET state='CANCELLED',worker=NULL,lease_until=NULL,
                       version=version+1,updated_at=? WHERE task_id=? AND version=?""",
                (now, task_id, row["version"]),
            )
            self._event(db, task_id, "cancelled", {"worker": worker, "lease_generation": lease_generation})
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def resume_unknown(self, task_id: str, actor: str):
        if not isinstance(actor, str) or not actor.strip() or len(actor) > 200 or any(ord(c) < 32 for c in actor):
            raise ValueError("invalid recovery actor")
        now = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_audit_chain(db)
            row = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            if row is None:
                raise JobNotFound(task_id)
            if row["state"] != "UNKNOWN":
                raise JobConflict("only UNKNOWN tasks can be explicitly resumed")
            if row["attempt_count"] >= row["max_attempts"]:
                db.execute("ROLLBACK")
                raise JobConflict("task exhausted its maximum attempt count")
            db.execute(
                """UPDATE automation_tasks SET state='RETRY_WAIT',retry_after=NULL,
                       last_error_code=NULL,version=version+1,updated_at=?
                   WHERE task_id=? AND version=?""",
                (now, task_id, row["version"]),
            )
            self._event(db, task_id, "unknown_resumed", {
                "actor": actor, "attempt_count": row["attempt_count"],
                "max_attempts": row["max_attempts"], "checkpoint_seq": row["checkpoint_seq"],
            })
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def get(self, task_id: str):
        with self.job_store.lock, self.job_store.db() as db:
            self._verify_audit_chain(db)
            return self._decode(db.execute(
                "SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)
            ).fetchone())

    def list_recent(self, limit: int = 100):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("invalid limit")
        with self.job_store.lock, self.job_store.db() as db:
            self._verify_audit_chain(db)
            rows = db.execute(
                "SELECT * FROM automation_tasks ORDER BY created_at DESC,issue_number LIMIT ?",
                (limit,),
            )
            return [self._decode(row) for row in rows]

    def events(self, task_id: str):
        with self.job_store.lock, self.job_store.db() as db:
            self._verify_audit_chain(db)
            if not db.execute("SELECT 1 FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone():
                raise JobNotFound(task_id)
            return [
                {
                    "id": row["id"], "event": row["event"], "detail": json.loads(row["detail"]),
                    "created_at": row["created_at"],
                    "origin_delivery_id": row["origin_delivery_id"],
                    "origin_actor_id": row["origin_actor_id"],
                    "origin_actor_login": row["origin_actor_login"],
                    "policy_version": row["policy_version"], "source_sha": row["source_sha"],
                    "lease_generation": row["lease_generation"],
                    "prev_hash": row["prev_hash"], "event_hash": row["event_hash"],
                }
                for row in db.execute(
                    "SELECT * FROM automation_task_audit WHERE task_id=? ORDER BY id", (task_id,)
                )
            ]
