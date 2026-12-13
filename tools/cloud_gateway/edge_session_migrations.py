"""Explicit, additive schema migration for revocable OIDC edge sessions.

The migration is caller-invoked against an already-existing canonical identity
SQLite database. It never opens a path, creates a database, or runs at startup.
"""
from __future__ import annotations

import hashlib
import sqlite3
from contextlib import closing

from .identity_migrations import configure_identity_connection, validate_identity_schema


class EdgeSessionMigrationError(RuntimeError):
    """The edge-session schema cannot safely be applied or validated."""


MIGRATION_TABLE = "dcp_edge_session_schema_migrations"
LATEST_EDGE_SESSION_SCHEMA_VERSION = 1

_LEDGER_SQL = f"""CREATE TABLE {MIGRATION_TABLE} (
    version INTEGER PRIMARY KEY NOT NULL,
    checksum TEXT NOT NULL,
    applied_at INTEGER NOT NULL
)"""

_TABLE_SQL = """CREATE TABLE dcp_edge_sessions (
    session_hash TEXT PRIMARY KEY NOT NULL,
    issuer TEXT NOT NULL CHECK(length(issuer) BETWEEN 9 AND 2048),
    audience TEXT NOT NULL CHECK(length(audience) BETWEEN 1 AND 2048),
    subject TEXT NOT NULL CHECK(length(subject) BETWEEN 1 AND 255),
    principal_id TEXT NOT NULL REFERENCES identity_principals(principal_id),
    tenant_id TEXT NOT NULL REFERENCES identity_tenants(tenant_id),
    membership_id TEXT NOT NULL REFERENCES identity_memberships(membership_id),
    platform_role TEXT NOT NULL CHECK(platform_role IN ('owner','operator','member')),
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    revoked_at INTEGER,
    CHECK(expires_at > created_at),
    CHECK(revoked_at IS NULL OR revoked_at >= created_at)
)"""
_INDEX_SQL = """CREATE INDEX dcp_edge_sessions_expiry
    ON dcp_edge_sessions(expires_at, revoked_at)"""

_CHECKSUM = hashlib.sha256(
    (_TABLE_SQL + "\\n-- statement boundary --\\n" + _INDEX_SQL).encode("utf-8")
).hexdigest()


def _normalize(statement: str) -> str:
    return " ".join(statement.split()).strip().rstrip(";").casefold()


def validate_edge_session_schema(connection: sqlite3.Connection) -> None:
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned SQLite connection is required")
    validate_identity_schema(connection)
    ledger_row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (MIGRATION_TABLE,),
    ).fetchone()
    if ledger_row is None or _normalize(str(ledger_row[0])) != _normalize(_LEDGER_SQL):
        raise EdgeSessionMigrationError("Edge-session migration ledger is missing or malformed")
    ledger = connection.execute(
        f"SELECT version, checksum FROM {MIGRATION_TABLE} ORDER BY version"
    ).fetchall()
    if [(int(row[0]), str(row[1])) for row in ledger] != [(1, _CHECKSUM)]:
        raise EdgeSessionMigrationError("Edge-session migration version or checksum is unsupported")
    for kind, name, expected in (
        ("table", "dcp_edge_sessions", _TABLE_SQL),
        ("index", "dcp_edge_sessions_expiry", _INDEX_SQL),
    ):
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type=? AND name=?", (kind, name)
        ).fetchone()
        if row is None or _normalize(str(row[0])) != _normalize(expected):
            raise EdgeSessionMigrationError("Edge-session schema differs from its migration contract")
    if connection.execute("PRAGMA foreign_key_check").fetchall():
        raise EdgeSessionMigrationError("Edge-session schema contains foreign-key violations")


def apply_edge_session_migrations(connection: sqlite3.Connection, *, now: int) -> int:
    """Apply schema v1 explicitly to an existing identity DB connection."""
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned SQLite connection is required")
    if isinstance(now, bool) or not isinstance(now, int) or now < 0:
        raise ValueError("Migration timestamp must be a non-negative integer")
    if connection.in_transaction:
        raise EdgeSessionMigrationError("Migration requires a connection outside a transaction")
    configure_identity_connection(connection)
    validate_identity_schema(connection)
    connection.execute("BEGIN IMMEDIATE")
    try:
        objects = {
            (str(row[0]), str(row[1]))
            for row in connection.execute(
                "SELECT type, name FROM sqlite_master WHERE type IN ('table','index')"
            ).fetchall()
        }
        if ("table", MIGRATION_TABLE) in objects:
            validate_edge_session_schema(connection)
            connection.commit()
            return LATEST_EDGE_SESSION_SCHEMA_VERSION
        if any((kind, name) in objects for kind, name in (
            ("table", "dcp_edge_sessions"), ("index", "dcp_edge_sessions_expiry")
        )):
            raise EdgeSessionMigrationError("Unversioned edge-session objects exist; refusing adoption")
        connection.execute(_LEDGER_SQL)
        connection.execute(_TABLE_SQL)
        connection.execute(_INDEX_SQL)
        connection.execute(
            f"INSERT INTO {MIGRATION_TABLE}(version, checksum, applied_at) VALUES(1,?,?)",
            (_CHECKSUM, now),
        )
        validate_edge_session_schema(connection)
        connection.commit()
        return LATEST_EDGE_SESSION_SCHEMA_VERSION
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
