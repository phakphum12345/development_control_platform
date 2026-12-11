"""Durable, revocable sessions for the actual OIDC edge-signer path."""
from __future__ import annotations

import hashlib
import re
import secrets
import sqlite3
from contextlib import closing
from urllib.parse import urlsplit

from .edge_session_migrations import validate_edge_session_schema


class EdgeSessionUnavailable(RuntimeError):
    """The canonical identity or edge-session store cannot be trusted."""


class EdgeSessionStore:
    """Use an existing identity DB; never create files or apply migrations."""

    def __init__(self, connection_factory, environment_id: str, session_ttl: int = 28800):
        if not callable(connection_factory):
            raise ValueError("A caller-owned canonical identity connection factory is required")
        if (not isinstance(environment_id, str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", environment_id)):
            raise ValueError("A stable environment namespace is required")
        if isinstance(session_ttl, bool) or not isinstance(session_ttl, int) or not 300 <= session_ttl <= 43200:
            raise ValueError("Edge session TTL must be 300..43200 seconds")
        self.connection_factory = connection_factory
        self.environment_id = environment_id
        self.session_ttl = session_ttl
        # Fail startup closed if either the existing identity schema or the
        # separately approved edge-session migration is absent or malformed.
        with closing(self._connect()) as db:
            validate_edge_session_schema(db)

    def _connect(self):
        db = self.connection_factory()
        if not isinstance(db, sqlite3.Connection):
            raise EdgeSessionUnavailable("Identity connection factory returned no SQLite connection")
        db.row_factory = sqlite3.Row
        try:
            if db.in_transaction:
                raise EdgeSessionUnavailable("Identity connection unexpectedly has an open transaction")
            db.execute("PRAGMA foreign_keys=ON")
            if db.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise EdgeSessionUnavailable("SQLite foreign-key enforcement is unavailable")
            validate_edge_session_schema(db)
            return db
        except Exception as exc:
            db.close()
            if isinstance(exc, EdgeSessionUnavailable):
                raise
            raise EdgeSessionUnavailable("Canonical identity or edge-session schema validation failed") from exc

    def _digest(self, session_id: str) -> str:
        value = (self.environment_id + "\\0" + session_id).encode("utf-8")
        return hashlib.sha256(value).hexdigest()

    @staticmethod
    def _valid_binding(issuer, audience, subject):
        if not isinstance(issuer, str) or not 9 <= len(issuer) <= 2048 or not issuer.isascii():
            return False
        try:
            parsed = urlsplit(issuer)
            _ = parsed.port
        except ValueError:
            return False
        if (parsed.scheme.lower() != "https" or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment or any(c.isspace() for c in parsed.netloc)):
            return False
        return (
            isinstance(audience, str) and 1 <= len(audience) <= 2048
            and audience.isascii() and all(33 <= ord(c) <= 126 for c in audience)
            and isinstance(subject, str) and 1 <= len(subject) <= 255
            and subject.isascii() and all(32 <= ord(c) <= 126 for c in subject)
        )

    def create_session(self, *, issuer: str, audience: str, subject: str,
                       platform_role: str, principal_id: str, tenant_id: str,
                       membership_id: str, now: int) -> tuple[str, dict]:
        if (not self._valid_binding(issuer, audience, subject)
                or platform_role not in ("owner", "operator", "member")
                or any(not isinstance(value, str) or not value for value in
                       (principal_id, tenant_id, membership_id))
                or isinstance(now, bool) or not isinstance(now, int) or now < 0):
            raise ValueError("Verified OIDC binding and canonical identity are required")
        session_id = secrets.token_urlsafe(32)
        expires_at = now + self.session_ttl
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                membership = db.execute(
                    """SELECT p.status AS principal_status, t.status AS tenant_status,
                              m.status AS membership_status, m.role AS tenant_role
                       FROM identity_principals p
                       JOIN identity_tenants t ON t.tenant_id=?
                       JOIN identity_memberships m ON m.membership_id=?
                       WHERE p.principal_id=? AND p.issuer=? AND p.subject=?
                         AND m.principal_id=p.principal_id AND m.tenant_id=t.tenant_id""",
                    (tenant_id, membership_id, principal_id, issuer, subject),
                ).fetchone()
                if (membership is None or membership["principal_status"] != "active"
                        or membership["tenant_status"] != "active"
                        or membership["membership_status"] != "active"):
                    raise EdgeSessionUnavailable("Canonical principal, tenant or membership is not active")
                db.execute(
                    """INSERT INTO dcp_edge_sessions
                       (session_hash,issuer,audience,subject,principal_id,tenant_id,
                        membership_id,platform_role,created_at,expires_at,revoked_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,NULL)""",
                    (self._digest(session_id), issuer, audience, subject, principal_id,
                     tenant_id, membership_id, platform_role, now, expires_at),
                )
                db.commit()
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise
        return session_id, {
            "issuer": issuer, "audience": audience, "subject": subject,
            "principal_id": principal_id, "tenant_id": tenant_id,
            "membership_id": membership_id, "platform_role": platform_role,
            "tenant_role": membership["tenant_role"], "created_at": now,
            "expires_at": expires_at,
        }

    def get_session(self, session_id: str, issuer: str, audience: str,
                    subject: str, now: int) -> dict | None:
        if (not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", session_id)
                or not self._valid_binding(issuer, audience, subject)
                or isinstance(now, bool) or not isinstance(now, int) or now < 0):
            return None
        with closing(self._connect()) as db:
            row = db.execute(
                """SELECT e.issuer,e.audience,e.subject,e.principal_id,e.tenant_id,
                          e.membership_id,e.platform_role,e.created_at,e.expires_at,
                          m.role AS tenant_role
                   FROM dcp_edge_sessions e
                   JOIN identity_principals p ON p.principal_id=e.principal_id
                   JOIN identity_tenants t ON t.tenant_id=e.tenant_id
                   JOIN identity_memberships m ON m.membership_id=e.membership_id
                   WHERE e.session_hash=? AND e.issuer=? AND e.audience=? AND e.subject=?
                     AND e.revoked_at IS NULL AND e.created_at<=? AND e.expires_at>?
                     AND p.status='active' AND t.status='active' AND m.status='active'
                     AND m.principal_id=e.principal_id AND m.tenant_id=e.tenant_id""",
                (self._digest(session_id), issuer, audience, subject, now, now),
            ).fetchone()
        if row is None:
            return None
        return dict(row)

    def revoke_session(self, session_id: str, *, issuer: str, audience: str, now: int) -> bool:
        if (not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", session_id)
                or not self._valid_binding(issuer, audience, "opaque-subject")
                or isinstance(now, bool) or not isinstance(now, int) or now < 0):
            return False
        with closing(self._connect()) as db:
            result = db.execute(
                """UPDATE dcp_edge_sessions SET revoked_at=?
                   WHERE session_hash=? AND issuer=? AND audience=? AND revoked_at IS NULL""",
                (now, self._digest(session_id), issuer, audience),
            )
        return result.rowcount == 1
