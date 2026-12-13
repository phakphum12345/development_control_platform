# WSP-01C.4 — Tenant-Scoped Authorization Contract

**Status:** Draft implementation; pure policy primitive and synthetic tests only. Not integrated into Gateway routes.

## Trust boundary

The authorization helper accepts a typed context that must be assembled by trusted server code after:
1. Verifying the ingress-signed OIDC assertion and exact trusted issuer/audience.
2. Resolving the immutable internal principal from the exact (issuer, subject) pair.
3. Checking principal status, tenant status and active membership from the canonical identity store on every request.
4. Resolving a requested tenant selector against that membership. A tenant ID in a URL/body/header is not proof of membership.

Do not construct this context from browser-provided principal IDs, roles, tenant IDs, owner IDs, or capability lists. The helper itself does not perform authentication or database lookups.

## Explicit action matrix

| Action | viewer | member | contributor | maintainer | tenant_admin |
|---|---:|---:|---:|---:|---:|
| workspace.read | ✓ | ✓ | ✓ | ✓ | ✓ |
| workspace.update | — | — | ✓ | ✓ | ✓ |
| workspace.members.manage | — | — | — | — | ✓ |
| project.read | ✓ | ✓ | ✓ | ✓ | ✓ |
| project.create | — | ✓ | ✓ | ✓ | ✓ |
| project.update | — | — | ✓ | ✓ | ✓ |
| project.delete | — | — | — | ✓ | ✓ |
| jobs.read | ✓ | ✓ | ✓ | ✓ | ✓ |
| jobs.submit | — | ✓ | ✓ | ✓ | ✓ |
| jobs.cancel | — | ✓ | ✓ | ✓ | ✓ |
| artifacts.read | ✓ | ✓ | ✓ | ✓ | ✓ |
| artifacts.delete | — | — | — | ✓ | ✓ |
| audit.read | — | — | — | — | ✓ |

This matrix is an explicit first version and must be reconciled with product-level application grants before route integration. It does not grant platform Owner/Operator, global security administration, cloud provisioning, provider credentials, or production deployment.

## Resource isolation

- Resource tenant must exactly match the server-resolved tenant context.
- Tenant-shared resources use the action matrix.
- Private resources additionally require exact owner principal match, even for tenant_admin.
- Unknown visibility, missing tenant, inactive principal/tenant/membership, unknown role/action, and mismatched tenant fail closed.
- Denial uses a non-enumerating not found result for both absent and out-of-scope resources.

## Scope and exclusions

- No Gateway route or JobStore query is changed in this PR.
- No tenant ID or principal ID columns are added to existing jobs, logs, events, artifacts, projects, runner records, or sessions.
- No historical resource is assigned to a tenant.
- No database is opened, migrated, or modified.
- No OIDC secrets, Cloud, Production, deployment, or live user data are touched.

## Required follow-up before runtime integration

1. Complete target-host store inventory and verified backup/restore rehearsal.
2. Merge identity schema/resolver in dependency order only after user authorization and exact-head required checks.
3. Design additive ownership migration for each resource store, including legacy quarantine and rollback.
4. Add tenant-scoped SQL repository methods; never fetch by resource ID alone.
5. Re-resolve membership/revocation on each request and audit decisions without secrets.
6. Add adversarial HTTP tests for cross-tenant list/get/events/logs/artifact/download/cancel/resume and verify no resource existence leakage.
7. Enable new routes only after all read/write paths and worker lease paths are covered.
