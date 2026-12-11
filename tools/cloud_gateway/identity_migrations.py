"""Explicit, additive identity-schema migrations for disposable/test databases.

This module is intentionally NOT wired into Gateway startup. A caller must
select and pass a database connection explicitly after the separate
target-host backup and migration approval gates have been satisfied.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3


class IdentityMigrationError(RuntimeError):
    """A migration cannot safely proceed from the observed database state."""


MIGRATION_TABLE = "dcp_identity_schema_migrations"
LATEST_IDENTITY_SCHEMA_VERSION = 1

_LEDGER_STATEMENT = f"""CREATE TABLE {MIGRATION_TABLE} (
    version INTEGER PRIMARY KEY NOT NULL,
    checksum TEXT NOT NULL,
    applied_at INTEGER NOT NULL
)"""

_MIGRATION_001_STATEMENTS = (
    """CREATE TABLE identity_principals (
        principal_id TEXT PRIMARY KEY NOT NULL,
        issuer TEXT NOT NULL CHECK(length(issuer) BETWEEN 9 AND 2048)
            CHECK(lower(substr(issuer, 1, 8)) = 'https://')
            CHECK(length(CAST(issuer AS BLOB)) = length(issuer))
            CHECK(issuer NOT GLOB '*[^!-~]*'),
        subject TEXT NOT NULL CHECK(length(subject) BETWEEN 1 AND 255)
            CHECK(length(CAST(subject AS BLOB)) = length(subject))
            CHECK(subject NOT GLOB '*[^ -~]*'),
        status TEXT NOT NULL CHECK(status IN ('active','disabled','quarantined')),
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL,
        UNIQUE(issuer, subject)
    )""",
    """CREATE TABLE identity_tenants (
        tenant_id TEXT PRIMARY KEY NOT NULL,
        tenant_type TEXT NOT NULL CHECK(tenant_type IN ('personal','organization')),
        display_name TEXT NOT NULL CHECK(length(display_name) BETWEEN 1 AND 120),
        status TEXT NOT NULL CHECK(status IN ('active','suspended','archived')),
        personal_owner_principal_id TEXT REFERENCES identity_principals(principal_id),
        created_at INTEGER NOT NULL,
        CHECK(
            (tenant_type='personal' AND personal_owner_principal_id IS NOT NULL)
            OR
            (tenant_type='organization' AND personal_owner_principal_id IS NULL)
        )
    )""",
    """CREATE UNIQUE INDEX identity_one_personal_tenant_per_principal
        ON identity_tenants(personal_owner_principal_id)
        WHERE tenant_type='personal'""",
    """CREATE TABLE identity_memberships (
        membership_id TEXT PRIMARY KEY NOT NULL,
        tenant_id TEXT NOT NULL REFERENCES identity_tenants(tenant_id),
        principal_id TEXT NOT NULL REFERENCES identity_principals(principal_id),
        role TEXT NOT NULL CHECK(role IN
            ('member','viewer','contributor','maintainer','tenant_admin')),
        status TEXT NOT NULL CHECK(status IN ('invited','active','revoked')),
        granted_by_principal_id TEXT REFERENCES identity_principals(principal_id),
        created_at INTEGER NOT NULL,
        revoked_at INTEGER,
        UNIQUE(tenant_id, principal_id),
        CHECK((status='revoked' AND revoked_at IS NOT NULL)
              OR (status<>'revoked' AND revoked_at IS NULL))
    )""",
    """CREATE INDEX identity_memberships_principal_status
        ON identity_memberships(principal_id, status, tenant_id)""",
    """CREATE TABLE identity_legacy_quarantine (
        source_store TEXT NOT NULL CHECK(length(source_store) BETWEEN 1 AND 255),
        resource_type TEXT NOT NULL CHECK(length(resource_type) BETWEEN 1 AND 128),
        legacy_id TEXT NOT NULL CHECK(length(legacy_id) BETWEEN 1 AND 512),
        classification TEXT NOT NULL CHECK(classification IN
            ('legacy_unassigned','conflict','unsupported_store')),
        reviewed_at INTEGER,
        PRIMARY KEY(source_store, resource_type, legacy_id)
    )""",
    """CREATE TABLE identity_audit_events (
        event_id TEXT PRIMARY KEY NOT NULL,
        actor_principal_id TEXT NOT NULL REFERENCES identity_principals(principal_id),
        tenant_id TEXT NOT NULL REFERENCES identity_tenants(tenant_id),
        action TEXT NOT NULL CHECK(action='personal_tenant.provisioned'),
        decision TEXT NOT NULL CHECK(decision='allow'),
        correlation_id TEXT NOT NULL UNIQUE,
        created_at INTEGER NOT NULL
    )""",
    """CREATE TRIGGER identity_audit_events_no_update
        BEFORE UPDATE ON identity_audit_events
        BEGIN SELECT RAISE(ABORT, 'identity audit events are append-only'); END""",
    """CREATE TRIGGER identity_audit_events_no_delete
        BEFORE DELETE ON identity_audit_events
        BEGIN SELECT RAISE(ABORT, 'identity audit events are append-only'); END""",
)

_MIGRATION_001_CHECKSUM = hashlib.sha256(
    "\n-- statement boundary --\n".join(_MIGRATION_001_STATEMENTS).encode("utf-8")
).hexdigest()

_EXPECTED_TABLES = {
    "identity_principals",
    "identity_tenants",
    "identity_memberships",
    "identity_legacy_quarantine",
    "identity_audit_events",
}
_EXPECTED_INDEXES = {
    "identity_one_personal_tenant_per_principal",
    "identity_memberships_principal_status",
}
_EXPECTED_TRIGGERS = {
    "identity_audit_events_no_update",
    "identity_audit_events_no_delete",
}
def _normalize_sql(statement: str) -> str:
    normalized = re.sub(r"\s+", " ", statement).strip().rstrip(";").casefold()
    return re.sub(r"\s*([(),])\s*", r"\1", normalized)


def _objects(connection: sqlite3.Connection) -> set[tuple[str, str]]:
    rows = connection.execute(
        "SELECT type, name FROM sqlite_master WHERE type IN ('table','index','trigger')"
    ).fetchall()
    return {(str(row[0]), str(row[1])) for row in rows}


def _validate_ledger(connection: sqlite3.Connection) -> list[tuple[int, str]]:
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (MIGRATION_TABLE,),
    ).fetchone()
    if row is None or _normalize_sql(str(row[0])) != _normalize_sql(_LEDGER_STATEMENT):
        raise IdentityMigrationError("Identity migration ledger schema is unknown")
    rows = connection.execute(
        f"SELECT version, checksum FROM {MIGRATION_TABLE} ORDER BY version"
    ).fetchall()
    return [(int(row[0]), str(row[1])) for row in rows]


def _validate_applied_schema(connection: sqlite3.Connection) -> None:
    objects = _objects(connection)
    missing_tables = _EXPECTED_TABLES - {
        name for kind, name in objects if kind == "table"
    }
    missing_indexes = _EXPECTED_INDEXES - {
        name for kind, name in objects if kind == "index"
    }
    missing_triggers = _EXPECTED_TRIGGERS - {
        name for kind, name in objects if kind == "trigger"
    }
    if missing_tables or missing_indexes or missing_triggers:
        raise IdentityMigrationError("Applied identity schema is incomplete")

    for statement in _MIGRATION_001_STATEMENTS:
        tokens = statement.split()
        if tokens[1].upper() == "TRIGGER":
            kind, name = "trigger", tokens[2]
        elif tokens[1].upper() == "UNIQUE":
            kind, name = "index", tokens[3]
        elif tokens[1].upper() == "INDEX":
            kind, name = "index", tokens[2]
        else:
            kind, name = "table", tokens[2]
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type=? AND name=?", (kind, name)
        ).fetchone()
        if row is None or _normalize_sql(str(row[0])) != _normalize_sql(statement):
            raise IdentityMigrationError(
                "Applied identity schema constraints differ from the migration contract"
            )

    violations = connection.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise IdentityMigrationError("Identity schema contains foreign-key violations")


def apply_identity_migrations(
    connection: sqlite3.Connection, *, now: int
) -> int:
    """Apply identity migrations to an explicitly supplied SQLite connection.

    The function does not open a path, discover configured stores, back up data,
    or run automatically at service startup. The caller owns connection selection.
    """
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned sqlite3.Connection is required")
    if isinstance(now, bool) or not isinstance(now, int) or now < 0:
        raise ValueError("Migration timestamp must be a non-negative integer")
    if connection.in_transaction:
        raise IdentityMigrationError("Migration requires a connection outside a transaction")

def configure_identity_connection(connection: sqlite3.Connection) -> sqlite3.Connection:
    """Enable and verify FK enforcement on every identity DB connection.

    SQLite defaults foreign-key enforcement to OFF per connection. Call this
    immediately after opening each connection used to read or write identity
    tables, before beginning a transaction. This helper never opens a path.
    """
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned sqlite3.Connection is required")
    if connection.in_transaction:
        raise IdentityMigrationError(
            "Identity connection must enable foreign keys before a transaction"
        )
    connection.execute("PRAGMA foreign_keys=ON")
    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise IdentityMigrationError("SQLite foreign-key enforcement is unavailable")
    return connection


    configure_identity_connection(connection)

    connection.execute("BEGIN IMMEDIATE")
    try:
        objects = _objects(connection)
        table_names = {name for kind, name in objects if kind == "table"}
        if MIGRATION_TABLE not in table_names:
            collisions = _EXPECTED_TABLES & table_names
            if collisions:
                raise IdentityMigrationError(
                    "Unversioned identity tables already exist; refusing adoption"
                )
            connection.execute(_LEDGER_STATEMENT)

        ledger = _validate_ledger(connection)
        versions = [version for version, _ in ledger]
        if len(versions) != len(set(versions)) or versions != sorted(versions):
            raise IdentityMigrationError("Identity migration ledger ordering is invalid")
        if any(version > LATEST_IDENTITY_SCHEMA_VERSION for version in versions):
            raise IdentityMigrationError("Database identity schema is newer than this code")

        applied = dict(ledger)
        if 1 in applied:
            if applied[1] != _MIGRATION_001_CHECKSUM:
                raise IdentityMigrationError("Identity migration checksum mismatch")
            _validate_applied_schema(connection)
            connection.commit()
            return LATEST_IDENTITY_SCHEMA_VERSION

        existing_identity_tables = _EXPECTED_TABLES & {
            name for kind, name in _objects(connection) if kind == "table"
        }
        if existing_identity_tables:
            raise IdentityMigrationError(
                "Unversioned or partial identity schema exists; refusing to modify it"
            )

        for statement in _MIGRATION_001_STATEMENTS:
            connection.execute(statement)
        connection.execute(
            f"INSERT INTO {MIGRATION_TABLE}(version, checksum, applied_at) VALUES(?,?,?)",
            (1, _MIGRATION_001_CHECKSUM, now),
        )
        _validate_applied_schema(connection)
        connection.commit()
        return LATEST_IDENTITY_SCHEMA_VERSION
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise


def validate_identity_schema(connection: sqlite3.Connection) -> None:
    """Fail closed unless the exact supported identity schema is applied."""
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned sqlite3.Connection is required")
    ledger = _validate_ledger(connection)
    if ledger != [(1, _MIGRATION_001_CHECKSUM)]:
        raise IdentityMigrationError("Identity schema version or checksum is not supported")
    _validate_applied_schema(connection)
