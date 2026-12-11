"""Durable, one-time OIDC transactions and revocable server-side sessions."""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
from contextlib import closing
import time
from pathlib import Path
from urllib.parse import urlsplit

from .sqlite_security import prepare_private_sqlite_file
from .oidc_session_migrations import validate_oidc_sessions_schema


class OIDCSessionError(ValueError):
    pass


class OIDCSessionStore:
    def __init__(self, database: str, environment_id: str,
                 session_ttl: int = 43200, transaction_ttl: int = 600):
        if not isinstance(session_ttl, int) or not 300 <= session_ttl <= 86400:
            raise ValueError("OIDC session TTL must be 300..86400 seconds")
        if not isinstance(transaction_ttl, int) or not 60 <= transaction_ttl <= 900:
            raise ValueError("OIDC transaction TTL must be 60..900 seconds")
        if (not isinstance(environment_id, str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", environment_id)):
            raise ValueError("OIDC environment ID must be a unique 1..128 character stable identifier")
        if not isinstance(database, str) or database == ":memory:":
            raise ValueError("OIDC session store requires a durable SQLite file")
        self.environment_id = environment_id
        self.database = database
        self.session_ttl = session_ttl
        self.transaction_ttl = transaction_ttl
        if database != ":memory:":
            prepare_private_sqlite_file(database)
        with closing(self._connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS oidc_transactions (
                    state_hash TEXT PRIMARY KEY,
                    nonce TEXT NOT NULL,
                    code_verifier TEXT NOT NULL,
                    browser_binding_hash TEXT NOT NULL,
                    expires_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS oidc_sessions (
                    session_hash TEXT PRIMARY KEY,
                    issuer TEXT,
                    audience TEXT,
                    subject TEXT NOT NULL,
                    principal_id TEXT,
                    tenant_id TEXT,
                    membership_id TEXT,
                    role TEXT NOT NULL CHECK(role IN ('owner','operator')),
                    csrf_secret TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                );
                CREATE INDEX IF NOT EXISTS oidc_sessions_expiry ON oidc_sessions(expires_at);
            """)

    @staticmethod
    def _valid_issuer(issuer: object) -> bool:
        if not isinstance(issuer, str) or not issuer or issuer != issuer.strip() or len(issuer) > 2048:
            return False
        try:
            parsed = urlsplit(issuer)
            _ = parsed.port
        except ValueError:
            return False
        return (parsed.scheme == "https" and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None
                and not any(char.isspace() for char in parsed.netloc)
                and not parsed.netloc.endswith(":")
                and not parsed.query and not parsed.fragment)

    def _has_current_session_schema(self) -> bool:
        with closing(self._connect()) as db:
            try:
                validate_oidc_sessions_schema(db, require_issuer=True, require_audience=True, require_identity=True)
            except (sqlite3.DatabaseError, RuntimeError, TypeError, ValueError) as exc:
                raise OIDCSessionError("OIDC session schema is invalid; refusing session operation") from exc
        return True

    def _connect(self):
        db = sqlite3.connect(self.database, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @staticmethod
    def _digest(value: str) -> str:
        """Legacy unnamespaced digest retained only for migration/test fixtures."""
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def _namespaced_digest(self, value: str) -> str:
        return hashlib.sha256((self.environment_id + "\\0" + value).encode("utf-8")).hexdigest()

    def save_transaction(self, state: str, nonce: str, code_verifier: str,
                         browser_binding: str, now: int | None = None) -> None:
        if any(not isinstance(v, str) or not v or len(v) > 512
               for v in (state, nonce, code_verifier, browser_binding)):
            raise OIDCSessionError("Invalid OIDC transaction values")
        current = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db:
            db.execute("DELETE FROM oidc_transactions WHERE expires_at <= ?", (current,))
            try:
                db.execute(
                    "INSERT INTO oidc_transactions VALUES(?,?,?,?,?)",
                    (self._namespaced_digest(state), nonce, code_verifier,
                     self._namespaced_digest(browser_binding), current + self.transaction_ttl),
                )
            except sqlite3.IntegrityError as exc:
                raise OIDCSessionError("OIDC state collision") from exc

    def consume_transaction(self, state: str, browser_binding: str,
                            now: int | None = None) -> dict:
        if not isinstance(state, str) or not state or not isinstance(browser_binding, str) or not browser_binding:
            raise OIDCSessionError("OIDC state and browser binding are required")
        current = int(time.time()) if now is None else int(now)
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM oidc_transactions WHERE state_hash=?",
                (self._namespaced_digest(state),),
            ).fetchone()
            # Consume whether valid or not: a state value cannot be retried.
            db.execute("DELETE FROM oidc_transactions WHERE state_hash=?", (self._namespaced_digest(state),))
            db.commit()
        if (row is None or row["expires_at"] <= current
                or row["browser_binding_hash"] != self._namespaced_digest(browser_binding)):
            raise OIDCSessionError("OIDC state is invalid, expired, replayed, or browser binding mismatched")
        return {"nonce": row["nonce"], "code_verifier": row["code_verifier"]}

    def create_session(self, issuer: str, audience: str, subject: str, role: str,
                       principal_id: str | None = None, tenant_id: str | None = None, membership_id: str | None = None,
                       now: int | None = None) -> tuple[str, dict]:
        if (not self._valid_issuer(issuer) or not isinstance(audience, str)
                or not audience or audience != audience.strip() or len(audience) > 512
                or not isinstance(subject, str)
                or not subject or not subject.isascii() or len(subject) > 255
                or role not in ("owner", "operator")
                or any(not isinstance(value, str) or not value for value in
                       (principal_id, tenant_id, membership_id))):
            raise OIDCSessionError("Verified issuer, trusted audience, subject, and authorized role are required")
        self._has_current_session_schema()
        current = int(time.time()) if now is None else int(now)
        session_id = secrets.token_urlsafe(32)
        csrf_secret = secrets.token_urlsafe(32)
        with closing(self._connect()) as db:
            db.execute(
                "INSERT INTO oidc_sessions "
                "(session_hash,issuer,audience,subject,principal_id,tenant_id,membership_id,role,csrf_secret,created_at,expires_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (self._namespaced_digest(session_id), issuer, audience, subject, principal_id, tenant_id, membership_id, role, csrf_secret,
                 current, current + self.session_ttl),
            )
        return session_id, {"issuer": issuer, "audience": audience, "subject": subject,
                             "principal_id": principal_id, "tenant_id": tenant_id,
                             "membership_id": membership_id, "role": role,
                             "csrf_token": csrf_secret, "expires_at": current + self.session_ttl}

    def get_session(self, session_id: str, issuer: str, audience: str,
                    now: int | None = None) -> dict | None:
        if (not isinstance(session_id, str) or not session_id
                or not self._valid_issuer(issuer)
                or not isinstance(audience, str) or not audience or audience != audience.strip()):
            return None
        current = int(time.time()) if now is None else int(now)
        try:
            self._has_current_session_schema()
        except OIDCSessionError:
            return None
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT issuer,audience,subject,principal_id,tenant_id,membership_id,role,csrf_secret,created_at,expires_at FROM oidc_sessions "
                "WHERE session_hash=? AND issuer=? AND audience=? AND revoked_at IS NULL AND expires_at>?",
                (self._namespaced_digest(session_id), issuer, audience, current),
            ).fetchone()
        if row is None:
            return None
        if not all(row[key] for key in ("principal_id", "tenant_id", "membership_id")):
            return None
        return {"issuer": row["issuer"], "audience": row["audience"], "subject": row["subject"],
                "principal_id": row["principal_id"], "tenant_id": row["tenant_id"],
                "membership_id": row["membership_id"], "role": row["role"],
                "csrf_token": row["csrf_secret"], "created_at": row["created_at"],
                "expires_at": row["expires_at"]}

    def rotate_session(self, old_session_id: str, issuer: str, audience: str,
                       now: int | None = None) -> tuple[str, dict]:
        current = int(time.time()) if now is None else int(now)
        if (not isinstance(old_session_id, str) or not old_session_id
                or not self._valid_issuer(issuer)
                or not isinstance(audience, str) or not audience or audience != audience.strip()):
            raise OIDCSessionError("Session is invalid, expired, or issuer/audience mismatch")
        new_id = secrets.token_urlsafe(32)
        csrf_secret = secrets.token_urlsafe(32)
        new_expiry = current + self.session_ttl
        self._has_current_session_schema()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT issuer,audience,subject,principal_id,tenant_id,membership_id,role FROM oidc_sessions WHERE session_hash=? "
                "AND issuer=? AND audience=? AND revoked_at IS NULL AND expires_at>?",
                (self._namespaced_digest(old_session_id), issuer, audience, current),
            ).fetchone()
            if old is None or not all(old[key] for key in ("principal_id", "tenant_id", "membership_id")):
                db.rollback()
                raise OIDCSessionError("Session is invalid, expired, or lacks canonical identity binding")
            db.execute(
                "UPDATE oidc_sessions SET revoked_at=? WHERE session_hash=? AND revoked_at IS NULL",
                (current, self._namespaced_digest(old_session_id)),
            )
            db.execute(
                "INSERT INTO oidc_sessions "
                "(session_hash,issuer,audience,subject,principal_id,tenant_id,membership_id,role,csrf_secret,created_at,expires_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (self._namespaced_digest(new_id), old["issuer"], old["audience"], old["subject"], old["principal_id"], old["tenant_id"], old["membership_id"], old["role"],
                 csrf_secret, current, new_expiry),
            )
            db.commit()
        return new_id, {"issuer": old["issuer"], "audience": old["audience"], "subject": old["subject"],
                        "principal_id": old["principal_id"], "tenant_id": old["tenant_id"],
                        "membership_id": old["membership_id"], "role": old["role"], "csrf_token": csrf_secret,
                        "expires_at": new_expiry}

    def revoke_session(self, session_id: str, issuer: str, audience: str,
                       now: int | None = None) -> bool:
        if (not isinstance(session_id, str) or not session_id
                or not self._valid_issuer(issuer)
                or not isinstance(audience, str) or not audience or audience != audience.strip()):
            return False
        current = int(time.time()) if now is None else int(now)
        try:
            self._has_current_session_schema()
        except OIDCSessionError:
            return False
        with closing(self._connect()) as db:
            result = db.execute(
                "UPDATE oidc_sessions SET revoked_at=? WHERE session_hash=? AND issuer=? AND audience=? AND revoked_at IS NULL",
                (current, self._namespaced_digest(session_id), issuer, audience),
            )
        return result.rowcount == 1

    def csrf_valid(self, session_id: str, issuer: str, audience: str,
                   supplied: str, now: int | None = None) -> bool:
        session = self.get_session(session_id, issuer, audience, now)
        if session is None or not isinstance(supplied, str) or not supplied:
            return False
        import hmac
        return hmac.compare_digest(session["csrf_token"], supplied)
