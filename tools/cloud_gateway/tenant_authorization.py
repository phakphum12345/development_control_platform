"""Fail-closed tenant-scoped authorization primitives.

Callers must construct the context from a verified server-side identity and a
fresh database membership lookup. Request-supplied tenant IDs, roles, owner
IDs, and capability lists are selectors/data only and are never authority.
Selected Gateway routes use these primitives with contexts built from verified server-side identities and live membership/session state.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Final


TENANT_ROLES: Final[frozenset[str]] = frozenset({
    "member", "viewer", "contributor", "maintainer", "tenant_admin"
})

# Explicit allow-list: unknown actions and unknown roles are denied.
# Platform-global operations are intentionally absent.
ROLE_ACTIONS: Final[dict[str, frozenset[str]]] = {
    "viewer": frozenset({
        "workspace.read", "project.read", "jobs.read", "artifacts.read"
    }),
    "member": frozenset({
        "workspace.read", "project.read", "project.create",
        "jobs.read", "jobs.submit", "jobs.cancel", "jobs.retry", "artifacts.read"
    }),
    "contributor": frozenset({
        "workspace.read", "workspace.update",
        "project.read", "project.create", "project.update",
        "jobs.read", "jobs.submit", "jobs.cancel", "jobs.retry", "artifacts.read"
    }),
    "maintainer": frozenset({
        "workspace.read", "workspace.update",
        "project.read", "project.create", "project.update", "project.delete",
        "jobs.read", "jobs.submit", "jobs.cancel", "jobs.retry",
        "artifacts.read", "artifacts.delete", "previews.stop"
    }),
    "tenant_admin": frozenset({
        "workspace.read", "workspace.update", "workspace.members.manage",
        "project.read", "project.create", "project.update", "project.delete",
        "jobs.read", "jobs.submit", "jobs.cancel", "jobs.retry",
        "artifacts.read", "artifacts.delete", "audit.read", "repositories.manage",
        "previews.stop"
    }),
}


class TenantAuthorizationDenied(PermissionError):
    """A tenant-scoped action is not authorized."""


@dataclass(frozen=True)
class TenantAuthorizationContext:
    """Trusted context resolved by the server, never directly from request fields."""

    principal_id: str
    principal_status: str
    tenant_id: str
    tenant_status: str
    membership_role: str
    membership_status: str


def authorize_tenant_action(
    context: TenantAuthorizationContext,
    *,
    action: str,
    resource_tenant_id: str,
    resource_owner_principal_id: str | None = None,
    resource_visibility: str = "tenant",
) -> None:
    """Authorize an action or raise without disclosing cross-tenant existence.

    The caller must resolve context.principal_id from the trusted OIDC issuer +
    subject mapping and re-read principal, tenant, and membership state for
    this request. A URL/body tenant selector is not sufficient to construct it.
    """
    if not isinstance(context, TenantAuthorizationContext):
        raise TenantAuthorizationDenied("not found")
    if (
        not isinstance(context.principal_id, str) or not context.principal_id
        or context.principal_status != "active"
        or not isinstance(context.tenant_id, str) or not context.tenant_id
        or context.tenant_status != "active"
        or context.membership_status != "active"
        or not isinstance(context.membership_role, str)
        or context.membership_role not in TENANT_ROLES
    ):
        raise TenantAuthorizationDenied("not found")

    if (
        not isinstance(resource_tenant_id, str)
        or not resource_tenant_id
        or resource_tenant_id != context.tenant_id
    ):
        raise TenantAuthorizationDenied("not found")

    if resource_visibility == "private":
        if (
            not isinstance(resource_owner_principal_id, str)
            or not resource_owner_principal_id
            or resource_owner_principal_id != context.principal_id
        ):
            raise TenantAuthorizationDenied("not found")
    elif resource_visibility != "tenant":
        raise TenantAuthorizationDenied("not found")

    allowed_actions = ROLE_ACTIONS.get(context.membership_role, frozenset())
    if not isinstance(action, str) or action not in allowed_actions:
        raise TenantAuthorizationDenied("not found")

    # Members and contributors may cancel or retry only jobs they submitted.
    # Maintainers and tenant admins may manage tenant-shared jobs.
    if (
        action in {"jobs.cancel", "jobs.retry"}
        and context.membership_role in {"member", "contributor"}
        and resource_owner_principal_id != context.principal_id
    ):
        raise TenantAuthorizationDenied("not found")
