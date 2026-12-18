# WSP-03 Authorization Audit Foundation

**Status:** implementation slice pending exact-head validation; not Gateway route integration or production deployment evidence.

## Scope

This slice introduces an explicit, additive authorization-decision ledger on the canonical identity SQLite database. It is deliberately separate from operational job events, RunnerStore audit rows, and the existing identity_audit_events table (which is limited to personal-tenant provisioning).

The ledger records only bounded security decision metadata:
- stable actor class and canonical principal ID where available;
- issuer, audience, tenant scope, resource class/ID, action, allow/deny/challenge decision and reason code;
- server-generated request/correlation UUIDs, route template, method, policy version and trusted server time;
- allowlisted, bounded details only; no request bodies, authorization headers, cookies, tokens or free-form exception strings.

Events are sequential and SHA-256 hash chained. SQLite triggers reject application-level update/delete. Tenant reads require a canonical tenant UUID and are filtered in SQL. Every read and append verifies the complete chain and fails closed on mismatch.

## Migration and activation boundary

apply_authorization_audit_migrations(connection, now=...) is an explicit offline operation over a caller-owned connection to an already-existing, validated canonical identity DB. It does not open a path, create a database, run at startup, or mutate any configured host database. OIDC Gateway startup validates the already-migrated audit schema and fails closed when it is missing.

Before enabling or restarting an OIDC Gateway build that includes PR #350, an operator must verify the configured identity DB target, take a tested backup, obtain the normal operational change authorization, and explicitly apply the additive migration to that existing database. The operator uses a caller-owned connection from `open_identity_database(DCP_IDENTITY_DATABASE)` and calls `apply_authorization_audit_migrations(connection, now=...)`, then closes the connection. The migration must never run in CI or implicitly at service startup. This repository work has not applied it to any configured user or production database. A missing migration intentionally prevents OIDC Gateway startup; do not bypass this gate.

## Infrastructure lifecycle transaction audit (PR #359)

The WSP-03 Infrastructure lifecycle slice applies the same mandatory decision-audit boundary to OIDC control-plane writes and state reconciliation:

- The Gateway writes a durable allow/deny authorization decision before constructing the Infrastructure Manager or invoking a provider/store lifecycle operation.
- The Gateway passes a bounded actor context (canonical subject/principal where available, tenant, issuer/audience, platform and tenant roles, identity version), action/capability and `resource_owner_verified=false`. Infrastructure is explicitly platform-scoped; the audit does not invent tenant ownership.
- InfrastructureStore persists the allowlisted actor/action metadata in `infrastructure_audit.detail_json` in the same SQLite transaction as resource creation or state transition. A failed transaction rolls back the business-state write and its event together.
- Create, start, stop, restart and delete are covered. Restart records its stop and start transition steps under one high-level restart action.
- A GET detail request may reconcile observed provider state. That state transition records `infrastructure.read_reconcile`, `infrastructure.read` and the verified request actor in the same state/event transaction.
- Provider calls in automated tests are replaced with the deterministic fake provider. This is not production provider evidence and does not bypass readiness, budget, confirmation, idempotency or circuit-breaker gates.

The HTTP authorization-decision ledger and the Infrastructure state-event ledger have different responsibilities: the former captures the allow/deny boundary before a provider operation; the latter transactionally binds the actor/action context to the resulting infrastructure state change. No cross-database atomicity is claimed between those ledgers.

## Integration boundary

PR #350 integrates the store into the OIDC artifact list/download/HEAD paths. OIDC startup now requires the audit schema to have been migrated explicitly; it does not apply migrations automatically. On the artifact routes, the Gateway appends the authorization decision after current session/capability/parent-owner checks and before the protected list/open call. Anonymous denials are recorded with unresolved tenant scope. A missing or failed audit store causes a 503 before list/open.

The remaining protected route families still need audit integration. Follow-up WSP-03 route slices must:
1. create the store using the same trusted canonical identity connection factory used by the durable edge-session store;
2. write allow only after the verified session, current membership, capability and parent-resource ownership checks succeed;
3. write non-disclosing deny events for authenticated and anonymous denials without taking tenant identity from request headers/body;
4. do not read/open/stream the protected resource unless the mandatory audit decision has been durably appended;
5. surface an unavailable/corrupt audit ledger as fail-closed 503, never silently skip audit;
6. keep business writes and audit in one transaction where they share a database; otherwise use a documented outbox/reconciliation contract before accepting high-risk mutations.

This slice does not complete WSP-03 and does not prove atomicity across JobStore, ArtifactStore, RunnerStore, or other independent databases. #235/#236 still own adversarial and revocation/concurrency acceptance.


## OIDC tenant job-submission decision audit (PR #365)

The OIDC `POST /api/jobs` tenant path now records a durable `jobs.submit` authorization decision before the JobStore mutation:

- Denials are audited for insufficient tenant capability, unsupported source type, unavailable/negative tenant repository authorization, unavailable/failed immutable-commit verification and unresolved repository revision.
- A successful authorization decision is appended after membership/capability, tenant repository callback and immutable commit checks, but before `JobStore.create`.
- If the authorization audit ledger cannot append, the route returns 503 and does not call `JobStore.create`.
- The audit uses the verified issuer/audience/principal/tenant context; the event is a `job_submission` decision and does not claim a persisted resource owner before the JobStore write. The JobStore event separately records the verified tenant owner and actor provenance.

**Important remaining blocker:** the production `server.main` composition currently does not assign `service.tenant_repository_authorizer`; repository search finds the callback only at the guarded route and in tests. Therefore production OIDC job submission remains fail-closed with 503 until a canonical tenant-to-repository grant resolver and its explicit grant/revoke lifecycle are implemented and verified. The GitHub App installation allowlist is a platform grant and must not be treated as tenant repository ownership. Do not activate or bypass this gate.
