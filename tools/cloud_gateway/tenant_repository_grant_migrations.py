"""Explicit additive migration for tenant-to-GitHub-repository grants."""
from __future__ import annotations

import hashlib
import sqlite3

from .identity_migrations import configure_identity_connection, validate_identity_schema


class TenantRepositoryGrantMigrationError(RuntimeError):
    """The tenant-repository grant schema cannot safely be applied or validated."""


MIGRATION_TABLE = "dcp_tenant_repository_grant_schema_migrations"
LATEST_TENANT_REPOSITORY_GRANT_SCHEMA_VERSION = 1

_LEDGER_SQL = f"""CREATE TABLE {MIGRATION_TABLE} (
    version INTEGER PRIMARY KEY NOT NULL,
    checksum TEXT NOT NULL,
    applied_at INTEGER NOT NULL
)"""

_TABLE_SQL = """CREATE TABLE tenant_repository_grant_events (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    grant_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL REFERENCES identity_tenants(tenant_id),
    repository TEXT NOT NULL CHECK(length(repository) BETWEEN 3 AND 201),
    installation_id INTEGER NOT NULL CHECK(installation_id > 0),
    action TEXT NOT NULL CHECK(action IN ('grant','revoke')),
    actor_principal_id TEXT NOT NULL REFERENCES identity_principals(principal_id),
    occurred_at INTEGER NOT NULL CHECK(occurred_at >= 0),
    prev_hash TEXT NOT NULL CHECK(length(prev_hash)=64 AND prev_hash NOT GLOB '*[^0-9a-f]*'),
    event_hash TEXT NOT NULL UNIQUE CHECK(length(event_hash)=64 AND event_hash NOT GLOB '*[^0-9a-f]*'),
    CHECK(repository = lower(repository)),
    CHECK(grant_id GLOB '????????-????-????-????-????????????'),
    CHECK(event_id GLOB '????????-????-????-????-????????????')
)"""

_INDEX_TENANT_SQL = """CREATE INDEX tenant_repository_grant_tenant_lookup
    ON tenant_repository_grant_events(tenant_id, repository, installation_id, sequence DESC)"""
_INDEX_GRANT_SQL = """CREATE INDEX tenant_repository_grant_id_lookup
    ON tenant_repository_grant_events(grant_id, action)"""
_TRIGGER_UPDATE_SQL = """CREATE TRIGGER tenant_repository_grant_no_update
    BEFORE UPDATE ON tenant_repository_grant_events
    BEGIN SELECT RAISE(ABORT, 'tenant repository grant events are append-only'); END"""
_TRIGGER_DELETE_SQL = """CREATE TRIGGER tenant_repository_grant_no_delete
    BEFORE DELETE ON tenant_repository_grant_events
    BEGIN SELECT RAISE(ABORT, 'tenant repository grant events are append-only'); END"""

_MIGRATION_STATEMENTS = (
    _TABLE_SQL, _INDEX_TENANT_SQL, _INDEX_GRANT_SQL,
    _TRIGGER_UPDATE_SQL, _TRIGGER_DELETE_SQL,
)
_CHECKSUM = hashlib.sha256(
    "\n-- statement boundary --\n".join(_MIGRATION_STATEMENTS).encode("utf-8")
).hexdigest()

_EXPECTED_OBJECTS = {
    ("table", "tenant_repository_grant_events"),
    ("index", "tenant_repository_grant_tenant_lookup"),
    ("index", "tenant_repository_grant_id_lookup"),
    ("trigger", "tenant_repository_grant_no_update"),
    ("trigger", "tenant_repository_grant_no_delete"),
}


def _normalize(statement: str) -> str:
    return " ".join(statement.split()).strip().rstrip(";").casefold()


def _objects(connection: sqlite3.Connection) -> set[tuple[str, str]]:
    rows = connection.execute(
        "SELECT type,name FROM sqlite_master WHERE type IN ('table','index','trigger')"
    ).fetchall()
    return {(str(row[0]), str(row[1])) for row in rows}


def validate_tenant_repository_grant_schema(connection: sqlite3.Connection) -> None:
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned SQLite connection is required")
    validate_identity_schema(connection)
    ledger_row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (MIGRATION_TABLE,),
    ).fetchone()
    if ledger_row is None or _normalize(str(ledger_row[0])) != _normalize(_LEDGER_SQL):
        raise TenantRepositoryGrantMigrationError("Tenant repository grant migration ledger is missing or malformed")
    ledger = connection.execute(
        f"SELECT version,checksum FROM {MIGRATION_TABLE} ORDER BY version"
    ).fetchall()
    if [(int(row[0]), str(row[1])) for row in ledger] != [(1, _CHECKSUM)]:
        raise TenantRepositoryGrantMigrationError("Tenant repository grant migration version or checksum is unsupported")
    objects = _objects(connection)
    if not _EXPECTED_OBJECTS.issubset(objects):
        raise TenantRepositoryGrantMigrationError("Tenant repository grant schema objects are incomplete")
    for kind, name, expected in (
        ("table", "tenant_repository_grant_events", _TABLE_SQL),
        ("index", "tenant_repository_grant_tenant_lookup", _INDEX_TENANT_SQL),
        ("index", "tenant_repository_grant_id_lookup", _INDEX_GRANT_SQL),
        ("trigger", "tenant_repository_grant_no_update", _TRIGGER_UPDATE_SQL),
        ("trigger", "tenant_repository_grant_no_delete", _TRIGGER_DELETE_SQL),
    ):
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type=? AND name=?", (kind, name)
        ).fetchone()
        if row is None or _normalize(str(row[0])) != _normalize(expected):
            raise TenantRepositoryGrantMigrationError("Tenant repository grant schema differs from its migration contract")
    if connection.execute("PRAGMA foreign_key_check").fetchall():
        raise TenantRepositoryGrantMigrationError("Tenant repository grant schema has foreign-key violations")


def apply_tenant_repository_grant_migrations(
    connection: sqlite3.Connection, *, now: int
) -> int:
    """Apply schema v1 explicitly to an existing canonical identity DB connection."""
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned SQLite connection is required")
    if isinstance(now, bool) or not isinstance(now, int) or now < 0:
        raise ValueError("Migration timestamp must be a non-negative integer")
    if connection.in_transaction:
        raise TenantRepositoryGrantMigrationError("Migration requires a connection outside a transaction")
    configure_identity_connection(connection)
    validate_identity_schema(connection)
    connection.execute("BEGIN IMMEDIATE")
    try:
        objects = _objects(connection)
        if ("table", MIGRATION_TABLE) in objects:
            validate_tenant_repository_grant_schema(connection)
            connection.commit()
            return LATEST_TENANT_REPOSITORY_GRANT_SCHEMA_VERSION
        if any(item in objects for item in _EXPECTED_OBJECTS):
            raise TenantRepositoryGrantMigrationError("Unversioned tenant repository grant objects exist; refusing adoption")
        connection.execute(_LEDGER_SQL)
        for statement in _MIGRATION_STATEMENTS:
            connection.execute(statement)
        connection.execute(
            f"INSERT INTO {MIGRATION_TABLE}(version,checksum,applied_at) VALUES(1,?,?)",
            (_CHECKSUM, now),
        )
        validate_tenant_repository_grant_schema(connection)
        connection.commit()
        return LATEST_TENANT_REPOSITORY_GRANT_SCHEMA_VERSION
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
