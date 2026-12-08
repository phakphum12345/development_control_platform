"""Trusted OIDC identity resolution and idempotent personal-tenant provisioning.

This module accepts only a verified issuer/subject pair supplied by a trusted
server-side caller. It never accepts client-selected principal, tenant, role,
or platform-authority values and is not wired into Gateway request handling.
"""
from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from urllib.parse import urlsplit

from tools.cloud_gateway.identity_migrations import (
    configure_identity_connection,
    validate_identity_schema,
)


class IdentityResolutionError(RuntimeError):
    """The verified identity cannot safely resolve to an active personal tenant."""


@dataclass(frozen=True)
class IdentityResolution:
    principal_id: str
    tenant_id: str
    membership_id: str
    tenant_role: str
    principal_created: bool
    personal_tenant_created: bool
    membership_created: bool
    correlation_id: str


def _validate_verified_identity(issuer: str, subject: str, now: int) -> None:
    if (
        not isinstance(issuer, str)
        or not 1 <= len(issuer) <= 2048
        or not issuer.isascii()
        or any(ord(char) < 33 or ord(char) > 126 for char in issuer)
    ):
        raise ValueError("Issuer must be a printable-ASCII HTTPS issuer URI without whitespace")
    parsed = urlsplit(issuer)
    try:
        # urlsplit defers invalid-port validation until .port is accessed.
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("Issuer must contain a valid HTTPS authority") from exc
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or any(char.isspace() for char in parsed.netloc)
        or parsed.netloc.endswith(":")
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Issuer must be an absolute HTTPS URI without credentials, query, or fragment")
    if (
        not isinstance(subject, str)
        or not 1 <= len(subject) <= 255
        or any(ord(char) < 32 or ord(char) > 126 for char in subject)
    ):
        raise ValueError("Subject must be a non-empty printable-ASCII opaque string of at most 255 characters")
    if isinstance(now, bool) or not isinstance(now, int) or now < 0:
        raise ValueError("Timestamp must be a non-negative integer")


def resolve_verified_identity(
    connection: sqlite3.Connection, *, issuer: str, subject: str, now: int,
    correlation_id: str | None = None,
) -> IdentityResolution:
    """Resolve a verified OIDC identity and ensure its personal tenant exists.

    The connection must already contain the v1 identity schema. The function
    owns one BEGIN IMMEDIATE transaction and refuses to join an outer
    transaction. Existing invited/revoked memberships are never auto-activated.
    """
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("A caller-owned sqlite3.Connection is required")
    _validate_verified_identity(issuer, subject, now)
    try:
        correlation_id = str(uuid.uuid4()) if correlation_id is None else str(uuid.UUID(correlation_id))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("Correlation ID must be a valid UUID") from exc
    if connection.in_transaction:
        raise IdentityResolutionError("Identity resolution requires a connection outside a transaction")

    try:
        configure_identity_connection(connection)
    except RuntimeError as exc:
        raise IdentityResolutionError("SQLite foreign-key enforcement is unavailable") from exc

    connection.execute("BEGIN IMMEDIATE")
    try:
        try:
            validate_identity_schema(connection)
        except (sqlite3.DatabaseError, RuntimeError, TypeError) as exc:
            raise IdentityResolutionError("Identity schema v1 is not valid or not applied") from exc

        principal = connection.execute(
            "SELECT principal_id, status FROM identity_principals WHERE issuer=? AND subject=?",
            (issuer, subject),
        ).fetchone()
        principal_created = principal is None
        if principal is None:
            principal_id = str(uuid.uuid4())
            connection.execute(
                """INSERT INTO identity_principals
                   (principal_id, issuer, subject, status, created_at, updated_at)
                   VALUES(?,?,?,'active',?,?)""",
                (principal_id, issuer, subject, now, now),
            )
        else:
            principal_id = str(principal[0])
            if principal[1] != "active":
                raise IdentityResolutionError("Principal is disabled or quarantined")

        tenant = connection.execute(
            """SELECT tenant_id, status FROM identity_tenants
               WHERE tenant_type='personal' AND personal_owner_principal_id=?""",
            (principal_id,),
        ).fetchone()
        personal_tenant_created = tenant is None
        if tenant is None:
            tenant_id = str(uuid.uuid4())
            connection.execute(
                """INSERT INTO identity_tenants
                   (tenant_id, tenant_type, display_name, status,
                    personal_owner_principal_id, created_at)
                   VALUES(?,'personal','Personal workspace','active',?,?)""",
                (tenant_id, principal_id, now),
            )
            tenant_status = "active"
        else:
            tenant_id, tenant_status = str(tenant[0]), str(tenant[1])
            if tenant_status != "active":
                raise IdentityResolutionError("Personal tenant is suspended or archived")

        membership = connection.execute(
            """SELECT membership_id, role, status FROM identity_memberships
               WHERE tenant_id=? AND principal_id=?""",
            (tenant_id, principal_id),
        ).fetchone()
        membership_created = membership is None
        if membership is None:
            if not personal_tenant_created:
                raise IdentityResolutionError(
                    "Existing personal tenant has no membership; manual review is required"
                )
            membership_id = str(uuid.uuid4())
            # tenant_admin is scoped only to this principal's own personal tenant;
            # it does not grant platform.owner or platform.operator authority.
            connection.execute(
                """INSERT INTO identity_memberships
                   (membership_id, tenant_id, principal_id, role, status,
                    granted_by_principal_id, created_at, revoked_at)
                   VALUES(?,?,?,'tenant_admin','active',?,?,NULL)""",
                (membership_id, tenant_id, principal_id, principal_id, now),
            )
            tenant_role = "tenant_admin"
        else:
            membership_id, tenant_role, membership_status = (
                str(membership[0]), str(membership[1]), str(membership[2])
            )
            if membership_status != "active":
                raise IdentityResolutionError(
                    "Existing personal membership is invited or revoked; manual review is required"
                )

        if principal_created or personal_tenant_created or membership_created:
            connection.execute(
                """INSERT INTO identity_audit_events
                   (event_id, actor_principal_id, tenant_id, action, decision,
                    correlation_id, created_at)
                   VALUES(?,?,?,'personal_tenant.provisioned','allow',?,?)""",
                (str(uuid.uuid4()), principal_id, tenant_id, correlation_id, now),
            )

        connection.commit()
        return IdentityResolution(
            principal_id=principal_id,
            tenant_id=tenant_id,
            membership_id=membership_id,
            tenant_role=tenant_role,
            principal_created=principal_created,
            personal_tenant_created=personal_tenant_created,
            membership_created=membership_created,
            correlation_id=correlation_id,
        )
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
