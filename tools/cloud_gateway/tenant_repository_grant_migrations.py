"""Explicit additive migrations for tenant-to-GitHub repository grants.

The extension is applied only to an existing canonical identity database after
its base identity and authorization-audit schemas have been validated. It is
never applied at Gateway startup.
"""
from __future__ import annotations

import hashlib
import sqlite3

from .authorization_audit_migrations import validate_authorization_audit_schema
from .identity_migrations import configure_identity_connection, validate_identity_schema


class TenantRepositoryGrantMigrationError(RuntimeError):
    """The tenant repository grant schema cannot safely be applied or validated."""


MIGRATION_TABLE = "dcp_tenant_repository_grant_schema_migrations"
LATEST_TENANT_REPOSITORY_GRANT_SCHEMA_VERSION = 2

_LEDGER_SQL = f"""CREATE TABLE {MIGRATION_TABLE} (
    version INTEGER PRIMARY KEY NOT NULL,
    checksum TEXT NOT NULL,
    applied_at INTEGER NOT NULL
)"""

_GRANTS_SQL = """CREATE TABLE tenant_repository_grants (
    grant_id TEXT PRIMARY KEY NOT NULL CHECK(length(grant_id)=36),
    tenant_id TEXT NOT NULL REFERENCES identity_tenants(tenant_id),
    installation_id INTEGER NOT NULL CHECK(installation_id>0),
    repository_id INTEGER NOT NULL CHECK(repository_id>0),
    repository_full_name TEXT NOT NULL CHECK(length(repository_full_name) BETWEEN 3 AND 201),
    actions_json TEXT NOT NULL CHECK(length(actions_json) BETWEEN 2 AND 2048),
    status TEXT NOT NULL CHECK(status IN ('active','revoked')),
    grant_version INTEGER NOT NULL CHECK(grant_version>0),
    granted_by_principal_id TEXT NOT NULL REFERENCES identity_principals(principal_id),
    created_at INTEGER NOT NULL CHECK(created_at>=0),
    expires_at INTEGER CHECK(expires_at IS NULL OR expires_at>created_at),
    revoked_at INTEGER CHECK(revoked_at IS NULL OR revoked_at>=created_at),
    revoked_by_principal_id TEXT REFERENCES identity_principals(principal_id),
    revocation_reason TEXT,
    CHECK(
        (status='active' AND revoked_at IS NULL AND revoked_by_principal_id IS NULL
            AND revocation_reason IS NULL)
        OR
        (status='revoked' AND revoked_at IS NOT NULL AND revoked_by_principal_id IS NOT NULL)
    )
)"""

_ACTIVE_GRANT_INDEX_SQL = """CREATE UNIQUE INDEX tenant_repository_grants_active_identity
    ON tenant_repository_grants(tenant_id, installation_id, repository_id)
    WHERE status='active'"""

_TENANT_GRANT_INDEX_SQL = """CREATE INDEX tenant_repository_grants_tenant_status
    ON tenant_repository_grants(tenant_id, status, created_at DESC)"""

_RESERVATIONS_SQL = """CREATE TABLE tenant_repository_grant_reservations (
    reservation_id TEXT PRIMARY KEY NOT NULL CHECK(length(reservation_id)=36),
    grant_id TEXT NOT NULL REFERENCES tenant_repository_grants(grant_id),
    tenant_id TEXT NOT NULL REFERENCES identity_tenants(tenant_id),
    installation_id INTEGER NOT NULL CHECK(installation_id>0),
    repository_id INTEGER NOT NULL CHECK(repository_id>0),
    action TEXT NOT NULL CHECK(length(action) BETWEEN 1 AND 96),
    grant_version INTEGER NOT NULL CHECK(grant_version>0),
    created_at INTEGER NOT NULL CHECK(created_at>=0),
    expires_at INTEGER NOT NULL CHECK(expires_at>created_at),
    status TEXT NOT NULL CHECK(status IN ('reserved','completed','released')),
    finished_at INTEGER CHECK(finished_at IS NULL OR finished_at>=created_at)
)"""

