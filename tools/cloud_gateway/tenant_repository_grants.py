"""Tenant-scoped GitHub repository grants with audited lifecycle and reservations.

The store is a foundation primitive. Production Gateway wiring remains a
separate acceptance step and must keep the repository resolver fail-closed
until platform metadata and the explicit tenant grant are both verified.
"""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from contextlib import closing
from typing import Any

from .authorization_audit_store import AuthorizationAuditStore, AuthorizationAuditUnavailable
from .tenant_authorization import TenantAuthorizationDenied
from .tenant_authorization_service import authorize_verified_tenant_action
from .tenant_repository_grant_migrations import validate_tenant_repository_grant_schema


SUPPORTED_REPOSITORY_ACTIONS = frozenset({"jobs.submit"})
SUBMISSION_INTENT_TTL_SECONDS = 1800
_REPOSITORY_RE = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}\Z")
_MAX_SQLITE_ID = (1 << 63) - 1


class TenantRepositoryGrantError(RuntimeError):
    """A tenant repository grant operation failed closed."""


class TenantRepositoryGrantDenied(TenantRepositoryGrantError):
    """No current tenant permission exists for the requested repository action."""


class TenantRepositoryGrantConflict(TenantRepositoryGrantError):
    """A grant cannot be changed while a submission reservation is active."""


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _uuid(value: str | None, field: str) -> str:
    try:
        parsed = uuid.UUID(value) if isinstance(value, str) else None
    except (TypeError, ValueError, AttributeError):
        parsed = None
    if parsed is None or str(parsed) != value:
        raise ValueError(f"{field} must be a canonical UUID")
    return value


