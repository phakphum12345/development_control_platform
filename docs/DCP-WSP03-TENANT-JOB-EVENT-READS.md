# WSP-03 follow-up — Tenant-scoped job event reads

**Status:** Implementation candidate; exact-head CI and review pending  
**Parent:** #234 Gateway and Local Auth Proxy authorization coverage  
**Related acceptance:** #235 adversarial HTTP tests; #236 revocation and concurrency races

## Route and authority

OIDC identity v2 requests to `GET /api/jobs/{job_id}/events` are handled only under the authenticated tenant-scoped JobOwner path. The Gateway:

1. Derives `JobOwner.tenant(tenant_id, principal_id)` from the verified OIDC session; browser-supplied owner, principal or tenant selectors are not accepted.
2. Resolves the parent Job with `JobStore.get_for_owner` before accessing its event history.
3. Returns the same non-disclosing 404 for a missing Job and a Job owned by another tenant.
4. Records an actor-attributed `jobs.read` authorization decision with `resource_owner_verified=true` before returning events.
5. Calls `JobStore.events_for_owner` so the child-event query itself retains the parent owner predicate.
6. Fails closed with 503 if the authorization audit cannot be persisted.

Legacy non-OIDC Owner/Operator behavior remains separate. This does not grant a Dashboard user access to Runner credentials, other tenants' jobs, or provider APIs.

## Tests

- An authenticated member can read events for a Job in their tenant.
- A foreign tenant Job's events return non-disclosing 404 and a denied audit event.
- Audit-store failure returns 503 and does not call the scoped event query.

The tests use the existing disposable JobStore, signed OIDC test session and ephemeral HTTP server. No production data or identity database is modified.

## Limits and downstream gates

This route slice does not close the full #234 route matrix. It does not replace #235's adversarial path/body/query/header/resource substitution matrix or #236's membership-revocation/lease-fencing races. Runner-side execution and artifact publication still require the current JobOwner, tenant grant and worker lease checks from #239. The PR must pass exact-head CI and post-merge verification before the route is considered accepted.