_RESERVATIONS_V2_SQL = """CREATE TABLE tenant_repository_grant_reservations (
    reservation_id TEXT PRIMARY KEY NOT NULL CHECK(length(reservation_id)=36),
    grant_id TEXT NOT NULL REFERENCES tenant_repository_grants(grant_id),
    tenant_id TEXT NOT NULL REFERENCES identity_tenants(tenant_id),
    installation_id INTEGER NOT NULL CHECK(installation_id>0),
    repository_id INTEGER NOT NULL CHECK(repository_id>0),
    action TEXT NOT NULL CHECK(length(action) BETWEEN 1 AND 96),
    grant_version INTEGER NOT NULL CHECK(grant_version>0),
    created_at INTEGER NOT NULL CHECK(created_at>=0),
    expires_at INTEGER NOT NULL CHECK(expires_at>created_at),
    status TEXT NOT NULL CHECK(status IN ('reserved','completed','released')),
    finished_at INTEGER CHECK(finished_at IS NULL OR finished_at>=created_at),
    reserved_by_principal_id TEXT REFERENCES identity_principals(principal_id),
    reserved_issuer TEXT,
    reserved_audience TEXT
)"""

_ACTIVE_RESERVATION_INDEX_SQL = """CREATE INDEX tenant_repository_grant_reservations_active
    ON tenant_repository_grant_reservations(grant_id, status, expires_at)"""

_MIGRATION_V1_STATEMENTS = (
    _GRANTS_SQL,
    _ACTIVE_GRANT_INDEX_SQL,
    _TENANT_GRANT_INDEX_SQL,
    _RESERVATIONS_SQL,
    _ACTIVE_RESERVATION_INDEX_SQL,
)
_CHECKSUM_V1 = hashlib.sha256(
    "\\n-- statement boundary --\\n".join(_MIGRATION_V1_STATEMENTS).encode("utf-8")
).hexdigest()

_MIGRATION_V2_STATEMENTS = (
    "ALTER TABLE tenant_repository_grant_reservations ADD COLUMN reserved_by_principal_id TEXT REFERENCES identity_principals(principal_id)",
    "ALTER TABLE tenant_repository_grant_reservations ADD COLUMN reserved_issuer TEXT",
    "ALTER TABLE tenant_repository_grant_reservations ADD COLUMN reserved_audience TEXT",
)
_CHECKSUM_V2 = hashlib.sha256(
    "\\n-- statement boundary --\\n".join(_MIGRATION_V2_STATEMENTS).encode("utf-8")
).hexdigest()

_EXPECTED_OBJECTS = {
    ("table", "tenant_repository_grants"),
    ("index", "tenant_repository_grants_active_identity"),
    ("index", "tenant_repository_grants_tenant_status"),
    ("table", "tenant_repository_grant_reservations"),
    ("index", "tenant_repository_grant_reservations_active"),
}


def _normalize(statement: str) -> str:
    return " ".join(statement.split()).strip().rstrip(";").casefold()


def _objects(connection: sqlite3.Connection) -> set[tuple[str, str]]:
    rows = connection.execute(
        "SELECT type,name FROM sqlite_master WHERE type IN ('table','index','trigger')"
    ).fetchall()
    return {(str(row[0]), str(row[1])) for row in rows}


