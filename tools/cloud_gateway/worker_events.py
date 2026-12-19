"""Authenticated, read-only GitHub event intake for the DCP worker.

This module verifies signed webhook bodies and records delivery decisions in the
existing Gateway JobStore database. It does not dispatch code, mutate GitHub,
create credentials, or enable a worker runtime.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .job_control import JobConflict


MAX_BODY_BYTES = 1024 * 1024
MAX_EVENT_AGE = timedelta(hours=24)
MAX_FUTURE_SKEW = timedelta(minutes=5)
_ZERO_HASH = "0" * 64
_VERIFIED_EVENT_TOKEN = object()
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_SIGNATURE_RE = re.compile(r"^sha256=([0-9a-f]{64})$")
_REPOSITORY_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")

_ALLOWED_ACTIONS = {
    "issues": {"opened", "edited", "labeled", "unlabeled", "reopened", "closed"},
    "pull_request": {
        "opened", "edited", "synchronize", "reopened", "closed",
        "ready_for_review", "converted_to_draft", "labeled", "unlabeled",
    },
    "pull_request_review": {"submitted", "edited", "dismissed"},
    "issue_comment": {"created", "edited", "deleted"},
    "pull_request_review_comment": {"created", "edited", "deleted"},
    "check_suite": {"completed", "requested", "rerequested"},
    "workflow_run": {"completed", "requested", "in_progress"},
}


class WorkerEventError(ValueError):
    """A malformed or unauthenticated event; no delivery record is written."""


class WorkerEventConflict(JobConflict):
    """A delivery identifier or immutable event record was reused inconsistently."""


class WorkerEventIntegrityError(RuntimeError):
    """The append-only event hash chain or a stored decision digest is invalid."""


@dataclass(frozen=True)
class VerifiedGitHubEvent:
    schema_version: int
    provider: str
    repository: str
    delivery_id: str
    event_name: str
    action: str
    actor_id: int
    actor_login: str
    source_sha: str
    received_at: str
    payload_sha256: str
    object_number: int | None
    object_updated_at: str | None
    head_sha: str | None
    _verification_marker: object = field(repr=False, compare=False)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _parse_time(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value or len(value) > 64:
        raise WorkerEventError(f"invalid {field}")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise WorkerEventError(f"invalid {field}") from None
    if parsed.tzinfo is None:
        raise WorkerEventError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _event_object(payload: dict, event_name: str) -> tuple[dict, int | None, str | None, str | None]:
    if event_name == "issues":
        obj = payload.get("issue")
        if not isinstance(obj, dict) or "pull_request" in obj:
            raise WorkerEventError("issue event object is invalid")
        number = obj.get("number")
    elif event_name == "pull_request":
        obj = payload.get("pull_request")
        if not isinstance(obj, dict):
            raise WorkerEventError("pull request event object is invalid")
        number = obj.get("number")
    elif event_name in {"pull_request_review", "pull_request_review_comment"}:
        obj = payload.get("pull_request")
        child_key = "review" if event_name == "pull_request_review" else "comment"
        child = payload.get(child_key)
        if not isinstance(obj, dict) or not isinstance(child, dict):
            raise WorkerEventError("pull request review event object is invalid")
        number = obj.get("number")
    elif event_name == "issue_comment":
        issue = payload.get("issue")
        obj = payload.get("comment")
        if not isinstance(issue, dict) or "pull_request" not in issue or not isinstance(obj, dict):
            raise WorkerEventError("pull request conversation comment event object is invalid")
        number = issue.get("number")
    elif event_name == "check_suite":
        obj = payload.get("check_suite")
        if not isinstance(obj, dict):
            raise WorkerEventError("check suite event object is invalid")
        number = None
    elif event_name == "workflow_run":
        obj = payload.get("workflow_run")
        if not isinstance(obj, dict):
            raise WorkerEventError("workflow run event object is invalid")
        number = None
    else:
        raise WorkerEventError("unsupported event type")

    if number is not None and (
        isinstance(number, bool) or not isinstance(number, int) or number < 1
    ):
        raise WorkerEventError("event object number is invalid")
    updated = obj.get("updated_at") or obj.get("submitted_at") or obj.get("created_at") or obj.get("completed_at")
    updated_at = _parse_time(updated, "event object timestamp").isoformat() if updated else None
    head_sha = obj.get("head_sha")
    if head_sha is not None and (
        not isinstance(head_sha, str) or not _SHA_RE.fullmatch(head_sha)
    ):
        raise WorkerEventError("event head SHA is invalid")
    return obj, number, updated_at, head_sha


def verify_github_webhook(
    raw_body: bytes,
    signature_header: str,
    delivery_id: str,
    event_name: str,
    secret: bytes | str,
    *,
    repository: str,
    source_sha: str,
    now: datetime | None = None,
    max_event_age: timedelta = MAX_EVENT_AGE,
) -> VerifiedGitHubEvent:
    """Verify GitHub's HMAC-SHA256 body signature and normalize bounded metadata.

    GitHub's signature authenticates the raw body, not the HTTP delivery header.
    Therefore the processor also deduplicates by payload digest and revalidates
    Issue revision against current GitHub truth before creating a planning task.
    source_sha must be obtained by the trusted caller from the repository's
    current main ref; it is never read from an untrusted browser field.
    """
    if not isinstance(raw_body, bytes) or not raw_body or len(raw_body) > MAX_BODY_BYTES:
        raise WorkerEventError("webhook body is empty or exceeds the size limit")
    if not isinstance(secret, (bytes, str)):
        raise WorkerEventError("webhook secret is unavailable")
    key = secret.encode("utf-8") if isinstance(secret, str) else secret
    if len(key) < 32:
        raise WorkerEventError("webhook secret must contain at least 32 bytes")
    if not isinstance(repository, str) or not _REPOSITORY_RE.fullmatch(repository):
        raise WorkerEventError("configured repository is invalid")
    if not isinstance(source_sha, str) or not _SHA_RE.fullmatch(source_sha):
        raise WorkerEventError("trusted current-main SHA is invalid")
    if not isinstance(delivery_id, str):
        raise WorkerEventError("delivery ID is invalid")
    try:
        normalized_delivery = str(uuid.UUID(delivery_id))
    except (ValueError, AttributeError):
        raise WorkerEventError("delivery ID must be a UUID") from None
    if not isinstance(event_name, str) or event_name not in _ALLOWED_ACTIONS:
        raise WorkerEventError("unsupported GitHub event type")

    if not isinstance(signature_header, str):
        raise WorkerEventError("GitHub signature header is invalid")
    match = _SIGNATURE_RE.fullmatch(signature_header)
    if not match:
        raise WorkerEventError("GitHub signature header is invalid")
    expected = hmac.new(key, raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(match.group(1), expected):
        raise WorkerEventError("GitHub webhook signature verification failed")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise WorkerEventError("webhook body is not valid UTF-8 JSON") from None
    if not isinstance(payload, dict):
        raise WorkerEventError("webhook payload must be an object")

    repository_data = payload.get("repository")
    if not isinstance(repository_data, dict):
        raise WorkerEventError("webhook repository metadata is missing")
    supplied_repository = repository_data.get("full_name")
    if not isinstance(supplied_repository, str) or supplied_repository.casefold() != repository.casefold():
        raise WorkerEventError("webhook repository does not match the configured repository")

    action = payload.get("action")
    if not isinstance(action, str) or action not in _ALLOWED_ACTIONS[event_name]:
        raise WorkerEventError("unsupported action for GitHub event type")
    sender = payload.get("sender")
    if not isinstance(sender, dict):
        raise WorkerEventError("webhook sender metadata is missing")
    actor_id = sender.get("id")
    actor_login = sender.get("login")
    if isinstance(actor_id, bool) or not isinstance(actor_id, int) or actor_id < 1:
        raise WorkerEventError("webhook sender ID is invalid")
    if not isinstance(actor_login, str) or not actor_login or len(actor_login) > 100:
        raise WorkerEventError("webhook sender login is invalid")

    _, object_number, object_updated_at, head_sha = _event_object(payload, event_name)
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        raise WorkerEventError("trusted clock must include a timezone")
    clock = clock.astimezone(timezone.utc)
    if object_updated_at:
        event_time = _parse_time(object_updated_at, "event object timestamp")
        if event_time > clock + MAX_FUTURE_SKEW:
            raise WorkerEventError("event timestamp is in the future")
        if clock - event_time > max_event_age:
            raise WorkerEventError("event timestamp is stale")

    return VerifiedGitHubEvent(
        schema_version=1,
        provider="github",
        repository=repository,
        delivery_id=normalized_delivery,
        event_name=event_name,
        action=action,
        actor_id=actor_id,
        actor_login=actor_login,
        source_sha=source_sha,
        received_at=clock.isoformat(),
        payload_sha256=hashlib.sha256(raw_body).hexdigest(),
        object_number=object_number,
        object_updated_at=object_updated_at,
        head_sha=head_sha,
        _verification_marker=_VERIFIED_EVENT_TOKEN,
    )


class WorkerEventDeliveryStore:
    """Append-only delivery journal sharing the existing Gateway JobStore DB."""

    def __init__(self, job_store):
        if not all(hasattr(job_store, name) for name in ("path", "lock", "db")):
            raise TypeError("an existing Gateway JobStore instance is required")
        self.job_store = job_store
        with job_store.lock, job_store.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS automation_event_deliveries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider TEXT NOT NULL,
                    repository TEXT NOT NULL,
                    delivery_id TEXT NOT NULL,
                    event_name TEXT NOT NULL,
                    action TEXT NOT NULL,
                    actor_id INTEGER NOT NULL,
                    actor_login TEXT NOT NULL,
                    source_sha TEXT NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    received_at TEXT NOT NULL,
                    object_number INTEGER,
                    object_updated_at TEXT,
                    head_sha TEXT,
                    status TEXT NOT NULL,
                    decision_json TEXT,
                    prev_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    decision_hash TEXT,
                    UNIQUE(provider, repository, delivery_id),
                    UNIQUE(provider, repository, event_name, action, payload_sha256)
                );
                CREATE INDEX IF NOT EXISTS automation_event_deliveries_status_idx
                    ON automation_event_deliveries(status, id);
            """)

    @staticmethod
    def _event_material(row: dict) -> dict:
        return {
            key: row[key] for key in (
                "provider", "repository", "delivery_id", "event_name", "action",
                "actor_id", "actor_login", "source_sha", "payload_sha256",
                "received_at", "object_number", "object_updated_at", "head_sha",
                "prev_hash",
            )
        }

    @classmethod
    def _verify_chain(cls, db) -> None:
        previous = _ZERO_HASH
        rows = db.execute("SELECT * FROM automation_event_deliveries ORDER BY id").fetchall()
        for raw in rows:
            row = dict(raw)
            if row["prev_hash"] != previous:
                raise WorkerEventIntegrityError("event journal predecessor hash is invalid")
            calculated = hashlib.sha256(_canonical(cls._event_material(row)).encode("utf-8")).hexdigest()
            if not hmac.compare_digest(row["event_hash"], calculated):
                raise WorkerEventIntegrityError("event journal hash is invalid")
            if row["status"] == "PROCESSED":
                if not isinstance(row["decision_json"], str) or not isinstance(row["decision_hash"], str):
                    raise WorkerEventIntegrityError("processed event decision is incomplete")
                expected = hashlib.sha256((row["event_hash"] + row["decision_json"]).encode("utf-8")).hexdigest()
                if not hmac.compare_digest(row["decision_hash"], expected):
                    raise WorkerEventIntegrityError("event decision digest is invalid")
            elif row["decision_hash"] is not None:
                raise WorkerEventIntegrityError("unprocessed event has a decision digest")
            previous = row["event_hash"]

    @staticmethod
    def _decode(row, *, duplicate: bool = False) -> dict:
        item = dict(row)
        item["duplicate"] = duplicate
        item["decision"] = json.loads(item["decision_json"]) if item.get("decision_json") else None
        return item

    def begin_delivery(self, event: VerifiedGitHubEvent) -> dict:
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_chain(db)
            existing = db.execute(
                "SELECT * FROM automation_event_deliveries WHERE provider=? AND repository=? AND delivery_id=?",
                (event.provider, event.repository, event.delivery_id),
            ).fetchone()
            if existing is not None:
                row = dict(existing)
                if (row["payload_sha256"] != event.payload_sha256
                        or row["event_name"] != event.event_name or row["action"] != event.action
                        or row["source_sha"] != event.source_sha):
                    db.execute("ROLLBACK")
                    raise WorkerEventConflict("delivery ID was reused for different event content")
                db.execute("COMMIT")
                return self._decode(row, duplicate=True)

            # Delivery IDs are headers, not part of GitHub's signed body. A
            # repeated signed body with a changed delivery ID is still a replay.
            replay = db.execute(
                """SELECT * FROM automation_event_deliveries
                   WHERE provider=? AND repository=? AND event_name=? AND action=? AND payload_sha256=?""",
                (event.provider, event.repository, event.event_name, event.action, event.payload_sha256),
            ).fetchone()
            if replay is not None:
                db.execute("COMMIT")
                return self._decode(dict(replay), duplicate=True)

            last = db.execute(
                "SELECT event_hash FROM automation_event_deliveries ORDER BY id DESC LIMIT 1"
            ).fetchone()
            previous = last["event_hash"] if last else _ZERO_HASH
            material = {
                "provider": event.provider,
                "repository": event.repository,
                "delivery_id": event.delivery_id,
                "event_name": event.event_name,
                "action": event.action,
                "actor_id": event.actor_id,
                "actor_login": event.actor_login,
                "source_sha": event.source_sha,
                "payload_sha256": event.payload_sha256,
                "received_at": event.received_at,
                "object_number": event.object_number,
                "object_updated_at": event.object_updated_at,
                "head_sha": event.head_sha,
                "prev_hash": previous,
            }
            event_hash = hashlib.sha256(_canonical(material).encode("utf-8")).hexdigest()
            db.execute(
                """INSERT INTO automation_event_deliveries(
                    provider,repository,delivery_id,event_name,action,actor_id,actor_login,
                    source_sha,payload_sha256,received_at,object_number,object_updated_at,
                    head_sha,status,prev_hash,event_hash
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'RECEIVED',?,?)""",
                (
                    event.provider, event.repository, event.delivery_id, event.event_name,
                    event.action, event.actor_id, event.actor_login, event.source_sha,
                    event.payload_sha256, event.received_at, event.object_number,
                    event.object_updated_at, event.head_sha, previous, event_hash,
                ),
            )
            row = db.execute(
                "SELECT * FROM automation_event_deliveries WHERE provider=? AND repository=? AND delivery_id=?",
                (event.provider, event.repository, event.delivery_id),
            ).fetchone()
            db.execute("COMMIT")
            return self._decode(row)

    def complete_delivery(self, delivery_id: str, decision: dict) -> dict:
        if not isinstance(decision, dict):
            raise ValueError("event decision must be an object")
        encoded = _canonical(decision)
        if len(encoded.encode("utf-8")) > 16384:
            raise ValueError("event decision exceeds 16 KiB")
        with self.job_store.lock, self.job_store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._verify_chain(db)
            row = db.execute(
                "SELECT * FROM automation_event_deliveries WHERE delivery_id=?",
                (delivery_id,),
            ).fetchone()
            if row is None:
                db.execute("ROLLBACK")
                raise WorkerEventError("event delivery does not exist")
            if row["status"] == "PROCESSED":
                if row["decision_json"] != encoded:
                    db.execute("ROLLBACK")
                    raise WorkerEventConflict("processed event decision cannot be replaced")
                db.execute("COMMIT")
                return self._decode(row, duplicate=True)
            digest = hashlib.sha256((row["event_hash"] + encoded).encode("utf-8")).hexdigest()
            db.execute(
                """UPDATE automation_event_deliveries
                   SET status='PROCESSED',decision_json=?,decision_hash=?
                   WHERE id=? AND status='RECEIVED'""",
                (encoded, digest, row["id"]),
            )
            updated = db.execute("SELECT * FROM automation_event_deliveries WHERE id=?", (row["id"],)).fetchone()
            db.execute("COMMIT")
            return self._decode(updated)

    def get_delivery(self, delivery_id: str) -> dict | None:
        with self.job_store.lock, self.job_store.db() as db:
            self._verify_chain(db)
            row = db.execute(
                "SELECT * FROM automation_event_deliveries WHERE delivery_id=?",
                (delivery_id,),
            ).fetchone()
            return self._decode(row) if row else None


