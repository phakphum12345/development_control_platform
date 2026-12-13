"""Database-backed tenant authorization using freshly resolved OIDC identity.

Production callers must invoke this entrypoint inside the same SQLite
transaction as the protected resource read/write. The caller supplies only
an OIDC issuer/subject pair that was verified by the trusted ingress and a
tenant selector; principal IDs, roles, and membership status are read from
the canonical identity store, never accepted from the request.
"""
from __future__ import annotations

import sqlite3

from tools.cloud_gateway.identity_migrations import (
    IdentityMigrationError,
    validate_identity_schema,
)
from tools.cloud_gateway.tenant_authorization import (
    TenantAuthorizationContext,
    TenantAuthorizationDenied,
    authorize_tenant_action,
)


def authorize_verified_tenant_action(
    connection: sqlite3.Connection,
    *,
    verified_issuer: str,
    verified_subject: str,
    tenant_id: str,
    action: str,
    resource_tenant_id: str,
    resource_owner_principal_id: str | None = None,
    resource_visibility: str = "tenant",
) -> str:
    """Authorize against live identity rows; return the resolved principal ID.

    The connection MUST already be inside the transaction that will contain
    the protected resource operation. This prevents callers from checking a
    membership in one transaction and using the result after a revocation in
    another. This function never starts, commits, or rolls back that transaction.
    """
    if not isinstance(connection, sqlite3.Connection) or not connection.in_transaction:
        raise TenantAuthorizationDenied("not found")
    if (
        not isinstance(verified_issuer, str) or not verified_issuer
        or not isinstance(verified_subject, str) or not verified_subject
        or not isinstance(tenant_id, str) or not tenant_id
    ):
        raise TenantAuthorizationDenied("not found")

    try:
        validate_identity_schema(connection)
        row = connection.execute(
            """SELECT p.principal_id, p.status, t.tenant_id, t.status,
                      m.role, m.status
               FROM identity_principals AS p
               JOIN identity_memberships AS m
                 ON m.principal_id = p.principal_id
               JOIN identity_tenants AS t
                 ON t.tenant_id = m.tenant_id
               WHERE p.issuer = ? AND p.subject = ? AND t.tenant_id = ?""",
            (verified_issuer, verified_subject, tenant_id),
        ).fetchone()
    except (sqlite3.DatabaseError, IdentityMigrationError, TypeError, ValueError) as exc:
        raise TenantAuthorizationDenied("not found") from exc

    if row is None:
        raise TenantAuthorizationDenied("not found")

    principal_id, principal_status, resolved_tenant_id, tenant_status, role, membership_status = row
    context = TenantAuthorizationContext(
        principal_id=str(principal_id),
        principal_status=str(principal_status),
        tenant_id=str(resolved_tenant_id),
        tenant_status=str(tenant_status),
        membership_role=str(role),
        membership_status=str(membership_status),
    )
    authorize_tenant_action(
        context,
        action=action,
        resource_tenant_id=resource_tenant_id,
        resource_owner_principal_id=resource_owner_principal_id,
        resource_visibility=resource_visibility,
    )
    return context.principal_id
