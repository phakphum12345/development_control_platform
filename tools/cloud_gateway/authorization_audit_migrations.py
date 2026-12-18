"""Explicit additive migration for a canonical authorization audit ledger."""
from __future__ import annotations

import hashlib
import sqlite3

from .identity_migrations import configure_identity_connection, validate_identity_schema


class AuthorizationAuditMigrationError(RuntimeError):
    """The authorization-audit schema cannot safely be applied or validated."""


MIGRATION_TABLE = "dcp_authorization_audit_schema_migrations"
LATEST_AUTHORIZATION_AUDIT_SCHEMA_VERSION = 1

_LEDGER_SQL = f"""CREATE TABLE {MIGRATION_TABLE} (
    version INTEGER PRIMARY KEY NOT NULL,
    checksum TEXT NOT NULL,
    applied_at INTEGER NOT NULL
)"""

_TABLE_SQL = """CREATE TABLE authorization_audit_events (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    schema_version INTEGER NOT NULL CHECK(schema_version=1),
    occurred_at INTEGER NOT NULL CHECK(occurred_at>=0),
    actor_kind TEXT NOT NULL CHECK(actor_kind IN ('principal','worker','service','anonymous')),
    actor_principal_id TEXT REFERENCES identity_principals(principal_id),
    actor_id TEXT,
    issuer TEXT,
    audience TEXT,
    tenant_scope TEXT NOT NULL CHECK(tenant_scope IN ('tenant','platform','unresolved')),
    tenant_id TEXT REFERENCES identity_tenants(tenant_id),
    resource_kind TEXT NOT NULL CHECK(length(resource_kind) BETWEEN 1 AND 64),
    resource_id TEXT,
    action TEXT NOT NULL CHECK(length(action) BETWEEN 1 AND 96),
    decision TEXT NOT NULL CHECK(decision IN ('allow','deny','challenge')),
    reason_code TEXT NOT NULL CHECK(length(reason_code) BETWEEN 1 AND 96),
    request_id TEXT NOT NULL,
    correlation_id TEXT NOT NULL,
    route_template TEXT NOT NULL CHECK(length(route_template) BETWEEN 1 AND 240),
    http_method TEXT NOT NULL CHECK(http_method IN ('GET','HEAD','POST','PUT','PATCH','DELETE')),
    policy_version TEXT NOT NULL CHECK(length(policy_version) BETWEEN 1 AND 64),
    details_json TEXT NOT NULL,
    prev_hash TEXT NOT NULL CHECK(length(prev_hash)=64 AND prev_hash NOT GLOB '*[^0-9a-f]*'),
    event_hash TEXT NOT NULL UNIQUE CHECK(length(event_hash)=64 AND event_hash NOT GLOB '*[^0-9a-f]*'),
    CHECK(
        (actor_kind='principal' AND actor_principal_id IS NOT NULL AND actor_id IS NULL)
        OR
        (actor_kind IN ('worker','service') AND actor_principal_id IS NULL AND actor_id IS NOT NULL)
        OR
        (actor_kind='anonymous' AND actor_principal_id IS NULL AND actor_id IS NULL)
    ),
    CHECK(
        (tenant_scope='tenant' AND tenant_id IS NOT NULL)
        OR
        (tenant_scope IN ('platform','unresolved') AND tenant_id IS NULL)
    ),
    CHECK(issuer IS NULL OR length(issuer) BETWEEN 9 AND 2048),
    CHECK(audience IS NULL OR length(audience) BETWEEN 1 AND 2048),
    CHECK(resource_id IS NULL OR length(resource_id) BETWEEN 1 AND 255),
    CHECK(length(request_id)=36 AND length(correlation_id)=36)
)"""

_INDEX_TENANT_SQL = """CREATE INDEX authorization_audit_tenant_sequence
    ON authorization_audit_events(tenant_id, sequence DESC)"""
_INDEX_REQUEST_SQL = """CREATE INDEX authorization_audit_request_id
    ON authorization_audit_events(request_id, sequence)"""
_TRIGGER_UPDATE_SQL = """CREATE TRIGGER authorization_audit_no_update
    BEFORE UPDATE ON authorization_audit_events
    BEGIN SELECT RAISE(ABORT, 'authorization audit events are append-only'); END"""
_TRIGGER_DELETE_SQL = """CREATE TRIGGER authorization_audit_no_delete
    BEFORE DELETE ON authorization_audit_events
    BEGIN SELECT RAISE(ABORT, 'authorization audit events are append-only'); END"""

