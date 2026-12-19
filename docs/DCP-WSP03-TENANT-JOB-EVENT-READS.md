# WSP-03 follow-up — Tenant-scoped Job child reads

**Status:** Implementation candidate; exact-head CI and review pending. The current branch covers job collection/detail, artifact-list, logs, events, and preview list/status/content reads; session revalidation is not accepted until exact-head checks and independent security review complete.  
**Parent:** #234 Gateway and Local Auth Proxy authorization coverage  
**Related acceptance:** #235 adversarial HTTP tests; #236 revocation and concurrency races

## Route and authority

OIDC identity v2 child reads are handled only under the authenticated tenant-scoped JobOwner path. The Gateway applies canonical session/membership revalidation to `GET /api/jobs` before collection enumeration, to `GET /api/jobs/{job_id}` after parent ownership lookup, and to child reads `GET /api/jobs/{job_id}/artifacts`, `/logs`, `/events`, `/previews`, `/previews/{runtime_id}`, and `/previews/{runtime_id}/content/{path}`:

1. Derives `JobOwner.tenant(tenant_id, principal_id)` from the verified OIDC session; browser-supplied owner, principal or tenant selectors are not accepted.
2. Resolves the parent Job with `JobStore.get_for_owner` before accessing child data.
3. Returns the same non-disclosing 404 for a missing Job and a Job owned by another tenant.
4. Revalidates the canonical durable session and current membership before collection enumeration, after parent ownership succeeds for detail/child routes, and immediately before the allow audit plus protected read. A revoked/changed session or role is denied with audited 401; unavailable session authority is denied with audited 503.
5. Records an actor-attributed `jobs.read` / `previews.read` authorization decision with `resource_owner_verified=true` before returning child records.
6. Uses `JobStore.logs_for_owner`, `JobStore.events_for_owner`, tenant-scoped `ArtifactStore.list_for_job`, and parent-job-bound PreviewManager operations.
7. Fails closed with 503 if the authorization audit cannot be persisted.

Legacy non-OIDC Owner/Operator behavior remains separate. This does not grant a Dashboard user access to Runner credentials, other tenants' jobs, or provider APIs.

## Tests

- An authenticated member can read events and previews for a Job in their tenant.
- A foreign tenant Job's events/previews return non-disclosing 404 and a denied audit event.
- Audit-store failure returns 503 and does not call the scoped child query.
- The current PR #399 branch revokes membership after parent ownership lookup for `/logs` and `/events`; each request returns audited 401 and neither child-record reader is called.
- For preview list/status/content, revoke-after-parent-lookup returns audited 401 and never calls `PreviewManager.list_for_job`, `status`, or `get_content`.
- Session-store unavailability at the post-parent revalidation point returns audited 503 before a child-record or PreviewManager read.
- Tenant-role downgrade after successful parent ownership lookup returns audited 401 before `/logs`, `/events`, preview list, preview status, or preview content reads even while the session remains active.
- The `/api/jobs` collection is revalidated before list enumeration; `/api/jobs/{job_id}` detail is revalidated after parent lookup, so an active-session tenant-role change is denied before collection listing or detail serialization. Session-store unavailability at either boundary returns audited 503 before collection or detail data is returned.
- Regression anchors added on the PR branch: `test_oidc_job_logs_and_events_recheck_membership_after_parent_lookup`, `test_oidc_job_logs_and_events_fail_closed_when_revalidation_store_is_unavailable`, `test_oidc_preview_reads_recheck_membership_after_parent_lookup`, and `test_oidc_preview_reads_fail_closed_when_revalidation_store_is_unavailable`.
- `test_oidc_child_reads_reject_membership_role_change_after_parent_lookup` verifies active-session role change across logs/events/previews.
- `test_oidc_job_collection_and_detail_reads_revalidate_tenant_role` verifies role change before collection listing and after detail parent lookup.
- `test_oidc_job_collection_and_detail_fail_closed_when_session_store_unavailable` verifies 503 and zero collection reads after the second canonical session lookup fails.

The tests use the existing disposable JobStore, signed OIDC test session and ephemeral HTTP server. No production data or identity database is modified.

## Limits and downstream gates

This route slice does not close the full #234 route matrix. It does not replace #235's adversarial path/body/query/header/resource substitution matrix or #236's membership-revocation/lease-fencing races. Runner-side execution and artifact publication still require the current JobOwner, tenant grant and worker lease checks from #239. The PR must pass exact-head CI and post-merge verification before the route is considered accepted.
