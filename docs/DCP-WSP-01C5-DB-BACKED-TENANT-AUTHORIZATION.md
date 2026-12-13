# WSP-01C.5 — Database-Backed Tenant Authorization

**Status:** Draft implementation and synthetic tests. Not wired into Gateway routes or existing resource stores.

## Dependency chain

- PR #219: explicit identity schema migration and schema validation
- PR #195: tenant-scoped role/action policy primitives
- PR #220: resolve verified OIDC issuer + subject to an internal principal and personal tenant
- this package: resolve current tenant membership and authorize a tenant action

This package depends on the identity schema and resolver. It must be retargeted to `main` only after those dependencies are merged and verified.

## Authorization contract

`authorize_verified_tenant_action` accepts:
- a caller-owned SQLite connection already inside the transaction that will contain the protected resource operation
- an OIDC issuer and subject already verified by the trusted ingress
- a tenant selector
- an action name
- resource tenant and owner metadata loaded by trusted server-side repository code

It does not accept a client-supplied principal ID, role, membership status, capability list, or owner identity. Principal, tenant status, membership role, and membership status are read from the canonical identity tables.

The helper never begins, commits, or rolls back the caller's transaction. The protected resource read/write must occur before the caller commits or ends that same transaction. This keeps the authorization decision and resource operation in one transaction boundary.

## Fail-closed behavior

- Missing or malformed verified identity, missing tenant membership, cross-tenant resource, inactive principal, suspended tenant, invited/revoked membership, unknown role/action/visibility, invalid schema, and database errors deny access.
- Private resources require exact owner-principal match. The owner ID must come from the resource row, never from URL/body/header input.
- Tenant-shared resources use the explicit role/action matrix in `tenant_authorization.py`.
- The function returns the internal principal ID only after authorization succeeds.

## Not yet implemented

- No Gateway route is wired to this helper.
- No resource store has tenant/owner columns or tenant-scoped repository methods yet.
- No legacy resource is assigned to a tenant.
- No list/get/events/logs/artifact/download/cancel/resume endpoint is enabled under tenant authority.
- No worker lease or background execution authorization is changed.
- No production DB, live data, secret, cloud resource, or deployment is touched.

## Required next gates

1. Complete a full inventory of resource stores and access paths.
2. Design additive ownership migrations with verified backup, restore rehearsal, legacy quarantine, and rollback.
3. Add tenant-scoped SQL repository methods; never fetch a resource by ID alone.
4. Apply the helper inside the same transaction as each protected resource operation.
5. Add adversarial HTTP tests for cross-tenant reads, writes, enumeration, artifact access, logs, job control, and worker leases.
6. Keep route integration disabled until every relevant access path is covered and audited.