_MIGRATION_STATEMENTS = (
    _TABLE_SQL, _INDEX_TENANT_SQL, _INDEX_REQUEST_SQL,
    _TRIGGER_UPDATE_SQL, _TRIGGER_DELETE_SQL,
)
_CHECKSUM = hashlib.sha256(
    "\n-- statement boundary --\n".join(_MIGRATION_STATEMENTS).encode("utf-8")
).hexdigest()

_EXPECTED_OBJECTS = {
    ("table", "authorization_audit_events"),
    ("index", "authorization_audit_tenant_sequence"),
    ("index", "authorization_audit_request_id"),
    ("trigger", "authorization_audit_no_update"),
    ("trigger", "authorization_audit_no_delete"),
}


def _normalize(statement: str) -> str:
    return " ".join(statement.split()).strip().rstrip(";").casefold()


def _objects(connection: sqlite3.Connection) -> set[tuple[str, str]]:
    rows = connection.execute(
        "SELECT type,name FROM sqlite_master WHERE type IN ('table','index','trigger')"
    ).fetchall()
    return {(str(row[0]), str(row[1])) for row in rows}


def validate_authorization_audit_schema(connection: sqlite3.Connection) -> None:
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned SQLite connection is required")
    validate_identity_schema(connection)
    ledger_row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (MIGRATION_TABLE,),
    ).fetchone()
    if ledger_row is None or _normalize(str(ledger_row[0])) != _normalize(_LEDGER_SQL):
        raise AuthorizationAuditMigrationError("Authorization-audit migration ledger is missing or malformed")
    ledger = connection.execute(
        f"SELECT version,checksum FROM {MIGRATION_TABLE} ORDER BY version"
    ).fetchall()
    if [(int(row[0]), str(row[1])) for row in ledger] != [(1, _CHECKSUM)]:
        raise AuthorizationAuditMigrationError("Authorization-audit migration version or checksum is unsupported")
    objects = _objects(connection)
    if not _EXPECTED_OBJECTS.issubset(objects):
        raise AuthorizationAuditMigrationError("Authorization-audit schema objects are incomplete")
    for kind, name, expected in (
        ("table", "authorization_audit_events", _TABLE_SQL),
        ("index", "authorization_audit_tenant_sequence", _INDEX_TENANT_SQL),
        ("index", "authorization_audit_request_id", _INDEX_REQUEST_SQL),
        ("trigger", "authorization_audit_no_update", _TRIGGER_UPDATE_SQL),
        ("trigger", "authorization_audit_no_delete", _TRIGGER_DELETE_SQL),
    ):
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type=? AND name=?", (kind, name)
        ).fetchone()
        if row is None or _normalize(str(row[0])) != _normalize(expected):
            raise AuthorizationAuditMigrationError("Authorization-audit schema differs from its migration contract")
    if connection.execute("PRAGMA foreign_key_check").fetchall():
        raise AuthorizationAuditMigrationError("Authorization-audit schema has foreign-key violations")


def apply_authorization_audit_migrations(
    connection: sqlite3.Connection, *, now: int
) -> int:
    """Apply schema v1 explicitly to an already-existing canonical identity DB."""
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned SQLite connection is required")
    if isinstance(now, bool) or not isinstance(now, int) or now < 0:
        raise ValueError("Migration timestamp must be a non-negative integer")
    if connection.in_transaction:
        raise AuthorizationAuditMigrationError("Migration requires a connection outside a transaction")
    configure_identity_connection(connection)
    validate_identity_schema(connection)
    connection.execute("BEGIN IMMEDIATE")
    try:
        objects = _objects(connection)
        if ("table", MIGRATION_TABLE) in objects:
            validate_authorization_audit_schema(connection)
            connection.commit()
            return LATEST_AUTHORIZATION_AUDIT_SCHEMA_VERSION
        if any(item in objects for item in _EXPECTED_OBJECTS):
            raise AuthorizationAuditMigrationError("Unversioned authorization-audit objects exist; refusing adoption")
        connection.execute(_LEDGER_SQL)
        for statement in _MIGRATION_STATEMENTS:
            connection.execute(statement)
        connection.execute(
            f"INSERT INTO {MIGRATION_TABLE}(version,checksum,applied_at) VALUES(1,?,?)",
            (_CHECKSUM, now),
        )
        validate_authorization_audit_schema(connection)
        connection.commit()
        return LATEST_AUTHORIZATION_AUDIT_SCHEMA_VERSION
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