def _positive_id(value: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= _MAX_SQLITE_ID:
        raise ValueError(f"{field} must be a positive SQLite integer")
    return value


def _timestamp(value: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def _repository_name(value: str) -> str:
    if not isinstance(value, str) or not _REPOSITORY_RE.fullmatch(value):
        raise ValueError("repository must be a canonical owner/name identifier")
    owner, name = value.split("/", 1)
    if owner in {".", ".."} or name in {".", ".."}:
        raise ValueError("repository owner and name cannot be path components")
    return value


def _actions(values) -> tuple[str, ...]:
    if not isinstance(values, (list, tuple, set, frozenset)) or not values:
        raise ValueError("at least one repository action is required")
    items = tuple(sorted(set(values)))
    if len(items) != len(values) or any(
        not isinstance(item, str) or item not in SUPPORTED_REPOSITORY_ACTIONS for item in items
    ):
        raise ValueError("repository grant contains an unsupported or duplicate action")
    return items


class TenantRepositoryGrantStore:
    """Explicit grant lifecycle on the existing canonical identity database."""

    def __init__(self, connection_factory, audit_store: AuthorizationAuditStore):
        if not callable(connection_factory):
            raise ValueError("canonical identity database connection factory is required")
        if not callable(getattr(audit_store, "append_decision", None)):
            raise ValueError("transaction-capable authorization audit store is required")
        self.connection_factory = connection_factory
        self.audit_store = audit_store
        with closing(self._connect()) as db:
            self._verify_schema(db)
    
    def _connect(self) -> sqlite3.Connection:
        db = self.connection_factory()
        if not isinstance(db, sqlite3.Connection):
            raise TenantRepositoryGrantError("identity connection factory returned no SQLite connection")
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA busy_timeout=10000")
            if db.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise TenantRepositoryGrantError("SQLite foreign-key enforcement is unavailable")
            self._verify_schema(db)
            return db
        except Exception:
            db.close()
            raise

    @staticmethod
    def _verify_schema(db: sqlite3.Connection) -> None:
        try:
            validate_tenant_repository_grant_schema(db)
        except Exception as exc:
            raise TenantRepositoryGrantError("tenant repository grant schema is unavailable") from exc

    def _audit(
        self,
        db: sqlite3.Connection,
        *,
        principal_id: str | None,
        issuer: str | None,
        audience: str | None,
        tenant_id: str | None,
        resource_id: str | None,
        action: str,
        decision: str,
        reason_code: str,
        route_template: str,
        http_method: str,
        capability: str,
        occurred_at: int,
        owner_verified: bool,
        membership_role: str | None = None,
        http_status: int | None = None,
    ) -> None:
        if principal_id is None:
            actor = {
                "actor_kind": "anonymous",
                "tenant_scope": "unresolved",
                "tenant_id": None,
                "issuer": None,
                "audience": None,
            }
        else:
            actor = {
                "actor_kind": "principal",
                "actor_principal_id": principal_id,
                "issuer": issuer,
                "audience": audience,
                "tenant_scope": "tenant" if tenant_id else "unresolved",
                "tenant_id": tenant_id,
            }
        details = {
            "resource_owner_verified": owner_verified,
            "capability": capability,
        }
        if membership_role in {"member", "viewer", "contributor", "maintainer", "tenant_admin", "owner", "operator"}:
            details["membership_role"] = membership_role
        if http_status is not None:
            details["http_status"] = http_status
        self.audit_store.append_decision(
            **actor,
            resource_kind="tenant_repository_grant",
            resource_id=resource_id,
            action=action,
            decision=decision,
            reason_code=reason_code,
            route_template=route_template,
            http_method=http_method,
            policy_version="dcp-authz-v1",
            occurred_at=occurred_at,
            details=details,
            connection=db,
        )

    @staticmethod
    def _actor_context(
        db: sqlite3.Connection, *, verified_issuer: str, verified_subject: str, tenant_id: str
    ) -> tuple[str | None, str | None]:
        row = db.execute(
            """SELECT p.principal_id, m.role
               FROM identity_principals AS p
               LEFT JOIN identity_memberships AS m
                 ON m.principal_id=p.principal_id AND m.tenant_id=?
               WHERE p.issuer=? AND p.subject=?""",
            (tenant_id, verified_issuer, verified_subject),
        ).fetchone()
        if row is None:
            return None, None
        return str(row["principal_id"]), (str(row["role"]) if row["role"] is not None else None)

    def _authorize(
        self,
        db: sqlite3.Connection,
        *,
        verified_issuer: str,
        verified_subject: str,
        tenant_id: str,
        action: str,
        audit_action: str,
        resource_id: str | None,
        route_template: str,
        http_method: str,
        capability: str,
        now: int,
    ) -> str:
        try:
            principal_id = authorize_verified_tenant_action(
                db,
                verified_issuer=verified_issuer,
                verified_subject=verified_subject,
                tenant_id=tenant_id,
                action=action,
                resource_tenant_id=tenant_id,
            )
            role_row = db.execute(
                """SELECT m.role FROM identity_memberships AS m
                   WHERE m.principal_id=? AND m.tenant_id=? AND m.status='active'""",
                (principal_id, tenant_id),
            ).fetchone()
            role = str(role_row["role"]) if role_row else None
        except TenantAuthorizationDenied:
            actor_id, role = self._actor_context(
                db, verified_issuer=verified_issuer,
                verified_subject=verified_subject, tenant_id=tenant_id,
            )
            self._audit(
                db,
                principal_id=actor_id,
                issuer=verified_issuer if actor_id else None,
                audience=None,
                tenant_id=tenant_id if role is not None else None,
                resource_id=resource_id,
                action=audit_action,
                decision="deny",
                reason_code="capability.denied",
                route_template=route_template,
                http_method=http_method,
                capability=capability,
                occurred_at=now,
                owner_verified=False,
                membership_role=role,
                http_status=404,
            )
            raise TenantRepositoryGrantDenied("not found")
        return principal_id

    def grant_repository(
        self,
        *,
        verified_issuer: str,
        verified_subject: str,
        verified_audience: str,
        tenant_id: str,
        installation_id: int,
        repository_id: int,
        repository_full_name: str,
        actions,
        platform_repository_verified: bool,
        now: int,
        expires_at: int | None = None,
    ) -> dict[str, Any]:
        """Create or update an active grant after platform repository verification.

        The caller must obtain repository_id and installation_id from trusted
        GitHub App metadata. The boolean is a server-side assertion, never a
        request field. No repository grant is inferred from installation access.
        """
        tenant_id = _uuid(tenant_id, "tenant_id")
        installation_id = _positive_id(installation_id, "installation_id")
        repository_id = _positive_id(repository_id, "repository_id")
        repository_full_name = _repository_name(repository_full_name)
        action_list = _actions(actions)
        now = _timestamp(now, "now")
        if expires_at is not None:
            expires_at = _timestamp(expires_at, "expires_at")
            if expires_at <= now:
                raise ValueError("expires_at must be in the future")
        if not isinstance(platform_repository_verified, bool):
            raise ValueError("platform_repository_verified must be a server boolean")

        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                principal_id = self._authorize(
                    db, verified_issuer=verified_issuer,
                    verified_subject=verified_subject, tenant_id=tenant_id,
                    action="repositories.manage", audit_action="repositories.grant",
                    resource_id=str(repository_id),
                    route_template="/api/tenants/{tenant_id}/repository-grants",
                    http_method="POST", capability="repositories.manage", now=now,
                )
                if platform_repository_verified is not True:
                    self._audit(
                        db, principal_id=principal_id, issuer=verified_issuer,
                        audience=verified_audience, tenant_id=tenant_id,
                        resource_id=str(repository_id), action="repositories.grant",
                        decision="deny", reason_code="platform.repository_unavailable",
                        route_template="/api/tenants/{tenant_id}/repository-grants",
                        http_method="POST", capability="repositories.manage",
                        occurred_at=now, owner_verified=False,
                        membership_role="tenant_admin", http_status=404,
                    )
                    db.commit()
                    raise TenantRepositoryGrantDenied("repository not found")

                existing = db.execute(
                    """SELECT * FROM tenant_repository_grants
                       WHERE tenant_id=? AND installation_id=? AND repository_id=?
                         AND status='active'""",
                    (tenant_id, installation_id, repository_id),
                ).fetchone()
                if existing is not None:
                    if (
                        existing["repository_full_name"] == repository_full_name
                        and json.loads(existing["actions_json"]) == list(action_list)
                        and existing["expires_at"] == expires_at
                    ):
                        self._audit(
                            db, principal_id=principal_id, issuer=verified_issuer,
                            audience=verified_audience, tenant_id=tenant_id,
                            resource_id=str(repository_id), action="repositories.grant",
                            decision="allow", reason_code="grant.already_active",
                            route_template="/api/tenants/{tenant_id}/repository-grants",
                            http_method="POST", capability="repositories.manage",
                            occurred_at=now, owner_verified=True,
                            membership_role="tenant_admin", http_status=200,
                        )
                        db.commit()
                        return self._grant_dict(existing)
                    active_reservations = db.execute(
                        """SELECT 1 FROM tenant_repository_grant_reservations
                           WHERE grant_id=? AND status='reserved' AND expires_at>?
                           LIMIT 1""",
                        (existing["grant_id"], now),
                    ).fetchone()
                    if active_reservations is not None:
                        self._audit(
                            db, principal_id=principal_id, issuer=verified_issuer,
                            audience=verified_audience, tenant_id=tenant_id,
                            resource_id=str(repository_id), action="repositories.grant",
                            decision="deny", reason_code="grant.reservation_active",
                            route_template="/api/tenants/{tenant_id}/repository-grants",
                            http_method="POST", capability="repositories.manage",
                            occurred_at=now, owner_verified=True,
                            membership_role="tenant_admin", http_status=409,
                        )
                        db.commit()
                        raise TenantRepositoryGrantConflict("active submission reservation")
                    grant_version = int(existing["grant_version"]) + 1
                    grant_id = str(existing["grant_id"])
                    self._audit(
                        db, principal_id=principal_id, issuer=verified_issuer,
                        audience=verified_audience, tenant_id=tenant_id,
                        resource_id=str(repository_id), action="repositories.grant",
                        decision="allow", reason_code="capability.granted",
                        route_template="/api/tenants/{tenant_id}/repository-grants",
                        http_method="POST", capability="repositories.manage",
                        occurred_at=now, owner_verified=True,
                        membership_role="tenant_admin", http_status=200,
                    )
                    db.execute(
                        """UPDATE tenant_repository_grants
                           SET repository_full_name=?, actions_json=?, grant_version=?,
                               granted_by_principal_id=?, created_at=?, expires_at=?
                           WHERE grant_id=? AND status='active'""",
                        (
                            repository_full_name, _canonical_json(action_list),
                            grant_version, principal_id, now, expires_at, grant_id,
                        ),
                    )
                else:
                    grant_id = str(uuid.uuid4())
                    grant_version = 1
                    self._audit(
                        db, principal_id=principal_id, issuer=verified_issuer,
                        audience=verified_audience, tenant_id=tenant_id,
                        resource_id=str(repository_id), action="repositories.grant",
                        decision="allow", reason_code="capability.granted",
                        route_template="/api/tenants/{tenant_id}/repository-grants",
                        http_method="POST", capability="repositories.manage",
                        occurred_at=now, owner_verified=True,
                        membership_role="tenant_admin", http_status=201,
                    )
                    db.execute(
                        """INSERT INTO tenant_repository_grants
                           (grant_id,tenant_id,installation_id,repository_id,repository_full_name,
                            actions_json,status,grant_version,granted_by_principal_id,created_at,expires_at)
                           VALUES(?,?,?,?,?,?,'active',?,?,?,?)""",
                        (
                            grant_id, tenant_id, installation_id, repository_id,
                            repository_full_name, _canonical_json(action_list),
                            grant_version, principal_id, now, expires_at,
                        ),
                    )
                row = db.execute(
                    "SELECT * FROM tenant_repository_grants WHERE grant_id=?",
                    (grant_id,),
                ).fetchone()
                db.commit()
                return self._grant_dict(row)
            except TenantRepositoryGrantDenied:
                if db.in_transaction:
                    db.commit()
                raise
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    def revoke_repository(
        self,
        *,
        verified_issuer: str,
        verified_subject: str,
        verified_audience: str,
        tenant_id: str,
        grant_id: str,
        reason: str,
        now: int,
    ) -> dict[str, Any]:
        tenant_id = _uuid(tenant_id, "tenant_id")
        grant_id = _uuid(grant_id, "grant_id")
        now = _timestamp(now, "now")
        if not isinstance(reason, str) or not reason or len(reason) > 96 or not re.fullmatch(r"[a-z][a-z0-9_.-]*", reason):
            raise ValueError("reason must be a bounded reason code")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                principal_id = self._authorize(
                    db, verified_issuer=verified_issuer,
                    verified_subject=verified_subject, tenant_id=tenant_id,
                    action="repositories.manage", audit_action="repositories.revoke",
                    resource_id=grant_id,
                    route_template="/api/tenants/{tenant_id}/repository-grants/{grant_id}",
                    http_method="DELETE", capability="repositories.manage", now=now,
                )
                row = db.execute(
                    "SELECT * FROM tenant_repository_grants WHERE grant_id=? AND tenant_id=?",
                    (grant_id, tenant_id),
                ).fetchone()
                if row is not None and row["status"] == "revoked":
                    self._audit(
                        db, principal_id=principal_id, issuer=verified_issuer,
                        audience=verified_audience, tenant_id=tenant_id,
                        resource_id=str(row["repository_id"]), action="repositories.revoke",
                        decision="allow", reason_code="grant.already_revoked",
                        route_template="/api/tenants/{tenant_id}/repository-grants/{grant_id}",
                        http_method="DELETE", capability="repositories.manage",
                        occurred_at=now, owner_verified=True,
                        membership_role="tenant_admin", http_status=200,
                    )
                    db.commit()
                    return self._grant_dict(row)
                if row is None:
                    actor_id, role = self._actor_context(
                        db, verified_issuer=verified_issuer,
                        verified_subject=verified_subject, tenant_id=tenant_id,
                    )
                    self._audit(
                        db, principal_id=actor_id, issuer=verified_issuer if actor_id else None,
                        audience=verified_audience if actor_id else None,
                        tenant_id=tenant_id if actor_id else None,
                        resource_id=grant_id, action="repositories.revoke",
                        decision="deny", reason_code="grant.not_found",
                        route_template="/api/tenants/{tenant_id}/repository-grants/{grant_id}",
                        http_method="DELETE", capability="repositories.manage",
                        occurred_at=now, owner_verified=False,
                        membership_role=role, http_status=404,
                    )
                    db.commit()
                    raise TenantRepositoryGrantDenied("not found")
                db.execute(
                    """UPDATE tenant_repository_grant_reservations
                       SET status='released', finished_at=?
                       WHERE grant_id=? AND status='reserved' AND expires_at<=?""",
                    (now, grant_id, now),
                )
                pending = db.execute(
                    """SELECT 1 FROM tenant_repository_grant_reservations
                       WHERE grant_id=? AND status='reserved' AND expires_at>?
                       LIMIT 1""",
                    (grant_id, now),
                ).fetchone()
                if pending is not None:
                    self._audit(
                        db, principal_id=principal_id, issuer=verified_issuer,
                        audience=verified_audience, tenant_id=tenant_id,
                        resource_id=str(row["repository_id"]), action="repositories.revoke",
                        decision="deny", reason_code="grant.reservation_active",
                        route_template="/api/tenants/{tenant_id}/repository-grants/{grant_id}",
                        http_method="DELETE", capability="repositories.manage",
                        occurred_at=now, owner_verified=True,
                        membership_role="tenant_admin", http_status=409,
                    )
                    db.commit()
                    raise TenantRepositoryGrantConflict("active submission reservation")
                self._audit(
                    db, principal_id=principal_id, issuer=verified_issuer,
                    audience=verified_audience, tenant_id=tenant_id,
                    resource_id=str(row["repository_id"]), action="repositories.revoke",
                    decision="allow", reason_code="capability.granted",
                    route_template="/api/tenants/{tenant_id}/repository-grants/{grant_id}",
                    http_method="DELETE", capability="repositories.manage",
                    occurred_at=now, owner_verified=True,
                    membership_role="tenant_admin", http_status=200,
                )
                db.execute(
                    """UPDATE tenant_repository_grants
                       SET status='revoked', grant_version=grant_version+1,
                           revoked_at=?, revoked_by_principal_id=?, revocation_reason=?
                       WHERE grant_id=? AND tenant_id=? AND status='active'""",
                    (now, principal_id, reason, grant_id, tenant_id),
                )
                result = db.execute(
                    "SELECT * FROM tenant_repository_grants WHERE grant_id=?", (grant_id,)
                ).fetchone()
                db.commit()
                return self._grant_dict(result)
            except TenantRepositoryGrantDenied:
                if db.in_transaction:
                    db.commit()
                raise
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    def _release_superseded_submission_reservations(
        self,
        db: sqlite3.Connection,
        *,
        intent_id: str,
        accepted_reservation_id: str,
        now: int,
        accepted_actor: dict[str, str],
    ) -> int:
        """Release every sibling reservation after one request accepts the intent."""
        rows = db.execute(
            """SELECT * FROM tenant_repository_grant_reservations
               WHERE submission_intent_id=? AND status='reserved'
                 AND reservation_id<>?
               ORDER BY created_at,reservation_id""",
            (intent_id, accepted_reservation_id),
        ).fetchall()
        for row in rows:
            principal_id = row["reserved_by_principal_id"] or accepted_actor["principal_id"]
            issuer = row["reserved_issuer"] or accepted_actor["issuer"]
            audience = row["reserved_audience"] or accepted_actor["audience"]
            self._audit(
                db,
                principal_id=str(principal_id),
                issuer=str(issuer),
                audience=str(audience),
                tenant_id=str(row["tenant_id"]),
                resource_id=str(row["repository_id"]),
                action="jobs.submit.reservation_supersede",
                decision="deny",
                reason_code="reservation.superseded_by_acceptance",
                route_template="/api/jobs",
                http_method="POST",
                capability=str(row["action"]),
                occurred_at=now,
                owner_verified=False,
                http_status=409,
            )
        if rows:
            db.execute(
                """UPDATE tenant_repository_grant_reservations
                   SET status='released',finished_at=?
                   WHERE submission_intent_id=? AND status='reserved'
                     AND reservation_id<>?""",
                (now, intent_id, accepted_reservation_id),
            )
        return len(rows)

    def _expire_submission_intent_in_transaction(
        self, db: sqlite3.Connection, intent: sqlite3.Row, *, now: int
    ) -> str:
        """Fence an expired intent while holding the canonical identity write lock."""
        state = str(intent["state"])
        if state in {"accepted", "expired"}:
            return state
        if state != "open" or int(intent["expires_at"]) > now:
            return "active"

        completed = db.execute(
            """SELECT reservation_id,finished_at FROM tenant_repository_grant_reservations
               WHERE submission_intent_id=? AND status='completed'
               ORDER BY finished_at,reservation_id LIMIT 1""",
            (intent["intent_id"],),
        ).fetchone()
        if completed is not None:
            accepted = db.execute(
                """SELECT reserved_by_principal_id,reserved_issuer,reserved_audience
                   FROM tenant_repository_grant_reservations WHERE reservation_id=?""",
                (completed["reservation_id"],),
            ).fetchone()
            if accepted is None or not accepted["reserved_by_principal_id"] or not accepted["reserved_issuer"] or not accepted["reserved_audience"]:
                raise TenantRepositoryGrantError(
                    "accepted reservation lacks verified actor provenance"
                )
            accepted_actor = {
                "principal_id": str(accepted["reserved_by_principal_id"]),
                "issuer": str(accepted["reserved_issuer"]),
                "audience": str(accepted["reserved_audience"]),
            }
            db.execute(
                """UPDATE tenant_repository_submission_intents
                   SET state='accepted',finished_at=COALESCE(finished_at,?),
                       accepted_reservation_id=COALESCE(accepted_reservation_id,?)
                   WHERE intent_id=? AND state='open'""",
                (
                    int(completed["finished_at"] or now),
                    str(completed["reservation_id"]),
                    intent["intent_id"],
                ),
            )
            self._release_superseded_submission_reservations(
                db, intent_id=str(intent["intent_id"]),
                accepted_reservation_id=str(completed["reservation_id"]),
                now=now, accepted_actor=accepted_actor,
            )
            return "accepted"

        active = db.execute(
            """SELECT 1 FROM tenant_repository_grant_reservations
               WHERE submission_intent_id=? AND status='reserved' AND expires_at>?
               LIMIT 1""",
            (intent["intent_id"], now),
        ).fetchone()
        if active is not None:
            return "active"

        expired = db.execute(
            """SELECT * FROM tenant_repository_grant_reservations
               WHERE submission_intent_id=? AND status='reserved' AND expires_at<=?
               ORDER BY created_at,reservation_id""",
            (intent["intent_id"], now),
        ).fetchall()
        for reservation in expired:
            principal_id = reservation["reserved_by_principal_id"]
            issuer = reservation["reserved_issuer"]
            audience = reservation["reserved_audience"]
            if not principal_id or not issuer or not audience:
                raise TenantRepositoryGrantError(
                    "expired reservation lacks verified actor provenance"
                )
            self._audit(
                db,
                principal_id=str(principal_id),
                issuer=str(issuer),
                audience=str(audience),
                tenant_id=str(reservation["tenant_id"]),
                resource_id=str(reservation["repository_id"]),
                action="jobs.submit.reservation_expire",
                decision="deny",
                reason_code="reservation.expired_unaccepted",
                route_template="/api/jobs",
                http_method="POST",
                capability=str(reservation["action"]),
                occurred_at=now,
                owner_verified=False,
                http_status=409,
            )
        if expired:
            db.execute(
                """UPDATE tenant_repository_grant_reservations
                   SET status='released',finished_at=?
                   WHERE submission_intent_id=? AND status='reserved' AND expires_at<=?""",
                (now, intent["intent_id"], now),
            )
        db.execute(
            """UPDATE tenant_repository_submission_intents
               SET state='expired',finished_at=?
               WHERE intent_id=? AND state='open' AND expires_at<=?""",
            (now, intent["intent_id"], now),
        )
        return "expired"

    def reserve_submission(
        self,
        *,
        verified_issuer: str,
        verified_subject: str,
        verified_audience: str,
        tenant_id: str,
        installation_id: int,
        repository_id: int,
        action: str,
        platform_repository_verified: bool,
        now: int,
        lease_seconds: int = 300,
        submission_idempotency_digest: str | None = None,
        submission_job_id: str | None = None,
    ) -> dict[str, Any]:
        """Reserve one repository-authorized action and, when supplied, a durable job intent."""
        tenant_id = _uuid(tenant_id, "tenant_id")
        installation_id = _positive_id(installation_id, "installation_id")
        repository_id = _positive_id(repository_id, "repository_id")
        now = _timestamp(now, "now")
        if action not in SUPPORTED_REPOSITORY_ACTIONS:
            raise ValueError("unsupported repository action")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or not 30 <= lease_seconds <= 900:
            raise ValueError("lease_seconds must be between 30 and 900")
        if (submission_idempotency_digest is None) != (submission_job_id is None):
            raise ValueError("submission digest and job ID must be provided together")
        if submission_idempotency_digest is not None:
            if not isinstance(submission_idempotency_digest, str) or not re.fullmatch(
                r"[0-9a-f]{64}", submission_idempotency_digest
            ):
                raise ValueError("submission idempotency digest must be lowercase SHA-256")
            submission_job_id = _uuid(submission_job_id, "submission_job_id")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                try:
                    principal_id = authorize_verified_tenant_action(
                        db,
                        verified_issuer=verified_issuer,
                        verified_subject=verified_subject,
                        tenant_id=tenant_id,
                        action=action,
                        resource_tenant_id=tenant_id,
                    )
                except TenantAuthorizationDenied:
                    actor_id, role = self._actor_context(
                        db, verified_issuer=verified_issuer,
                        verified_subject=verified_subject, tenant_id=tenant_id,
                    )
                    self._audit(
                        db, principal_id=actor_id, issuer=verified_issuer if actor_id else None,
                        audience=verified_audience if actor_id else None,
                        tenant_id=tenant_id if role is not None else None,
                        resource_id=str(repository_id), action=action,
                        decision="deny", reason_code="capability.denied",
                        route_template="/api/jobs", http_method="POST",
                        capability=action, occurred_at=now, owner_verified=False,
                        membership_role=role, http_status=404,
                    )
                    db.commit()
                    raise TenantRepositoryGrantDenied("not found")
                if platform_repository_verified is not True:
                    self._audit(
                        db, principal_id=principal_id, issuer=verified_issuer,
                        audience=verified_audience, tenant_id=tenant_id,
                        resource_id=str(repository_id), action=action,
                        decision="deny", reason_code="platform.repository_unavailable",
                        route_template="/api/jobs", http_method="POST",
                        capability=action, occurred_at=now, owner_verified=False,
                        http_status=404,
                    )
                    db.commit()
                    raise TenantRepositoryGrantDenied("repository not found")
                rows = db.execute(
                    """SELECT * FROM tenant_repository_grants
                       WHERE tenant_id=? AND installation_id=? AND repository_id=?
                         AND status='active' AND (expires_at IS NULL OR expires_at>?)
                       ORDER BY grant_version DESC""",
                    (tenant_id, installation_id, repository_id, now),
                ).fetchall()
                grant = next(
                    (row for row in rows if action in json.loads(row["actions_json"])),
                    None,
                )
                if grant is None:
                    self._audit(
                        db, principal_id=principal_id, issuer=verified_issuer,
                        audience=verified_audience, tenant_id=tenant_id,
                        resource_id=str(repository_id), action=action,
                        decision="deny", reason_code="grant.not_found",
                        route_template="/api/jobs", http_method="POST",
                        capability=action, occurred_at=now, owner_verified=False,
                        http_status=404,
                    )
                    db.commit()
                    raise TenantRepositoryGrantDenied("repository not found")
                intent_id = None
                intent_expires_at = None
                intent_state = None
                if submission_idempotency_digest is not None:
                    intent = db.execute(
                        """SELECT * FROM tenant_repository_submission_intents
                           WHERE tenant_id=? AND idempotency_digest=?""",
                        (tenant_id, submission_idempotency_digest),
                    ).fetchone()
                    if intent is None:
                        intent_id = str(uuid.uuid4())
                        intent_expires_at = now + SUBMISSION_INTENT_TTL_SECONDS
                        intent_state = "open"
                        db.execute(
                            """INSERT INTO tenant_repository_submission_intents
                               (intent_id,tenant_id,idempotency_digest,job_id,state,
                                created_at,expires_at,finished_at,job_reconciled_at)
                               VALUES(?,?,?,?,'open',?,?,NULL,NULL)""",
                            (
                                intent_id, tenant_id, submission_idempotency_digest,
                                submission_job_id, now, intent_expires_at,
                            ),
                        )
                    else:
                        intent_id = str(intent["intent_id"])
                        intent_expires_at = int(intent["expires_at"])
                        intent_state = str(intent["state"])
                        if str(intent["job_id"]) != submission_job_id:
                            raise TenantRepositoryGrantConflict(
                                "idempotency key is already bound to a different job"
                            )
                        if intent["state"] == "expired":
                            self._audit(
                                db, principal_id=principal_id, issuer=verified_issuer,
                                audience=verified_audience, tenant_id=tenant_id,
                                resource_id=str(repository_id), action="jobs.submit.idempotency",
                                decision="deny", reason_code="idempotency.pending_expired",
                                route_template="/api/jobs", http_method="POST",
                                capability=action, occurred_at=now, owner_verified=True,
                                http_status=409,
                            )
                            db.commit()
                            raise TenantRepositoryGrantConflict(
                                "submission intent expired; retry with a new idempotency key"
                            )
                        if intent["state"] == "open" and int(intent["expires_at"]) <= now:
                            recovered_state = self._expire_submission_intent_in_transaction(
                                db, intent, now=now
                            )
                            if recovered_state != "accepted":
                                db.commit()
                                raise TenantRepositoryGrantConflict(
                                    "submission intent expired or is settling; retry with a new idempotency key"
                                )
                            intent = db.execute(
                                "SELECT * FROM tenant_repository_submission_intents WHERE intent_id=?",
                                (intent_id,),
                            ).fetchone()
                            intent_expires_at = int(intent["expires_at"])
                            intent_state = "accepted"
                        if intent["state"] == "accepted":
                            accepted_reservation_id = intent["accepted_reservation_id"]
                            accepted_reservation = db.execute(
                                """SELECT * FROM tenant_repository_grant_reservations
                                   WHERE reservation_id=? AND submission_intent_id=?
                                     AND tenant_id=? AND status='completed'""",
                                (accepted_reservation_id, intent_id, tenant_id),
                            ).fetchone()
                            if accepted_reservation is None:
                                raise TenantRepositoryGrantError(
                                    "accepted submission intent has no matching completed reservation"
                                )
                            self._audit(
                                db, principal_id=principal_id, issuer=verified_issuer,
                                audience=verified_audience, tenant_id=tenant_id,
                                resource_id=str(repository_id), action="jobs.submit.idempotency",
                                decision="allow", reason_code="idempotency.accepted_replay",
                                route_template="/api/jobs", http_method="POST",
                                capability=action, occurred_at=now, owner_verified=True,
                                http_status=200,
                            )
                            db.commit()
                            return {
                                "already_accepted": True,
                                "reservation_id": str(accepted_reservation["reservation_id"]),
                                "grant_id": str(accepted_reservation["grant_id"]),
                                "grant_version": int(accepted_reservation["grant_version"]),
                                "tenant_id": tenant_id,
                                "installation_id": int(accepted_reservation["installation_id"]),
                                "repository_id": int(accepted_reservation["repository_id"]),
                                "action": action,
                                "expires_at": int(accepted_reservation["expires_at"]),
                                "submission_intent_id": intent_id,
                                "submission_job_id": str(intent["job_id"]),
                                "submission_intent_expires_at": int(intent["expires_at"]),
                                "status": "completed",
                            }
                        if intent["state"] != "open":
                            raise TenantRepositoryGrantError("submission intent state is invalid")
                    if intent_expires_at is None:
                        raise TenantRepositoryGrantError("submission intent expiry is unavailable")
                reservation_id = str(uuid.uuid4())
                expires_at = now + lease_seconds
                if intent_expires_at is not None and intent_state == "open":
                    expires_at = min(expires_at, intent_expires_at)
                    if expires_at <= now:
                        raise TenantRepositoryGrantConflict(
                            "submission intent is no longer accepting reservations"
                        )
                self._audit(
                    db, principal_id=principal_id, issuer=verified_issuer,
                    audience=verified_audience, tenant_id=tenant_id,
                    resource_id=str(repository_id), action=action,
                    decision="allow", reason_code="capability.granted",
                    route_template="/api/jobs", http_method="POST",
                    capability=action, occurred_at=now, owner_verified=True,
                    http_status=202,
                )
                db.execute(
                    """INSERT INTO tenant_repository_grant_reservations
                       (reservation_id,grant_id,tenant_id,installation_id,repository_id,
                        action,grant_version,created_at,expires_at,status,
                        reserved_by_principal_id,reserved_issuer,reserved_audience,
                        submission_intent_id)
                       VALUES(?,?,?,?,?,?,?,?,?,'reserved',?,?,?,?)""",
                    (
                        reservation_id, grant["grant_id"], tenant_id,
                        installation_id, repository_id, action,
                        grant["grant_version"], now, expires_at,
                        principal_id, verified_issuer, verified_audience, intent_id,
                    ),
                )
                db.commit()
                return {
                    "reservation_id": reservation_id,
                    "grant_id": str(grant["grant_id"]),
                    "grant_version": int(grant["grant_version"]),
                    "tenant_id": tenant_id,
                    "installation_id": installation_id,
                    "repository_id": repository_id,
                    "action": action,
                    "expires_at": expires_at,
                    "submission_intent_id": intent_id,
                    "submission_job_id": submission_job_id,
                    "submission_intent_expires_at": intent_expires_at,
                }
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    def finish_submission(
        self, *, reservation_id: str, now: int, completed: bool,
        verified_issuer: str, verified_subject: str,
    ) -> dict[str, Any]:
        """Complete or release a reservation with a fresh membership check.

        On completion, the current principal, tenant and membership are
        re-authorized inside the same BEGIN IMMEDIATE transaction that marks
        the reservation completed. A revocation/role change that commits
        first fences submission; a completion that commits first is the
        documented authorization linearization point. Release does not
        require current membership because it only relinquishes a reservation.
        """
        reservation_id = _uuid(reservation_id, "reservation_id")
        now = _timestamp(now, "now")
        if not isinstance(completed, bool):
            raise ValueError("completed must be a boolean")
        if (
            not isinstance(verified_issuer, str) or not verified_issuer
            or not isinstance(verified_subject, str) or not verified_subject
        ):
            raise ValueError("verified issuer and subject are required")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    "SELECT * FROM tenant_repository_grant_reservations WHERE reservation_id=?",
                    (reservation_id,),
                ).fetchone()
                if row is None:
                    raise TenantRepositoryGrantDenied("reservation is no longer active")

                principal_id = row["reserved_by_principal_id"]
                issuer = row["reserved_issuer"]
                audience = row["reserved_audience"]
                if not principal_id or not issuer or not audience:
                    raise TenantRepositoryGrantError(
                        "reservation lacks verified actor provenance; explicit migration is required"
                    )

                submission_intent = None
                if row["submission_intent_id"] is not None:
                    submission_intent = db.execute(
                        "SELECT * FROM tenant_repository_submission_intents WHERE intent_id=?",
                        (row["submission_intent_id"],),
                    ).fetchone()
                    if submission_intent is None:
                        raise TenantRepositoryGrantError(
                            "reservation submission intent is unavailable"
                        )
                    if submission_intent["state"] == "expired":
                        self._audit(
                            db,
                            principal_id=str(principal_id),
                            issuer=str(issuer),
                            audience=str(audience),
                            tenant_id=str(row["tenant_id"]),
                            resource_id=str(row["repository_id"]),
                            action="jobs.submit.reservation_finish",
                            decision="deny",
                            reason_code="reservation.intent_expired",
                            route_template="/api/jobs",
                            http_method="POST",
                            capability=str(row["action"]),
                            occurred_at=now,
                            owner_verified=False,
                            http_status=409,
                        )
                        db.execute(
                            """UPDATE tenant_repository_grant_reservations
                               SET status='released',finished_at=?
                               WHERE reservation_id=? AND status='reserved'""",
                            (now, reservation_id),
                        )
                        db.commit()
                        raise TenantRepositoryGrantDenied("submission intent expired")

                if row["status"] != "reserved" or row["expires_at"] <= now:
                    self._audit(
                        db,
                        principal_id=str(principal_id),
                        issuer=str(issuer),
                        audience=str(audience),
                        tenant_id=str(row["tenant_id"]),
                        resource_id=str(row["repository_id"]),
                        action="jobs.submit.reservation_finish",
                        decision="deny",
                        reason_code="reservation.expired_or_inactive",
                        route_template="/api/jobs",
                        http_method="POST",
                        capability=str(row["action"]),
                        occurred_at=now,
                        owner_verified=False,
                        http_status=503,
                    )
                    db.commit()
                    raise TenantRepositoryGrantDenied("reservation is no longer active")

                grant = db.execute(
                    "SELECT status,grant_version FROM tenant_repository_grants WHERE grant_id=?",
                    (row["grant_id"],),
                ).fetchone()
                if (
                    grant is None
                    or grant["status"] != "active"
                    or grant["grant_version"] != row["grant_version"]
                ):
                    self._audit(
                        db,
                        principal_id=str(principal_id),
                        issuer=str(issuer),
                        audience=str(audience),
                        tenant_id=str(row["tenant_id"]),
                        resource_id=str(row["repository_id"]),
                        action="jobs.submit.reservation_finish",
                        decision="deny",
                        reason_code="reservation.grant_fenced",
                        route_template="/api/jobs",
                        http_method="POST",
                        capability=str(row["action"]),
                        occurred_at=now,
                        owner_verified=False,
                        http_status=503,
                    )
                    db.commit()
                    raise TenantRepositoryGrantDenied("reservation is no longer active")

                if completed:
                    try:
                        current_principal_id = authorize_verified_tenant_action(
                            db,
                            verified_issuer=verified_issuer,
                            verified_subject=verified_subject,
                            tenant_id=str(row["tenant_id"]),
                            action=str(row["action"]),
                            resource_tenant_id=str(row["tenant_id"]),
                        )
                        if current_principal_id != str(principal_id):
                            raise TenantAuthorizationDenied("not found")
                    except TenantAuthorizationDenied:
                        self._audit(
                            db,
                            principal_id=str(principal_id),
                            issuer=str(issuer),
                            audience=str(audience),
                            tenant_id=str(row["tenant_id"]),
                            resource_id=str(row["repository_id"]),
                            action="jobs.submit.reservation_finish",
                            decision="deny",
                            reason_code="reservation.membership_revoked_or_role_changed",
                            route_template="/api/jobs",
                            http_method="POST",
                            capability=str(row["action"]),
                            occurred_at=now,
                            owner_verified=False,
                            http_status=503,
                        )
                        # Release the reservation in the same transaction as
                        # the denial audit so a revoked actor cannot leave a
                        # stale reservation blocking later grant administration.
                        db.execute(
                            """UPDATE tenant_repository_grant_reservations
                               SET status='released', finished_at=?
                               WHERE reservation_id=? AND status='reserved'""",
                            (now, reservation_id),
                        )
                        db.commit()
                        raise TenantRepositoryGrantDenied(
                            "reservation is no longer authorized"
                        )

                status = "completed" if completed else "released"
                self._audit(
                    db,
                    principal_id=str(principal_id),
                    issuer=str(issuer),
                    audience=str(audience),
                    tenant_id=str(row["tenant_id"]),
                    resource_id=str(row["repository_id"]),
                    action="jobs.submit.reservation_finish",
                    decision="allow" if completed else "deny",
                    reason_code="reservation.completed" if completed else "reservation.released",
                    route_template="/api/jobs",
                    http_method="POST",
                    capability=str(row["action"]),
                    occurred_at=now,
                    owner_verified=completed,
                    http_status=202 if completed else 503,
                )
                db.execute(
                    """UPDATE tenant_repository_grant_reservations
                       SET status=?, finished_at=? WHERE reservation_id=? AND status='reserved'""",
                    (status, now, reservation_id),
                )
                if completed and submission_intent is not None:
                    db.execute(
                        """UPDATE tenant_repository_submission_intents
                           SET state='accepted',finished_at=COALESCE(finished_at,?),
                               accepted_reservation_id=COALESCE(accepted_reservation_id,?)
                           WHERE intent_id=? AND state='open'""",
                        (now, reservation_id, submission_intent["intent_id"]),
                    )
                    self._release_superseded_submission_reservations(
                        db,
                        intent_id=str(submission_intent["intent_id"]),
                        accepted_reservation_id=reservation_id,
                        now=now,
                        accepted_actor={
                            "principal_id": str(principal_id),
                            "issuer": str(issuer),
                            "audience": str(audience),
                        },
                    )
                updated = db.execute(
                    "SELECT * FROM tenant_repository_grant_reservations WHERE reservation_id=?",
                    (reservation_id,),
                ).fetchone()
                db.commit()
                return dict(updated)
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    def reconcile_pending_submission_intents(
        self, *, now: int, limit: int = 50
    ) -> list[dict[str, Any]]:
        """Expire orphan intents or surface accepted intents whose JobStore activation needs replay.

        The tombstone is committed in the canonical identity database before
        JobStore cancellation. A retry with the same idempotency digest is
        rejected after this fence, even if the process crashes before the
        corresponding JobStore row is reconciled.
        """
        now = _timestamp(now, "now")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        recovered: list[dict[str, Any]] = []
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                intents = db.execute(
                    """SELECT * FROM tenant_repository_submission_intents
                       WHERE (state='open' AND expires_at<=?)
                          OR (state IN ('accepted','expired') AND job_reconciled_at IS NULL)
                       ORDER BY expires_at,intent_id LIMIT ?""",
                    (now, limit),
                ).fetchall()
                for intent in intents:
                    state = self._expire_submission_intent_in_transaction(
                        db, intent, now=now
                    )
                    if state == "active":
                        continue
                    if state == "accepted":
                        intent = db.execute(
                            "SELECT * FROM tenant_repository_submission_intents WHERE intent_id=?",
                            (intent["intent_id"],),
                        ).fetchone()
                        if intent is None:
                            raise TenantRepositoryGrantError(
                                "accepted submission intent disappeared during reconciliation"
                            )
                    item = {
                        "intent_id": str(intent["intent_id"]),
                        "tenant_id": str(intent["tenant_id"]),
                        "job_id": str(intent["job_id"]),
                        "state": state,
                        "reservation_id": None,
                    }
                    if state == "accepted":
                        accepted_reservation_id = intent["accepted_reservation_id"]
                        completed = db.execute(
                            """SELECT reservation_id FROM tenant_repository_grant_reservations
                               WHERE reservation_id=? AND submission_intent_id=? AND status='completed'""",
                            (accepted_reservation_id, intent["intent_id"]),
                        ).fetchone()
                        if completed is None:
                            raise TenantRepositoryGrantError(
                                "accepted submission intent has no matching completed reservation"
                            )
                        item["reservation_id"] = str(completed["reservation_id"])
                    recovered.append(item)
                db.commit()
                return recovered
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    def mark_submission_intent_reconciled(self, *, intent_id: str, now: int) -> None:
        intent_id = _uuid(intent_id, "intent_id")
        now = _timestamp(now, "now")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    "SELECT state FROM tenant_repository_submission_intents WHERE intent_id=?",
                    (intent_id,),
                ).fetchone()
                if row is None or row["state"] not in {"accepted", "expired"}:
                    raise TenantRepositoryGrantError(
                        "submission intent is not ready for JobStore reconciliation"
                    )
                db.execute(
                    """UPDATE tenant_repository_submission_intents
                       SET job_reconciled_at=COALESCE(job_reconciled_at,?)
                       WHERE intent_id=? AND state IN ('accepted','expired')""",
                    (now, intent_id),
                )
                db.commit()
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    def list_for_tenant(
        self, *, verified_issuer: str, verified_subject: str, verified_audience: str,
        tenant_id: str, now: int
    ) -> list[dict[str, Any]]:
        tenant_id = _uuid(tenant_id, "tenant_id")
        now = _timestamp(now, "now")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                principal_id = self._authorize(
                    db, verified_issuer=verified_issuer,
                    verified_subject=verified_subject, tenant_id=tenant_id,
                    action="repositories.manage", audit_action="repositories.read",
                    resource_id=None,
                    route_template="/api/tenants/{tenant_id}/repository-grants",
                    http_method="GET", capability="repositories.manage", now=now,
                )
                role_row = db.execute(
                    "SELECT role FROM identity_memberships WHERE principal_id=? AND tenant_id=? AND status='active'",
                    (principal_id, tenant_id),
                ).fetchone()
                self._audit(
                    db, principal_id=principal_id, issuer=verified_issuer,
                    audience=verified_audience, tenant_id=tenant_id,
                    resource_id=None, action="repositories.read", decision="allow",
                    reason_code="capability.granted",
                    route_template="/api/tenants/{tenant_id}/repository-grants",
                    http_method="GET", capability="repositories.manage",
                    occurred_at=now, owner_verified=True,
                    membership_role=str(role_row["role"]) if role_row else None,
                    http_status=200,
                )
                rows = db.execute(
                    """SELECT * FROM tenant_repository_grants
                       WHERE tenant_id=? ORDER BY created_at DESC, grant_id""",
                    (tenant_id,),
                ).fetchall()
                db.commit()
                return [self._grant_dict(row) for row in rows]
            except TenantRepositoryGrantDenied:
                if db.in_transaction:
                    db.commit()
                raise
            except Exception:
                if db.in_transaction:
                    db.rollback()
                raise

    @staticmethod
    def _grant_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "grant_id": str(row["grant_id"]),
            "tenant_id": str(row["tenant_id"]),
            "installation_id": int(row["installation_id"]),
            "repository_id": int(row["repository_id"]),
            "repository_full_name": str(row["repository_full_name"]),
            "actions": json.loads(row["actions_json"]),
            "status": str(row["status"]),
            "grant_version": int(row["grant_version"]),
            "granted_by_principal_id": str(row["granted_by_principal_id"]),
            "created_at": int(row["created_at"]),
            "expires_at": int(row["expires_at"]) if row["expires_at"] is not None else None,
            "revoked_at": int(row["revoked_at"]) if row["revoked_at"] is not None else None,
            "revoked_by_principal_id": str(row["revoked_by_principal_id"]) if row["revoked_by_principal_id"] else None,
            "revocation_reason": row["revocation_reason"],
        }