class WorkerEventProcessor:
    """Deterministic issue-event processor; only creates planning records."""

    def __init__(
        self,
        job_store,
        task_store,
        *,
        repository: str,
        policy_version: str = "dcp-worker-event-v1",
        queue_verifier: Callable | None = None,
    ):
        if not isinstance(repository, str) or not _REPOSITORY_RE.fullmatch(repository):
            raise ValueError("configured repository is invalid")
        self.repository = repository
        self.task_store = task_store
        self.policy_version = policy_version
        self.deliveries = WorkerEventDeliveryStore(job_store)
        if queue_verifier is None:
            from .playlist_verifier import verify_playlist_queue

            queue_verifier = lambda queue, source_sha, repo: verify_playlist_queue(
                queue, source_sha, repository=repo
            )
        self.queue_verifier = queue_verifier

    def process(self, event: VerifiedGitHubEvent, queue: dict | None = None) -> dict:
        if (not isinstance(event, VerifiedGitHubEvent)
                or event._verification_marker is not _VERIFIED_EVENT_TOKEN
                or event.schema_version != 1 or event.provider != "github"):
            raise WorkerEventError("a verified GitHub event envelope is required")
        if event.repository.casefold() != self.repository.casefold():
            raise WorkerEventError("event repository is not authorized")
        existing = self.deliveries.begin_delivery(event)
        if existing["status"] == "PROCESSED":
            return {
                "status": "PROCESSED",
                "duplicate": True,
                "delivery_id": event.delivery_id,
                "decision": existing["decision"],
            }
        if existing["duplicate"] and existing["delivery_id"] != event.delivery_id:
            return {
                "status": "PENDING_DUPLICATE",
                "duplicate": True,
                "delivery_id": event.delivery_id,
                "duplicate_of": existing["delivery_id"],
                "decision": None,
            }

        decision: dict
        if event.event_name != "issues":
            decision = {"status": "OBSERVED_ONLY", "reason": "event_type_not_a_planning_trigger"}
        elif event.action not in {"opened", "edited", "labeled", "reopened"}:
            decision = {"status": "NOT_ELIGIBLE", "reason": "issue_action_not_eligible"}
        elif event.object_number is None or event.object_updated_at is None:
            decision = {"status": "BLOCKED", "reason": "issue_revision_missing"}
        elif not isinstance(queue, dict):
            decision = {"status": "BLOCKED", "reason": "trusted_queue_snapshot_required"}
        else:
            try:
                verified = self.queue_verifier(queue, event.source_sha, self.repository)
            except Exception as exc:
                status_code = getattr(exc, "status_code", None)
                if status_code in {400, 403, 409}:
                    decision = {"status": "BLOCKED", "reason": "queue_verification_rejected"}
                else:
                    # Leave the delivery RECEIVED so a transient source outage
                    # can be retried without acknowledging an unprocessed event.
                    raise
            else:
                ready = verified.get("ready_queue") if isinstance(verified, dict) else None
                candidates = [
                    item for item in ready if isinstance(item, dict)
                    and item.get("number") == event.object_number
                ] if isinstance(ready, list) else []
                if not candidates:
                    decision = {"status": "NOT_READY", "reason": "issue_not_in_verified_ready_queue"}
                elif _parse_time(candidates[0].get("revision"), "verified Issue revision").isoformat() != event.object_updated_at:
                    decision = {"status": "STALE_EVENT", "reason": "issue_revision_changed"}
                else:
                    one = dict(verified)
                    one["ready_queue"] = [candidates[0]]
                    one["summary"] = {"ready_candidates": 1}
                    tasks = self.task_store.enqueue(
                        one,
                        repository=self.repository,
                        source_sha=event.source_sha,
                        policy_version=self.policy_version,
                        provenance={
                            "delivery_id": event.delivery_id,
                            "actor_id": event.actor_id,
                            "actor_login": event.actor_login,
                        },
                    )
                    decision = {
                        "status": "ELIGIBLE",
                        "reason": "verified_current_issue_and_queue",
                        "issue_number": event.object_number,
                        "task_ids": [item["task_id"] for item in tasks],
                    }

        completed = self.deliveries.complete_delivery(event.delivery_id, decision)
        return {
            "status": completed["decision"]["status"],
            "duplicate": False,
            "delivery_id": event.delivery_id,
            "decision": completed["decision"],
        }