def validate_tenant_repository_grant_schema(
    connection: sqlite3.Connection, *, require_latest: bool = True
) -> int:
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned SQLite connection is required")
    try:
        validate_identity_schema(connection)
        validate_authorization_audit_schema(connection)
    except (RuntimeError, ValueError, sqlite3.DatabaseError) as exc:
        raise TenantRepositoryGrantMigrationError(
            "Canonical identity and authorization-audit schemas are required"
        ) from exc

    ledger_row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (MIGRATION_TABLE,),
    ).fetchone()
    if ledger_row is None or _normalize(str(ledger_row[0])) != _normalize(_LEDGER_SQL):
        raise TenantRepositoryGrantMigrationError(
            "Tenant repository grant migration ledger is missing or malformed"
        )
    ledger = connection.execute(
        f"SELECT version,checksum FROM {MIGRATION_TABLE} ORDER BY version"
    ).fetchall()
    applied = [(int(row[0]), str(row[1])) for row in ledger]
    if applied == [(1, _CHECKSUM_V1)]:
        version = 1
        reservation_contract = _RESERVATIONS_SQL
    elif applied == [(1, _CHECKSUM_V1), (2, _CHECKSUM_V2)]:
        version = 2
        reservation_contract = _RESERVATIONS_V2_SQL
    else:
        raise TenantRepositoryGrantMigrationError(
            "Tenant repository grant migration version or checksum is unsupported"
        )
    if require_latest and version != LATEST_TENANT_REPOSITORY_GRANT_SCHEMA_VERSION:
        raise TenantRepositoryGrantMigrationError(
            "Tenant repository grant schema requires the latest explicit migration"
        )

    objects = _objects(connection)
    if not _EXPECTED_OBJECTS.issubset(objects):
        raise TenantRepositoryGrantMigrationError(
            "Tenant repository grant schema objects are incomplete"
        )
    for kind, name, expected in (
        ("table", "tenant_repository_grants", _GRANTS_SQL),
        ("index", "tenant_repository_grants_active_identity", _ACTIVE_GRANT_INDEX_SQL),
        ("index", "tenant_repository_grants_tenant_status", _TENANT_GRANT_INDEX_SQL),
        ("table", "tenant_repository_grant_reservations", reservation_contract),
        ("index", "tenant_repository_grant_reservations_active", _ACTIVE_RESERVATION_INDEX_SQL),
    ):
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type=? AND name=?", (kind, name)
        ).fetchone()
        if row is None or _normalize(str(row[0])) != _normalize(expected):
            raise TenantRepositoryGrantMigrationError(
                "Tenant repository grant schema differs from its migration contract"
            )
    if connection.execute("PRAGMA foreign_key_check").fetchall():
        raise TenantRepositoryGrantMigrationError(
            "Tenant repository grant schema has foreign-key violations"
        )
    return version


def apply_tenant_repository_grant_migrations(
    connection: sqlite3.Connection, *, now: int
) -> int:
    """Apply or upgrade the grant extension explicitly to an existing identity DB."""
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned SQLite connection is required")
    if isinstance(now, bool) or not isinstance(now, int) or now < 0:
        raise ValueError("Migration timestamp must be a non-negative integer")
    if connection.in_transaction:
        raise TenantRepositoryGrantMigrationError(
            "Migration requires a connection outside a transaction"
        )
    configure_identity_connection(connection)
    validate_identity_schema(connection)
    validate_authorization_audit_schema(connection)
    connection.execute("BEGIN IMMEDIATE")
    try:
        objects = _objects(connection)
        if ("table", MIGRATION_TABLE) not in objects:
            if any(item in objects for item in _EXPECTED_OBJECTS):
                raise TenantRepositoryGrantMigrationError(
                    "Unversioned tenant repository grant objects exist; refusing adoption"
                )
            connection.execute(_LEDGER_SQL)
            for statement in _MIGRATION_V1_STATEMENTS:
                connection.execute(statement)
            connection.execute(
                f"INSERT INTO {MIGRATION_TABLE}(version,checksum,applied_at) VALUES(1,?,?)",
                (_CHECKSUM_V1, now),
            )
            version = 1
        else:
            version = validate_tenant_repository_grant_schema(
                connection, require_latest=False
            )

        if version == 1:
            for statement in _MIGRATION_V2_STATEMENTS:
                connection.execute(statement)
            connection.execute(
                f"INSERT INTO {MIGRATION_TABLE}(version,checksum,applied_at) VALUES(2,?,?)",
                (_CHECKSUM_V2, now),
            )
        elif version != 2:
            raise TenantRepositoryGrantMigrationError(
                "Tenant repository grant schema version is unsupported"
            )

        validate_tenant_repository_grant_schema(connection)
        connection.commit()
        return LATEST_TENANT_REPOSITORY_GRANT_SCHEMA_VERSION
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
