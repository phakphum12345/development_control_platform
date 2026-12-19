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

    DEFAULT_MAX_ATTEMPTS = 3
    RETRY_BASE_SECONDS = 5
    RETRY_MAX_SECONDS = 300
    RETRYABLE_ERROR_CODES = {
        "github_rate_limited",
        "github_timeout",
        "github_unavailable",
        "provider_timeout",
        "provider_unavailable",
        "service_unavailable",
        "transient_network_error",
    }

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
                    last_error_code TEXT,
                    blocked_reason TEXT,
                    quarantine_reason TEXT,
                    superseded_by_task_id TEXT,
                    superseded_by_sha TEXT,
                    superseded_by_revision TEXT,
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
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(automation_tasks)")}
            migrations = {
                "checkpoint_seq": "INTEGER NOT NULL DEFAULT 0",
                "attempt_count": "INTEGER NOT NULL DEFAULT 0",
                "max_attempts": f"INTEGER NOT NULL DEFAULT {self.DEFAULT_MAX_ATTEMPTS}",
                "retry_after": "TEXT",
                "last_error_code": "TEXT",
                "blocked_reason": "TEXT",
                "quarantine_reason": "TEXT",
                "superseded_by_task_id": "TEXT",
                "superseded_by_sha": "TEXT",
                "superseded_by_revision": "TEXT",
            }
            for name, definition in migrations.items():
                if name not in columns:
                    db.execute(
                        f"ALTER TABLE automation_tasks ADD COLUMN {name} {definition}"
                    )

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
    def _event(db, task_id, event, detail=None):
        db.execute(
            "INSERT INTO automation_task_events(task_id,event,detail,created_at) VALUES(?,?,?,?)",
            (task_id, event, _canonical(detail or {}), _now().isoformat()),
        )

    def enqueue(self, queue: dict[str, Any], *, repository: str,
                source_sha: str, policy_version: str = "dcp-worker-durable-v1"):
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
            revision = str(
                item.get("revision") or item.get("updated_at") or item.get("updatedAt") or ""
            )
            if not revision.strip() or len(revision) > 200:
                raise WorkerTaskPolicyError(f"Issue #{issue} has invalid task revision")
            if item.get("hasAcceptanceCriteria") is not True:
                raise WorkerTaskPolicyError(
                    f"Issue #{issue} does not have verified Acceptance Criteria"
                )
            dependencies = item.get("dependencies") or []
            if (
                not isinstance(dependencies, list)
                or any(
                    isinstance(x, bool) or not isinstance(x, int) or x < 1
                    for x in dependencies
                )
                or len(set(dependencies)) != len(dependencies)
            ):
                raise WorkerTaskPolicyError(f"Issue #{issue} has invalid or duplicate dependencies")
            idem = make_idempotency_key(
                repository=repository, issue=issue, revision=revision,
                source_sha=source_sha, policy_version=policy_version,
            )
            values = {
                "repository": repository, "issue_number": issue, "title": title,
                "issue_url": url, "revision": revision, "source_sha": source_sha,
                "policy_version": policy_version,
                "dependencies_json": _canonical(sorted(set(dependencies))),
            }
            fingerprint = _canonical(values)
            prepared.append((idem, fingerprint, values))

        created = []
        timestamp = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            for idem, fingerprint, values in prepared:
                old = db.execute(
                    "SELECT * FROM automation_tasks WHERE idempotency_key=?", (idem,)
                ).fetchone()
                if old:
                    if old["fingerprint"] != fingerprint:
                        raise JobConflict("worker task idempotency conflict")
                    created.append(self._decode(old))
                    continue
                task_id = str(uuid.uuid4())
                db.execute(
                    """INSERT INTO automation_tasks(
                        task_id,idempotency_key,fingerprint,repository,issue_number,title,
                        issue_url,revision,source_sha,policy_version,dependencies_json,
                        state,version,created_at,updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,'ELIGIBLE',1,?,?)""",
                    (task_id, idem, fingerprint, values["repository"], values["issue_number"],
                     values["title"], values["issue_url"], values["revision"],
                     values["source_sha"], values["policy_version"],
                     values["dependencies_json"], timestamp, timestamp),
                )
                self._event(db, task_id, "eligible", {
                    "issue": values["issue_number"], "source_sha": source_sha,
                    "policy_version": policy_version,
                })
                row = db.execute(
                    "SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)
                ).fetchone()
                created.append(self._decode(row))

                # A new verified revision supersedes stale plans that are not
                # currently held by a worker lease. Active workers must call
                # supersede() after their own source revalidation.
                stale_rows = db.execute(
                    """SELECT task_id FROM automation_tasks
                       WHERE repository=? AND issue_number=? AND task_id<>?
                         AND state IN (
                           'ELIGIBLE','BLOCKED','FAILED','RETRY_WAIT',
                           'QUARANTINED','NEEDS_REVIEW'
                         )
                         AND (
                           revision<>? OR source_sha<>? OR policy_version<>?
                         )""",
                    (
                        values["repository"], values["issue_number"], task_id,
                        values["revision"], values["source_sha"], values["policy_version"],
                    ),
                ).fetchall()
                for stale in stale_rows:
                    stale_id = stale["task_id"]
                    db.execute(
                        """UPDATE automation_tasks
                           SET state='SUPERSEDED',worker=NULL,lease_until=NULL,
                               retry_after=NULL,last_error_code=NULL,
                               blocked_reason=NULL,quarantine_reason=NULL,
                               superseded_by_task_id=?,superseded_by_sha=?,
                               superseded_by_revision=?,
                               version=version+1,updated_at=?
                           WHERE task_id=?""",
                        (
                            task_id, values["source_sha"], values["revision"],
                            timestamp, stale_id,
                        ),
                    )
                    self._event(db, stale_id, "superseded", {
                        "superseded_by_task_id": task_id,
                        "replacement_source_sha": values["source_sha"],
                        "replacement_revision": values["revision"],
                    })
            db.execute("COMMIT")
        return created

    def claim(self, worker: str, lease_seconds: int = 30):
        if not isinstance(worker, str) or not re.fullmatch(
            r"[A-Za-z0-9_.:-]{1,100}", worker
        ):
            raise ValueError("invalid worker identity")
        if (
            isinstance(lease_seconds, bool)
            or not isinstance(lease_seconds, int)
            or not 5 <= lease_seconds <= 300
        ):
            raise ValueError("invalid worker task lease")

        now = _now()
        now_text = now.isoformat()
        expiry = (now + timedelta(seconds=lease_seconds)).isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")

            # An expired lease is a failed attempt. Once the fixed retry budget
            # is exhausted it is quarantined instead of being reclaimed forever.
            exhausted = db.execute(
                """SELECT task_id,lease_generation,attempt_count,max_attempts
                   FROM automation_tasks
                   WHERE state IN ('CLAIMED','PLANNING')
                     AND worker IS NOT NULL
                     AND lease_until IS NOT NULL
                     AND lease_until<=?
                     AND attempt_count>=max_attempts""",
                (now_text,),
            ).fetchall()
            for stale in exhausted:
                db.execute(
                    """UPDATE automation_tasks
                       SET state='QUARANTINED',worker=NULL,lease_until=NULL,
                           retry_after=NULL,
                           quarantine_reason='lease_retry_budget_exhausted',
                           version=version+1,updated_at=?
                       WHERE task_id=?""",
                    (now_text, stale["task_id"]),
                )
                self._event(db, stale["task_id"], "quarantined", {
                    "reason": "lease_retry_budget_exhausted",
                    "attempt_count": stale["attempt_count"],
                    "max_attempts": stale["max_attempts"],
                    "expired_lease_generation": stale["lease_generation"],
                })

            row = db.execute(
                """SELECT * FROM automation_tasks
                   WHERE
                     state='ELIGIBLE'
                     OR (
                       state='RETRY_WAIT'
                       AND retry_after IS NOT NULL
                       AND retry_after<=?
                     )
                     OR (
                       state IN ('CLAIMED','PLANNING')
                       AND (
                         worker IS NULL
                         OR lease_until IS NULL
                         OR lease_until<=?
                       )
                     )
                   ORDER BY created_at,issue_number LIMIT 1""",
                (now_text, now_text),
            ).fetchone()
            if row is None:
                db.execute("COMMIT")
                return None

            new_attempt = (
                row["state"] in ("ELIGIBLE", "RETRY_WAIT")
                or (
                    row["worker"] is not None
                    and (
                        row["lease_until"] is None
                        or row["lease_until"] <= now_text
                    )
                )
            )
            attempt_count = row["attempt_count"] + (1 if new_attempt else 0)
            if attempt_count > row["max_attempts"]:
                db.execute(
                    """UPDATE automation_tasks
                       SET state='QUARANTINED',worker=NULL,lease_until=NULL,
                           retry_after=NULL,
                           quarantine_reason='retry_budget_exhausted',
                           version=version+1,updated_at=?
                       WHERE task_id=?""",
                    (now_text, row["task_id"]),
                )
                self._event(db, row["task_id"], "quarantined", {
                    "reason": "retry_budget_exhausted",
                    "attempt_count": row["attempt_count"],
                    "max_attempts": row["max_attempts"],
                })
                db.execute("COMMIT")
                return None

            new_state = (
                "CLAIMED"
                if row["state"] in ("ELIGIBLE", "RETRY_WAIT")
                else row["state"]
            )
            changed = db.execute(
                """UPDATE automation_tasks
                   SET state=?,worker=?,lease_until=?,retry_after=NULL,
                       last_error_code=NULL,blocked_reason=NULL,quarantine_reason=NULL,
                       attempt_count=?,lease_generation=lease_generation+1,
                       version=version+1,updated_at=?
                   WHERE task_id=? AND version=?""",
                (
                    new_state, worker, expiry, attempt_count, now_text,
                    row["task_id"], row["version"],
                ),
            ).rowcount
            if changed != 1:
                db.execute("ROLLBACK")
                raise JobConflict("worker task claim raced with another claimant")
            self._event(db, row["task_id"], "claimed", {
                "worker": worker,
                "lease_generation": row["lease_generation"] + 1,
                "attempt_count": attempt_count,
                "max_attempts": row["max_attempts"],
            })
            claimed = db.execute(
                "SELECT * FROM automation_tasks WHERE task_id=?", (row["task_id"],)
            ).fetchone()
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
            row = self._assert_lease(db, task_id, worker, lease_generation)
            db.execute(
                "UPDATE automation_tasks SET lease_until=?,version=version+1,updated_at=? WHERE task_id=?",
                ((now + timedelta(seconds=lease_seconds)).isoformat(), now.isoformat(), task_id),
            )
            self._event(db, task_id, "heartbeat", {"lease_generation": lease_generation})
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def transition(
        self, task_id: str, worker: str, lease_generation: int,
        target: str, *, expected_version: int, reason_code: str | None = None,
    ):
        allowed = {
            "CLAIMED": {"PLANNING", "BLOCKED", "FAILED", "CANCELLED"},
            "PLANNING": {
                "BLOCKED", "FAILED", "CANCELLED", "NEEDS_REVIEW",
            },
        }
        if reason_code is not None and not re.fullmatch(
            r"[a-z0-9_.-]{1,120}", reason_code
        ):
            raise ValueError("reason_code must be a stable safe error code")

        now = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._assert_lease(db, task_id, worker, lease_generation)
            if (
                isinstance(expected_version, bool)
                or not isinstance(expected_version, int)
                or expected_version != row["version"]
            ):
                db.execute("ROLLBACK")
                raise JobConflict("stale worker task version")
            if target not in allowed.get(row["state"], set()):
                db.execute("ROLLBACK")
                raise WorkerTaskPolicyError(
                    f"transition {row['state']} -> {target} is not allowed"
                )

            plan_evidence = None
            if target == "NEEDS_REVIEW":
                decoded = self._decode(row)
                checkpoint = decoded.get("checkpoint")
                if (
                    decoded.get("checkpoint_integrity") != "verified"
                    or not isinstance(checkpoint, dict)
                    or checkpoint.get("step") != "plan-created"
                ):
                    db.execute("ROLLBACK")
                    raise WorkerTaskPolicyError(
                        "NEEDS_REVIEW requires a verified plan-created checkpoint"
                    )
                data = checkpoint.get("data")
                if not isinstance(data, dict):
                    db.execute("ROLLBACK")
                    raise WorkerTaskPolicyError("plan checkpoint data is invalid")
                plan_hash = data.get("plan_sha256")
                evidence_refs = data.get("evidence_refs")
                if (
                    not isinstance(plan_hash, str)
                    or not re.fullmatch(r"[0-9a-f]{64}", plan_hash)
                    or not isinstance(evidence_refs, list)
                    or not evidence_refs
                    or len(evidence_refs) > 50
                    or any(
                        not isinstance(ref, str) or not ref or len(ref) > 300
                        for ref in evidence_refs
                    )
                ):
                    db.execute("ROLLBACK")
                    raise WorkerTaskPolicyError(
                        "plan checkpoint requires a SHA-256 and evidence references"
                    )
                plan_evidence = {
                    "plan_sha256": plan_hash,
                    "evidence_refs": evidence_refs,
                }

            if target in {"BLOCKED", "FAILED"} and reason_code is None:
                db.execute("ROLLBACK")
                raise WorkerTaskPolicyError(
                    f"{target} requires an auditable reason_code"
                )

            terminal = target in {
                "BLOCKED", "FAILED", "CANCELLED", "NEEDS_REVIEW", "SUPERSEDED",
            }
            db.execute(
                """UPDATE automation_tasks
                   SET state=?,worker=?,lease_until=?,retry_after=NULL,
                       blocked_reason=?,last_error_code=?,quarantine_reason=NULL,
                       version=version+1,
                       updated_at=?
                   WHERE task_id=? AND version=?""",
                (
                    target,
                    None if terminal else worker,
                    None if terminal else row["lease_until"],
                    reason_code if target == "BLOCKED" else None,
                    reason_code if target == "FAILED" else None,
                    now, task_id, expected_version,
                ),
            )
            if target == "NEEDS_REVIEW":
                self._event(db, task_id, "plan_created", {
                    "worker": worker,
                    "lease_generation": lease_generation,
                    **plan_evidence,
                })
            self._event(db, task_id, target.lower(), {
                "worker": worker,
                "lease_generation": lease_generation,
                **({"reason_code": reason_code} if reason_code else {}),
                **(plan_evidence or {}),
            })
            updated = db.execute(
                "SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def record_failure(
        self, task_id: str, worker: str, lease_generation: int, *,
        expected_version: int, error_code: str, retryable: bool,
    ):
        if not isinstance(error_code, str) or not re.fullmatch(
            r"[a-z0-9_.-]{1,120}", error_code
        ):
            raise ValueError("error_code must be a stable safe error code")
        if not isinstance(retryable, bool):
            raise ValueError("retryable must be boolean")
        if retryable and error_code not in self.RETRYABLE_ERROR_CODES:
            raise WorkerTaskPolicyError(
                "error code is not retryable under the planning-task policy"
            )

        now = _now()
        now_text = now.isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._assert_lease(db, task_id, worker, lease_generation)
            if (
                isinstance(expected_version, bool)
                or not isinstance(expected_version, int)
                or expected_version != row["version"]
            ):
                db.execute("ROLLBACK")
                raise JobConflict("stale worker task version")

            attempt_count = row["attempt_count"]
            max_attempts = row["max_attempts"]
            retry_after = None
            quarantine_reason = None
            delay = None
            if retryable and attempt_count < max_attempts:
                delay = min(
                    self.RETRY_BASE_SECONDS * (2 ** max(attempt_count - 1, 0)),
                    self.RETRY_MAX_SECONDS,
                )
                retry_after = (now + timedelta(seconds=delay)).isoformat()
                target = "RETRY_WAIT"
                event = "retry_wait"
            elif retryable:
                target = "QUARANTINED"
                event = "quarantined"
                quarantine_reason = "retry_budget_exhausted"
            else:
                target = "FAILED"
                event = "failed"

            db.execute(
                """UPDATE automation_tasks
                   SET state=?,worker=NULL,lease_until=NULL,retry_after=?,
                       last_error_code=?,blocked_reason=NULL,quarantine_reason=?,
                       version=version+1,
                       updated_at=?
                   WHERE task_id=? AND version=?""",
                (
                    target, retry_after, error_code, quarantine_reason,
                    now_text, task_id, expected_version,
                ),
            )
            self._event(db, task_id, event, {
                "error_code": error_code,
                "retryable": retryable,
                "attempt_count": attempt_count,
                "max_attempts": max_attempts,
                **({"retry_after": retry_after, "backoff_seconds": delay} if delay else {}),
                **({"quarantine_reason": quarantine_reason} if quarantine_reason else {}),
            })
            updated = db.execute(
                "SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)
            ).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def supersede(
        self, task_id: str, worker: str, lease_generation: int, *,
        expected_version: int, replacement_source_sha: str,
        replacement_revision: str,
    ):
        if not isinstance(replacement_source_sha, str) or not re.fullmatch(
            r"[0-9a-f]{40}", replacement_source_sha
        ):
            raise ValueError("replacement source SHA is invalid")
        if (
            not isinstance(replacement_revision, str)
            or not replacement_revision.strip()
            or len(replacement_revision) > 200
        ):
            raise ValueError("replacement revision is invalid")

        now = _now().isoformat()
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = self._assert_lease(db, task_id, worker, lease_generation)
            if (
                isinstance(expected_version, bool)
                or not isinstance(expected_version, int)
                or expected_version != row["version"]
            ):
                db.execute("ROLLBACK")
                raise JobConflict("stale worker task version")
            if (
                row["source_sha"] == replacement_source_sha
                and row["revision"] == replacement_revision
            ):
                db.execute("ROLLBACK")
                raise WorkerTaskPolicyError(
                    "replacement source and revision do not supersede this task"
                )
            db.execute(
                """UPDATE automation_tasks
                   SET state='SUPERSEDED',worker=NULL,lease_until=NULL,
                       retry_after=NULL,last_error_code=NULL,blocked_reason=NULL,
                       quarantine_reason=NULL,superseded_by_sha=?,
                       superseded_by_revision=?,version=version+1,updated_at=?
                   WHERE task_id=? AND version=?""",
                (
                    replacement_source_sha, replacement_revision,
                    now, task_id, expected_version,
                ),
            )
            self._event(db, task_id, "superseded", {
                "worker": worker,
                "lease_generation": lease_generation,
                "replacement_source_sha": replacement_source_sha,
                "replacement_revision": replacement_revision,
            })
            updated = db.execute(
                "SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)
            ).fetchone()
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
            self._assert_lease(db, task_id, worker, lease_generation)
            db.execute(
                "UPDATE automation_tasks SET worker=NULL,lease_until=NULL,version=version+1,updated_at=? WHERE task_id=?",
                (now, task_id),
            )
            self._event(db, task_id, "lease_released", {"lease_generation": lease_generation})
            updated = db.execute("SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def get(self, task_id: str):
        with self.job_store.lock, self.job_store.db() as db:
            return self._decode(db.execute(
                "SELECT * FROM automation_tasks WHERE task_id=?", (task_id,)
            ).fetchone())

    def list_recent(self, limit: int = 100):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("invalid limit")
        with self.job_store.lock, self.job_store.db() as db:
            rows = db.execute(
                "SELECT * FROM automation_tasks ORDER BY created_at DESC,issue_number LIMIT ?",
                (limit,),
            )
            return [self._decode(row) for row in rows]

    def events(self, task_id: str):
        with self.job_store.lock, self.job_store.db() as db:
            if not db.execute("SELECT 1 FROM automation_tasks WHERE task_id=?", (task_id,)).fetchone():
                raise JobNotFound(task_id)
            return [
                {"id": row["id"], "event": row["event"], "detail": json.loads(row["detail"]),
                 "created_at": row["created_at"]}
                for row in db.execute(
                    "SELECT * FROM automation_task_events WHERE task_id=? ORDER BY id", (task_id,)
                )
            ]
