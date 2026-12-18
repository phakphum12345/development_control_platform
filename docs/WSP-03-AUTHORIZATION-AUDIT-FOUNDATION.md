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
