"""Create per-request HMAC assertions from claims verified by an upstream OIDC proxy.

This module does not validate JWT signatures. It must only receive claims after
the trusted OIDC middleware has validated signature, issuer, audience, nonce,
state, expiry, and redirect URI.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from urllib.parse import urlparse


class OIDCAssertionError(ValueError):
    pass


def _audiences(value):
    if isinstance(value, str):
        return {value}
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return set(value)
    return set()


def map_oidc_groups(groups, owner_groups, operator_groups):
    if not isinstance(groups, list) or any(not isinstance(group, str) or not group.strip() for group in groups):
        raise OIDCAssertionError("Verified OIDC groups must be a non-empty string list")
    if (not isinstance(owner_groups, (list, tuple, set))
            or not isinstance(operator_groups, (list, tuple, set))
            or any(not isinstance(group, str) or not group for group in owner_groups)
            or any(not isinstance(group, str) or not group for group in operator_groups)):
        raise OIDCAssertionError("Owner and operator group mappings must be string collections")
    owner = set(owner_groups)
    operator = set(operator_groups)
    if not owner or not operator or owner & operator:
        raise OIDCAssertionError("Owner and operator group mappings must be nonempty and distinct")
    observed = set(groups)
    if observed & owner:
        return "owner"
    if observed & operator:
        return "operator"
    raise OIDCAssertionError("OIDC identity has no authorized DCP group")



def map_oidc_gateway_role(groups, owner_groups, operator_groups):
    """Map verified OIDC groups to a platform ceiling; ordinary accounts are members."""
    if not isinstance(groups, list) or any(not isinstance(group, str) or not group.strip() for group in groups):
        raise OIDCAssertionError("Verified OIDC groups must be a non-empty string list")
    if (not isinstance(owner_groups, (list, tuple, set))
            or not isinstance(operator_groups, (list, tuple, set))
            or any(not isinstance(group, str) or not group for group in owner_groups)
            or any(not isinstance(group, str) or not group for group in operator_groups)):
        raise OIDCAssertionError("Owner and operator group mappings must be string collections")
    owner = set(owner_groups)
    operator = set(operator_groups)
    if not owner or not operator or owner & operator:
        raise OIDCAssertionError("Owner and operator group mappings must be nonempty and distinct")
    observed = set(groups)
    owner_match = bool(observed & owner)
    operator_match = bool(observed & operator)
    if owner_match and operator_match:
        raise OIDCAssertionError("OIDC identity matched conflicting privileged groups")
    if owner_match:
        return "owner"
    if operator_match:
        return "operator"
    return "member"


def sign_verified_oidc_assertion(
    method: str,
    path: str,
    claims: dict,
    session_id: str,
    secret: str | bytes,
    issuer: str,
    audience: str,
    owner_groups,
    operator_groups,
    now_epoch: int | None = None,
) -> dict[str, str]:
    """Sign a single request using already-verified OIDC claims and a server secret."""
    if not isinstance(claims, dict):
        raise OIDCAssertionError("Verified OIDC claims are required")
    issuer_text_valid = (
        isinstance(issuer, str) and 1 <= len(issuer) <= 2048 and issuer.isascii()
        and all(33 <= ord(char) <= 126 for char in issuer)
    )
    issuer_parts = None
    if issuer_text_valid:
        try:
            issuer_parts = urlparse(issuer)
            _ = issuer_parts.port
        except ValueError:
            issuer_parts = None
    if (not issuer_text_valid or issuer_parts is None
            or issuer_parts.scheme.lower() != "https" or not issuer_parts.hostname
            or any(char.isspace() for char in issuer_parts.netloc) or issuer_parts.netloc.endswith(":")
            or issuer_parts.username is not None or issuer_parts.password is not None
            or issuer_parts.query or issuer_parts.fragment or claims.get("iss") != issuer):
        raise OIDCAssertionError("OIDC issuer mismatch")
    audiences = _audiences(claims.get("aud"))
    if (not isinstance(audience, str) or not 1 <= len(audience) <= 2048
            or not audience.isascii() or not all(33 <= ord(char) <= 126 for char in audience)
            or audience not in audiences):
        raise OIDCAssertionError("OIDC audience mismatch")
    authorized_party = claims.get("azp")
    if ((len(audiences) > 1 and authorized_party != audience)
            or (authorized_party is not None and authorized_party != audience)):
        raise OIDCAssertionError("OIDC authorized party mismatch")
    current = int(time.time()) if now_epoch is None else now_epoch
    if isinstance(current, bool) or not isinstance(current, int):
        raise OIDCAssertionError("Invalid assertion time")
    expires = claims.get("exp")
    issued_at = claims.get("iat")
    not_before = claims.get("nbf")
    if (isinstance(expires, bool) or not isinstance(expires, int) or expires <= current
            or isinstance(issued_at, bool) or not isinstance(issued_at, int)
            or issued_at > current + 60 or current - issued_at > 600 or expires <= issued_at
            or (not_before is not None and (
                isinstance(not_before, bool) or not isinstance(not_before, int) or not_before > current
            ))):
        raise OIDCAssertionError("OIDC token is expired, not yet valid, or outside the accepted issue-time window")
    subject = claims.get("sub")
    if not isinstance(subject, str) or not re.fullmatch(r"[A-Za-z0-9._:@/-]{1,255}", subject):
        raise OIDCAssertionError("OIDC subject is invalid")
    role = map_oidc_gateway_role(claims.get("groups"), owner_groups, operator_groups)
    if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", session_id):
        raise OIDCAssertionError("OIDC session identifier is invalid")
    key = secret.encode("utf-8") if isinstance(secret, str) else secret
    if not isinstance(key, bytes) or len(key) < 32:
        raise OIDCAssertionError("Trusted proxy HMAC secret must be at least 32 bytes")
    if not isinstance(method, str) or method.upper() not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
        raise OIDCAssertionError("Unsupported HTTP method")
    request_path = urlparse(path).path
    if not request_path.startswith("/") or request_path.startswith("//"):
        raise OIDCAssertionError("Invalid request path")
    timestamp = str(current)
    nonce = secrets.token_urlsafe(24)
    identity_version = "2"
    canonical = "\n".join((
        identity_version, issuer, audience, method.upper(), request_path,
        subject, role, session_id, timestamp, nonce,
    )).encode("utf-8")
    signature = hmac.new(key, canonical, hashlib.sha256).hexdigest()
    return {
        "X-DCP-Identity-Version": identity_version,
        "X-DCP-Issuer": issuer,
        "X-DCP-Audience": audience,
        "X-DCP-User": subject,
        "X-DCP-Role": role,
        "X-DCP-Session": session_id,
        "X-DCP-Auth-Timestamp": timestamp,
        "X-DCP-Auth-Nonce": nonce,
        "X-DCP-Auth-Signature": signature,
    }
