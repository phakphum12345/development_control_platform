"""Fail-closed HTTP adapter for tenant repository grants.

The grant store is the only authority for tenant repository permissions. GitHub
App installation metadata is used only to resolve immutable platform identity;
it never substitutes for an explicit tenant grant.
"""
from __future__ import annotations

import re
import time
from typing import Any

from .policy import PolicyDenied
from .tenant_repository_grants import (
    TenantRepositoryGrantConflict,
    TenantRepositoryGrantDenied,
    TenantRepositoryGrantError,
)

_TENANT_PATH = re.compile(
    r"/api/tenants/([0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})/repository-grants\Z"
)
_GRANT_PATH = re.compile(
    r"/api/tenants/([0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})/repository-grants/([0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})\Z"
)
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}\Z")


def _audit_denial(handler, identity, *, tenant_id, resource_id, action,
                  route_template, reason_code, http_status) -> bool:
    return handler.record_artifact_authorization(
        identity,
        resource_kind="tenant_repository_grant",
        resource_id=resource_id,
        decision="deny",
        reason_code=reason_code,
        route_template=route_template,
        http_status=http_status,
        resource_owner_verified=False,
        action=action,
        capability="repositories.manage" if action != "repositories.read" else "repositories.read",
    )


def _send_invalid(handler, identity, *, tenant_id, resource_id, action,
                  route_template, status=400):
    if not _audit_denial(
        handler, identity, tenant_id=tenant_id, resource_id=resource_id,
        action=action, route_template=route_template,
        reason_code="request.invalid", http_status=status,
    ):
        return handler.send_json(503, {"error": "authorization audit unavailable"})
    return handler.send_json(status, {"error": "invalid repository grant request"})


def _repository_identity(resolver, repository: str) -> dict[str, Any]:
    if not callable(resolver):
        raise RuntimeError("trusted GitHub App repository identity resolver is unavailable")
    result = resolver(repository, refresh=True)
    if not isinstance(result, dict):
        raise RuntimeError("GitHub App repository identity is unavailable")
    installation_id = result.get("installation_id")
    repository_id = result.get("repository_id")
    full_name = result.get("repository_full_name")
    if (
        isinstance(installation_id, bool) or not isinstance(installation_id, int) or installation_id < 1
        or isinstance(repository_id, bool) or not isinstance(repository_id, int) or repository_id < 1
        or result.get("private") is not True
        or not isinstance(full_name, str)
        or full_name.casefold() != repository.casefold()
    ):
        raise RuntimeError("GitHub App repository identity is malformed or does not match")
    owner, name = full_name.split("/", 1)
    if owner in {".", ".."} or name in {".", ".."}:
        raise RuntimeError("GitHub App repository identity contains unsafe path components")
    return {
        "installation_id": installation_id,
        "repository_id": repository_id,
        "repository_full_name": full_name,
        "private": True,
    }


