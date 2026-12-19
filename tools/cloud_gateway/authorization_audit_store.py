"""Durable tenant-scoped hash-chained authorization decision audit."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
import time
import uuid
from contextlib import closing
from typing import Any

from .authorization_audit_migrations import validate_authorization_audit_schema


_ZERO_HASH = "0" * 64
_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"}
_ACTOR_KINDS = {"principal", "worker", "service", "anonymous"}
_TENANT_SCOPES = {"tenant", "platform", "unresolved"}
_DECISIONS = {"allow", "deny", "challenge"}
_DETAIL_KEYS = {"http_status", "membership_role", "resource_owner_verified", "capability"}
_ROLES = {"member", "viewer", "contributor", "maintainer", "tenant_admin", "owner", "operator"}


class AuthorizationAuditUnavailable(RuntimeError):
    """The required authorization audit store is unavailable or corrupted."""


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _uuid(value: str | None, field: str) -> str:
    try:
        parsed = uuid.UUID(value) if isinstance(value, str) else None
    except (ValueError, TypeError, AttributeError):
        parsed = None
    if parsed is None or str(parsed) != value:
        raise ValueError(f"{field} must be a canonical UUID")
    return value


def _safe_text(value: Any, field: str, maximum: int, pattern: str | None = None) -> str:
    if not isinstance(value, str) or not value or len(value) > maximum:
        raise ValueError(f"{field} must be a non-empty bounded string")
    if any(ord(char) < 33 or ord(char) > 126 for char in value):
        raise ValueError(f"{field} must contain printable ASCII without spaces")
    if pattern and not re.fullmatch(pattern, value):
        raise ValueError(f"{field} has an invalid format")
    return value


def _hash_material(record: dict[str, Any]) -> dict[str, Any]:
    return {key: record[key] for key in (
        "sequence", "event_id", "schema_version", "occurred_at",
        "actor_kind", "actor_principal_id", "actor_id", "issuer", "audience",
        "tenant_scope", "tenant_id", "resource_kind", "resource_id", "action",
        "decision", "reason_code", "request_id", "correlation_id",
        "route_template", "http_method", "policy_version", "details_json", "prev_hash",
    )}


class AuthorizationAuditStore:
    """Append-only authorization decision ledger on the canonical identity DB."""

    def __init__(self, connection_factory):
        if not callable(connection_factory):
            raise ValueError("A canonical identity database connection factory is required")
        self.connection_factory = connection_factory
        with closing(self._connect()) as db:
            self.verify_chain(db)

    def _connect(self) -> sqlite3.Connection:
        db = self.connection_factory()
        if not isinstance(db, sqlite3.Connection):
            raise AuthorizationAuditUnavailable("Identity connection factory returned no SQLite connection")
        db.row_factory = sqlite3.Row
        try:
            if db.in_transaction:
                raise AuthorizationAuditUnavailable("Identity connection unexpectedly has an open transaction")
            db.execute("PRAGMA foreign_keys=ON")
            if db.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise AuthorizationAuditUnavailable("SQLite foreign-key enforcement is unavailable")
            validate_authorization_audit_schema(db)
            return db
        except Exception as exc:
            db.close()
            if isinstance(exc, AuthorizationAuditUnavailable):
                raise
            raise AuthorizationAuditUnavailable("Canonical authorization-audit schema is unavailable") from exc

    @staticmethod
    def _row_dict(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["details"] = json.loads(item.pop("details_json"))
        return item

    def verify_chain(self, db: sqlite3.Connection | None = None) -> str:
        """Verify the complete global chain and return its current terminal hash."""
        if db is None:
            with closing(self._connect()) as connection:
                return self.verify_chain(connection)
        previous = _ZERO_HASH
        expected_sequence = 1
        for row in db.execute("SELECT * FROM authorization_audit_events ORDER BY sequence"):
            record = dict(row)
            if record["sequence"] != expected_sequence or record["prev_hash"] != previous:
                raise AuthorizationAuditUnavailable("Authorization-audit sequence or previous hash is invalid")
            digest = hashlib.sha256(_canonical(_hash_material(record)).encode("ascii")).hexdigest()
            if not hmac.compare_digest(digest, record["event_hash"]):
                raise AuthorizationAuditUnavailable("Authorization-audit hash chain is invalid")
            previous = digest
            expected_sequence += 1
        return previous

    def append_decision(
        self, *,
        actor_kind: str,
        tenant_scope: str,
        resource_kind: str,
        action: str,
        decision: str,
        reason_code: str,
        route_template: str,
        http_method: str,
        policy_version: str,
        actor_principal_id: str | None = None,
        actor_id: str | None = None,
        issuer: str | None = None,
        audience: str | None = None,
        tenant_id: str | None = None,
        resource_id: str | None = None,
        request_id: str | None = None,
        correlation_id: str | None = None,
        occurred_at: int | None = None,
        details: dict[str, Any] | None = None,
        connection: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Append one server-authorized decision with no client-controlled extras."""
        if actor_kind not in _ACTOR_KINDS:
            raise ValueError("invalid audit actor kind")
        if tenant_scope not in _TENANT_SCOPES:
            raise ValueError("invalid audit tenant scope")
        if decision not in _DECISIONS:
            raise ValueError("invalid audit decision")
        if http_method not in _METHODS:
            raise ValueError("invalid audit HTTP method")
        if actor_kind == "principal":
            actor_principal_id = _uuid(actor_principal_id, "actor_principal_id")
            if actor_id is not None:
                raise ValueError("principal audit actors cannot include actor_id")
        elif actor_kind in {"worker", "service"}:
            actor_id = _safe_text(actor_id, "actor_id", 255, r"[A-Za-z0-9_.:@/-]+")
            if actor_principal_id is not None:
                raise ValueError("non-principal audit actors cannot include actor_principal_id")
        elif actor_principal_id is not None or actor_id is not None:
            raise ValueError("anonymous audit actors cannot identify a principal or worker")
        if tenant_scope == "tenant":
            tenant_id = _uuid(tenant_id, "tenant_id")
        elif tenant_id is not None:
            raise ValueError("platform/unresolved audit scope cannot carry tenant_id")

        if issuer is not None:
            issuer = _safe_text(issuer, "issuer", 2048)
        if audience is not None:
            audience = _safe_text(audience, "audience", 2048)
        resource_kind = _safe_text(resource_kind, "resource_kind", 64, r"[a-z][a-z0-9_.-]*")
        if resource_id is not None:
            resource_id = _safe_text(resource_id, "resource_id", 255, r"[A-Za-z0-9_.:@/-]+")
        action = _safe_text(action, "action", 96, r"[a-z][a-z0-9_.-]*")
        reason_code = _safe_text(reason_code, "reason_code", 96, r"[a-z][a-z0-9_.-]*")
        route_template = _safe_text(
            route_template, "route_template", 240, r"/(?:api|v1)/[A-Za-z0-9_{}./-]+"
        )
        policy_version = _safe_text(policy_version, "policy_version", 64, r"[A-Za-z0-9_.-]+")
        request_id = str(uuid.uuid4()) if request_id is None else _uuid(request_id, "request_id")
        correlation_id = str(uuid.uuid4()) if correlation_id is None else _uuid(correlation_id, "correlation_id")
        occurred_at = int(time.time()) if occurred_at is None else occurred_at
        if isinstance(occurred_at, bool) or not isinstance(occurred_at, int) or occurred_at < 0:
            raise ValueError("occurred_at must be a non-negative integer")
        if details is None:
            details = {}
        if not isinstance(details, dict) or set(details) - _DETAIL_KEYS:
            raise ValueError("audit details contain unsupported fields")
        details = dict(details)
        if "http_status" in details and (
            isinstance(details["http_status"], bool)
            or not isinstance(details["http_status"], int)
            or not 100 <= details["http_status"] <= 599
        ):
            raise ValueError("invalid audit HTTP status")
        if "membership_role" in details and details["membership_role"] not in _ROLES:
            raise ValueError("invalid audit membership role")
        if "resource_owner_verified" in details and not isinstance(details["resource_owner_verified"], bool):
            raise ValueError("invalid audit resource-owner flag")
        if "capability" in details:
            _safe_text(details["capability"], "capability", 96, r"[a-z][a-z0-9_.-]*")
        details_json = _canonical(details)
        event_id = str(uuid.uuid4())

        if connection is not None:
            if not isinstance(connection, sqlite3.Connection) or not connection.in_transaction:
                raise ValueError("a caller-owned SQLite connection inside a transaction is required")
            return self._append_decision_to_connection(
                connection, material_event={
                    "event_id": event_id, "occurred_at": occurred_at,
                    "actor_kind": actor_kind, "actor_principal_id": actor_principal_id,
                    "actor_id": actor_id, "issuer": issuer, "audience": audience,
                    "tenant_scope": tenant_scope, "tenant_id": tenant_id,
                    "resource_kind": resource_kind, "resource_id": resource_id,
                    "action": action, "decision": decision, "reason_code": reason_code,
                    "request_id": request_id, "correlation_id": correlation_id,
                    "route_template": route_template, "http_method": http_method,
                    "policy_version": policy_version, "details_json": details_json,
                    "details": details,
                },
                commit=False,
            )
        with closing(self._connect()) as db:
            return self._append_decision_to_connection(
                db, material_event={
                    "event_id": event_id, "occurred_at": occurred_at,
                    "actor_kind": actor_kind, "actor_principal_id": actor_principal_id,
                    "actor_id": actor_id, "issuer": issuer, "audience": audience,
                    "tenant_scope": tenant_scope, "tenant_id": tenant_id,
                    "resource_kind": resource_kind, "resource_id": resource_id,
                    "action": action, "decision": decision, "reason_code": reason_code,
                    "request_id": request_id, "correlation_id": correlation_id,
                    "route_template": route_template, "http_method": http_method,
                    "policy_version": policy_version, "details_json": details_json,
                    "details": details,
                },
                commit=True,
            )

    def _append_decision_to_connection(self, db, *, material_event, commit):
        """Append to a validated connection; optionally join its caller transaction."""
        if not isinstance(db, sqlite3.Connection):
            raise TypeError("SQLite connection is required")
        if commit:
            try:
                db.execute("BEGIN IMMEDIATE")
            except Exception as exc:
                raise AuthorizationAuditUnavailable("Authorization audit transaction could not start") from exc
        elif not db.in_transaction:
            raise ValueError("caller-owned authorization audit transaction is not active")
        try:
            previous = self.verify_chain(db)
            last = db.execute(
                "SELECT COALESCE(MAX(sequence),0) FROM authorization_audit_events"
            ).fetchone()[0]
            sequence = int(last) + 1
            material = {
                "sequence": sequence, "event_id": material_event["event_id"], "schema_version": 1,
                "occurred_at": material_event["occurred_at"], "actor_kind": material_event["actor_kind"],
                "actor_principal_id": material_event["actor_principal_id"], "actor_id": material_event["actor_id"],
                "issuer": material_event["issuer"], "audience": material_event["audience"],
                "tenant_scope": material_event["tenant_scope"], "tenant_id": material_event["tenant_id"],
                "resource_kind": material_event["resource_kind"], "resource_id": material_event["resource_id"],
                "action": material_event["action"], "decision": material_event["decision"],
                "reason_code": material_event["reason_code"], "request_id": material_event["request_id"],
                "correlation_id": material_event["correlation_id"], "route_template": material_event["route_template"],
                "http_method": material_event["http_method"], "policy_version": material_event["policy_version"],
                "details_json": material_event["details_json"], "prev_hash": previous,
            }
            event_hash = hashlib.sha256(_canonical(material).encode("ascii")).hexdigest()
            names = tuple(material) + ("event_hash",)
            db.execute(
                f"INSERT INTO authorization_audit_events({','.join(names)}) "
                f"VALUES({','.join('?' for _ in names)})",
                tuple(material.values()) + (event_hash,),
            )
            if commit:
                db.commit()
            return {**material, "event_hash": event_hash, "details": material_event["details"]}
        except Exception as exc:
            if commit and db.in_transaction:
                db.rollback()
            if isinstance(exc, (ValueError, TypeError, AuthorizationAuditUnavailable)):
                raise
            raise AuthorizationAuditUnavailable("Authorization decision could not be durably audited") from exc

    def list_for_tenant(
        self, tenant_id: str, *, limit: int = 100, before_sequence: int | None = None
    ) -> list[dict[str, Any]]:
        tenant_id = _uuid(tenant_id, "tenant_id")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        if before_sequence is not None and (
            isinstance(before_sequence, bool) or not isinstance(before_sequence, int)
            or before_sequence < 1
        ):
            raise ValueError("before_sequence must be a positive integer")
        with closing(self._connect()) as db:
            self.verify_chain(db)
            if before_sequence is None:
                rows = db.execute(
                    """SELECT * FROM authorization_audit_events
                       WHERE tenant_scope='tenant' AND tenant_id=?
                       ORDER BY sequence DESC LIMIT ?""",
                    (tenant_id, limit),
                ).fetchall()
            else:
                rows = db.execute(
                    """SELECT * FROM authorization_audit_events
                       WHERE tenant_scope='tenant' AND tenant_id=? AND sequence<?
                       ORDER BY sequence DESC LIMIT ?""",
                    (tenant_id, before_sequence, limit),
                ).fetchall()
            return [self._row_dict(row) for row in rows]
