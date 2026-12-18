"""Tenant-to-GitHub-repository grants bound to current canonical membership.

A grant is explicit platform-owner authority scoped to one tenant, one private
repository and one GitHub App installation. The GitHub App installation catalog
is an independent required check and never substitutes for the tenant grant.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
import uuid
from contextlib import closing
from typing import Any

from .tenant_repository_grant_migrations import validate_tenant_repository_grant_schema


_REPOSITORY = re.compile(r"^[a-z0-9_.-]{1,100}/[a-z0-9_.-]{1,100}$")
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_TENANT_SUBMIT_ROLES = {"member", "contributor", "maintainer", "tenant_admin"}
_ZERO_HASH = "0" * 64


class TenantRepositoryGrantUnavailable(RuntimeError):
    """The grant store or its schema cannot be trusted."""


class TenantRepositoryGrantConflict(RuntimeError):
    """A grant is duplicated, stale, revoked or otherwise conflicts."""


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _normalize_repository(repository: str) -> str:
    if not isinstance(repository, str) or not re.fullmatch(
        r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", repository
    ):
        raise ValueError("Repository must be an owner/name value")
    return repository.lower()


def _uuid(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _UUID.fullmatch(value):
        raise ValueError(f"{field} must be a canonical UUID")
    try:
        if str(uuid.UUID(value)) != value:
            raise ValueError
    except ValueError:
        raise ValueError(f"{field} must be a canonical UUID") from None
    return value


class TenantRepositoryGrantStore:
    """Append-only tenant/repository/installation grant event store."""

    def __init__(self, connection_factory):
        if not callable(connection_factory):
            raise ValueError("A canonical identity database connection factory is required")
        self.connection_factory = connection_factory
        with closing(self._connect()) as db:
            self.verify_chain(db)

    def _connect(self) -> sqlite3.Connection:
        db = self.connection_factory()
        if not isinstance(db, sqlite3.Connection):
            raise TenantRepositoryGrantUnavailable("Identity connection factory returned no SQLite connection")
        db.row_factory = sqlite3.Row
        try:
            if db.in_transaction:
                raise TenantRepositoryGrantUnavailable("Identity connection unexpectedly has an open transaction")
            db.execute("PRAGMA foreign_keys=ON")
            if db.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise TenantRepositoryGrantUnavailable("SQLite foreign-key enforcement is unavailable")
            validate_tenant_repository_grant_schema(db)
            return db
        except Exception as exc:
            db.close()
            if isinstance(exc, TenantRepositoryGrantUnavailable):
                raise
            raise TenantRepositoryGrantUnavailable("Canonical tenant repository grant schema is unavailable") from exc

    @staticmethod
    def _material(row: dict[str, Any]) -> dict[str, Any]:
        return {key: row[key] for key in (
            "sequence", "event_id", "grant_id", "tenant_id", "repository",
            "installation_id", "action", "actor_principal_id", "occurred_at", "prev_hash",
        )}

    def verify_chain(self, db: sqlite3.Connection | None = None) -> str:
        """Verify all grant and revoke events in the canonical identity DB."""
        if db is None:
            with closing(self._connect()) as connection:
                return self.verify_chain(connection)
        previous = _ZERO_HASH
        expected_sequence = 1
        for row in db.execute(
            "SELECT * FROM tenant_repository_grant_events ORDER BY sequence"
        ):
            item = dict(row)
            if item["sequence"] != expected_sequence or item["prev_hash"] != previous:
                raise TenantRepositoryGrantUnavailable("Tenant repository grant sequence or previous hash is invalid")
            digest = hashlib.sha256(_canonical(self._material(item)).encode("ascii")).hexdigest()
            if not hmac.compare_digest(digest, item["event_hash"]):
                raise TenantRepositoryGrantUnavailable("Tenant repository grant hash chain is invalid")
            previous = digest
            expected_sequence += 1
        return previous

    @staticmethod
    def _validate_actor_and_tenant(
        db: sqlite3.Connection, tenant_id: str, actor_principal_id: str,
        *, allow_suspended_tenant: bool = False,
    ):
        row = db.execute(
            """SELECT p.status AS principal_status,t.status AS tenant_status
               FROM identity_principals p CROSS JOIN identity_tenants t
               WHERE p.principal_id=? AND t.tenant_id=?""",
            (actor_principal_id, tenant_id),
        ).fetchone()
        allowed_tenant_states = {"active", "suspended"} if allow_suspended_tenant else {"active"}
        if (row is None or row["principal_status"] != "active"
                or row["tenant_status"] not in allowed_tenant_states):
            raise TenantRepositoryGrantConflict("Tenant or platform actor is not available")

    def _append_event(
        self, db: sqlite3.Connection, *, grant_id: str, tenant_id: str,
        repository: str, installation_id: int, action: str,
        actor_principal_id: str, occurred_at: int,
    ) -> dict[str, Any]:
        previous = self.verify_chain(db)
        sequence = db.execute(
            "SELECT COALESCE(MAX(sequence),0)+1 FROM tenant_repository_grant_events"
        ).fetchone()[0]
        material = {
            "sequence": int(sequence),
            "event_id": str(uuid.uuid4()),
            "grant_id": grant_id,
            "tenant_id": tenant_id,
            "repository": repository,
            "installation_id": installation_id,
            "action": action,
            "actor_principal_id": actor_principal_id,
            "occurred_at": occurred_at,
            "prev_hash": previous,
        }
        digest = hashlib.sha256(_canonical(material).encode("ascii")).hexdigest()
        db.execute(
            """INSERT INTO tenant_repository_grant_events(
                 sequence,event_id,grant_id,tenant_id,repository,installation_id,
                 action,actor_principal_id,occurred_at,prev_hash,event_hash
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            tuple(material.values()) + (digest,),
        )
        return {**material, "event_hash": digest}

    @staticmethod
    def _active_grant_query():
        return """SELECT g.* FROM tenant_repository_grant_events g
                  WHERE g.action='grant'
                    AND NOT EXISTS (
                      SELECT 1 FROM tenant_repository_grant_events r
                      WHERE r.grant_id=g.grant_id AND r.action='revoke'
                    )"""

    def grant(
        self, *, tenant_id: str, repository: str, installation_id: int,
        actor_principal_id: str, actor_platform_role: str, now: int,
    ) -> dict[str, Any]:
        """Append a grant only for a verified platform Owner session."""
        tenant_id = _uuid(tenant_id, "tenant_id")
        actor_principal_id = _uuid(actor_principal_id, "actor_principal_id")
        repository = _normalize_repository(repository)
        if actor_platform_role != "owner":
            raise TenantRepositoryGrantConflict("Platform Owner role is required")
        if isinstance(installation_id, bool) or not isinstance(installation_id, int) or installation_id < 1:
            raise ValueError("GitHub App installation ID must be positive")
        if isinstance(now, bool) or not isinstance(now, int) or now < 0:
            raise ValueError("Grant timestamp must be a non-negative integer")

        with closing(self._connect()) as db:
            try:
                db.execute("BEGIN IMMEDIATE")
                self.verify_chain(db)
                self._validate_actor_and_tenant(db, tenant_id, actor_principal_id)
                existing = db.execute(
                    self._active_grant_query() + """
                    AND g.tenant_id=? AND g.repository=? AND g.installation_id=?
                    ORDER BY g.sequence DESC LIMIT 1""",
                    (tenant_id, repository, installation_id),
                ).fetchone()
                if existing is not None:
                    raise TenantRepositoryGrantConflict("An active grant already exists")
                event = self._append_event(
                    db, grant_id=str(uuid.uuid4()), tenant_id=tenant_id,
                    repository=repository, installation_id=installation_id,
                    action="grant", actor_principal_id=actor_principal_id,
                    occurred_at=now,
                )
                db.commit()
                return event
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    def revoke(
        self, *, tenant_id: str, grant_id: str, installation_id: int,
        actor_principal_id: str, actor_platform_role: str, now: int,
    ) -> dict[str, Any]:
        """Append a one-way revocation event for an active grant."""
        tenant_id = _uuid(tenant_id, "tenant_id")
        grant_id = _uuid(grant_id, "grant_id")
        actor_principal_id = _uuid(actor_principal_id, "actor_principal_id")
        if actor_platform_role != "owner":
            raise TenantRepositoryGrantConflict("Platform Owner role is required")
        if isinstance(installation_id, bool) or not isinstance(installation_id, int) or installation_id < 1:
            raise ValueError("GitHub App installation ID must be positive")
        if isinstance(now, bool) or not isinstance(now, int) or now < 0:
            raise ValueError("Revocation timestamp must be a non-negative integer")

        with closing(self._connect()) as db:
            try:
                db.execute("BEGIN IMMEDIATE")
                self.verify_chain(db)
                self._validate_actor_and_tenant(
                    db, tenant_id, actor_principal_id, allow_suspended_tenant=True
                )
                active = db.execute(
                    self._active_grant_query() + """
                    AND g.grant_id=? AND g.tenant_id=? AND g.installation_id=? LIMIT 1""",
                    (grant_id, tenant_id, installation_id),
                ).fetchone()
                if active is None:
                    raise TenantRepositoryGrantConflict("Active tenant repository grant was not found")
                event = self._append_event(
                    db, grant_id=grant_id, tenant_id=tenant_id,
                    repository=active["repository"], installation_id=installation_id,
                    action="revoke", actor_principal_id=actor_principal_id,
                    occurred_at=now,
                )
                db.commit()
                return event
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    def is_granted(self, identity: dict[str, Any], repository: str, installation_id: int) -> bool:
        """Re-read current principal, tenant and membership before checking a grant."""
        if not isinstance(identity, dict) or identity.get("identity_version") != 2:
            return False
        try:
            principal_id = _uuid(identity.get("principal_id"), "principal_id")
            tenant_id = _uuid(identity.get("tenant_id"), "tenant_id")
            membership_id = _uuid(identity.get("membership_id"), "membership_id")
            repository = _normalize_repository(repository)
        except ValueError:
            return False
        if (identity.get("role") not in {"owner", "operator", "member"}
                or identity.get("tenant_role") not in _TENANT_SUBMIT_ROLES
                or not isinstance(identity.get("issuer"), str)
                or not isinstance(identity.get("subject"), str)):
            return False
        if isinstance(installation_id, bool) or not isinstance(installation_id, int) or installation_id < 1:
            return False
        with closing(self._connect()) as db:
            self.verify_chain(db)
            membership = db.execute(
                """SELECT p.status AS principal_status,t.status AS tenant_status,
                          m.status AS membership_status,m.role AS membership_role,
                          p.issuer,p.subject,m.tenant_id,m.principal_id
                   FROM identity_principals p
                   JOIN identity_memberships m ON m.principal_id=p.principal_id
                   JOIN identity_tenants t ON t.tenant_id=m.tenant_id
                   WHERE p.principal_id=? AND t.tenant_id=? AND m.membership_id=?""",
                (principal_id, tenant_id, membership_id),
            ).fetchone()
            if (membership is None or membership["principal_status"] != "active"
                    or membership["tenant_status"] != "active"
                    or membership["membership_status"] != "active"
                    or membership["principal_id"] != principal_id
                    or membership["tenant_id"] != tenant_id
                    or membership["issuer"] != identity["issuer"]
                    or membership["subject"] != identity["subject"]
                    or membership["membership_role"] != identity["tenant_role"]):
                return False
            grant = db.execute(
                self._active_grant_query() + """
                AND g.tenant_id=? AND g.repository=? AND g.installation_id=?
                ORDER BY g.sequence DESC LIMIT 1""",
                (tenant_id, repository, installation_id),
            ).fetchone()
            return grant is not None

    def get_active_grant(self, tenant_id: str, grant_id: str) -> dict[str, Any] | None:
        tenant_id = _uuid(tenant_id, "tenant_id")
        grant_id = _uuid(grant_id, "grant_id")
        with closing(self._connect()) as db:
            self.verify_chain(db)
            row = db.execute(
                self._active_grant_query() + """
                AND g.tenant_id=? AND g.grant_id=? LIMIT 1""",
                (tenant_id, grant_id),
            ).fetchone()
            return dict(row) if row is not None else None

    def list_active_for_tenant(
        self, tenant_id: str, *, installation_id: int | None = None, limit: int = 100
    ):
        tenant_id = _uuid(tenant_id, "tenant_id")
        if installation_id is not None and (
            isinstance(installation_id, bool) or not isinstance(installation_id, int)
            or installation_id < 1
        ):
            raise ValueError("GitHub App installation ID must be positive")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        with closing(self._connect()) as db:
            self.verify_chain(db)
            if installation_id is None:
                rows = db.execute(
                    self._active_grant_query() + """
                    AND g.tenant_id=? ORDER BY g.sequence DESC LIMIT ?""",
                    (tenant_id, limit),
                ).fetchall()
            else:
                rows = db.execute(
                    self._active_grant_query() + """
                    AND g.tenant_id=? AND g.installation_id=?
                    ORDER BY g.sequence DESC LIMIT ?""",
                    (tenant_id, installation_id, limit),
                ).fetchall()
            return [{
                "grant_id": row["grant_id"], "tenant_id": row["tenant_id"],
                "repository": row["repository"], "installation_id": row["installation_id"],
                "granted_by_principal_id": row["actor_principal_id"],
                "granted_at": row["occurred_at"],
            } for row in rows]