def handle_tenant_repository_grant_request(handler, path: str, service) -> bool:
    """Handle tenant repository grant GET/POST/DELETE routes; return False otherwise."""
    tenant_match = _TENANT_PATH.fullmatch(path)
    grant_match = _GRANT_PATH.fullmatch(path)
    if not tenant_match and not grant_match:
        return False

    tenant_id = (tenant_match or grant_match).group(1)
    grant_id = grant_match.group(2) if grant_match else None
    method = handler.command
    if (tenant_match and method not in {"GET", "POST"}) or (grant_match and method != "DELETE"):
        handler.send_json(404, {"error": "not found"})
        return True

    is_list = method == "GET"
    action = "repositories.read" if is_list else ("repositories.grant" if method == "POST" else "repositories.revoke")
    collection_route = "/api/tenants/{tenant_id}/repository-grants"
    route_template = collection_route if not grant_id else collection_route + "/{grant_id}"
    identity = handler.proxy_identity()
    if not identity:
        if not _audit_denial(
            handler, None, tenant_id=None, resource_id=grant_id,
            action=action, route_template=route_template,
            reason_code="session.required", http_status=401,
        ):
            handler.send_json(503, {"error": "authorization audit unavailable"})
        else:
            handler.send_json(401, {"error": "authenticated session required"})
        return True

    if (
        identity.get("identity_version") != 2
        or not all(isinstance(identity.get(key), str) and identity.get(key)
                   for key in ("issuer", "audience", "subject", "principal_id", "tenant_id"))
    ):
        if not _audit_denial(
            handler, identity, tenant_id=tenant_id, resource_id=grant_id,
            action=action, route_template=route_template,
            reason_code="identity.invalid", http_status=404,
        ):
            handler.send_json(503, {"error": "authorization audit unavailable"})
        else:
            handler.send_json(404, {"error": "not found"})
        return True

    if identity["tenant_id"] != tenant_id:
        if not _audit_denial(
            handler, identity, tenant_id=tenant_id, resource_id=grant_id,
            action=action, route_template=route_template,
            reason_code="resource.not_found_or_denied", http_status=404,
        ):
            handler.send_json(503, {"error": "authorization audit unavailable"})
        else:
            handler.send_json(404, {"error": "not found"})
        return True

    if method in {"POST", "DELETE"}:
        if not handler.same_origin():
            if not _audit_denial(
                handler, identity, tenant_id=tenant_id, resource_id=grant_id,
                action=action, route_template=route_template,
                reason_code="origin.mismatch", http_status=403,
            ):
                handler.send_json(503, {"error": "authorization audit unavailable"})
            else:
                handler.send_json(403, {"error": "same-origin request required"})
            return True
        if not handler.csrf_valid(identity):
            if not _audit_denial(
                handler, identity, tenant_id=tenant_id, resource_id=grant_id,
                action=action, route_template=route_template,
                reason_code="csrf.invalid", http_status=403,
            ):
                handler.send_json(503, {"error": "authorization audit unavailable"})
            else:
                handler.send_json(403, {"error": "CSRF validation failed"})
            return True

    store = getattr(service, "tenant_repository_grant_store", None)
    if store is None:
        if not _audit_denial(
            handler, identity, tenant_id=tenant_id, resource_id=grant_id,
            action=action, route_template=route_template,
            reason_code="repository.grant_store_unavailable", http_status=503,
        ):
            handler.send_json(503, {"error": "authorization audit unavailable"})
        else:
            handler.send_json(503, {"error": "tenant repository grants are unavailable"})
        return True

    common = {
        "verified_issuer": identity["issuer"],
        "verified_subject": identity["subject"],
        "verified_audience": identity["audience"],
        "tenant_id": tenant_id,
    }
    try:
        if method == "GET":
            grants = store.list_for_tenant(**common, now=int(time.time()))
            handler.send_json(200, {"grants": grants})
            return True

        if method == "POST":
            payload = handler.body()
            allowed_fields = {"repository", "actions", "expires_at"}
            if set(payload) - allowed_fields or not {"repository", "actions"}.issubset(payload):
                _send_invalid(
                    handler, identity, tenant_id=tenant_id, resource_id=None,
                    action=action, route_template=route_template,
                )
                return True
            repository = payload.get("repository")
            if (
                not isinstance(repository, str) or not _REPOSITORY.fullmatch(repository)
                or any(part in {".", ".."} for part in repository.split("/"))
            ):
                _send_invalid(
                    handler, identity, tenant_id=tenant_id, resource_id=None,
                    action=action, route_template=route_template,
                )
                return True
            try:
                platform = _repository_identity(
                    getattr(service, "repository_identity_resolver", None), repository
                )
            except Exception:
                if not _audit_denial(
                    handler, identity, tenant_id=tenant_id, resource_id=None,
                    action=action, route_template=route_template,
                    reason_code="platform.repository_unavailable", http_status=404,
                ):
                    handler.send_json(503, {"error": "authorization audit unavailable"})
                else:
                    handler.send_json(404, {"error": "repository not found"})
                return True
            grant = store.grant_repository(
                **common,
                installation_id=platform["installation_id"],
                repository_id=platform["repository_id"],
                repository_full_name=platform["repository_full_name"],
                actions=payload["actions"],
                platform_repository_verified=True,
                now=int(time.time()),
                expires_at=payload.get("expires_at"),
            )
            handler.send_json(200, {"grant": grant})
            return True

        # DELETE accepts no browser-controlled identity or repository metadata.
        # A bounded reason code is optional; the default is server-authored.
        reason = "tenant_admin_requested"
        content_lengths = handler.headers.get_all("Content-Length", [])
        if content_lengths:
            if len(content_lengths) != 1:
                _send_invalid(
                    handler, identity, tenant_id=tenant_id, resource_id=grant_id,
                    action=action, route_template=route_template,
                )
                return True
            try:
                body_length = int(content_lengths[0])
            except ValueError:
                body_length = -1
            if body_length < 0 or body_length > 0:
                payload = handler.body()
                if set(payload) != {"reason"}:
                    _send_invalid(
                        handler, identity, tenant_id=tenant_id, resource_id=grant_id,
                        action=action, route_template=route_template,
                    )
                    return True
                reason = payload["reason"]
        revoked = store.revoke_repository(
            **common, grant_id=grant_id, reason=reason, now=int(time.time())
        )
        handler.send_json(200, {"grant": revoked})
        return True
    except TenantRepositoryGrantDenied:
        handler.send_json(404, {"error": "not found"})
        return True
    except TenantRepositoryGrantConflict:
        handler.send_json(409, {"error": "repository grant has an active submission"})
        return True
    except PolicyDenied as exc:
        _send_invalid(
            handler, identity, tenant_id=tenant_id, resource_id=grant_id,
            action=action, route_template=route_template,
            status=exc.status_code,
        )
        return True
    except ValueError:
        _send_invalid(
            handler, identity, tenant_id=tenant_id, resource_id=grant_id,
            action=action, route_template=route_template,
        )
        return True
    except Exception:
        handler.send_json(503, {"error": "tenant repository grant operation unavailable"})
        return True
