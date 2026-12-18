# WSP-04 — Tenant-scoped artifact download acceptance

**Status:** HTTP acceptance candidate; exact-head CI and review pending  
**Parent:** #235 adversarial HTTP / cross-tenant negative test suite  
**Related:** #234 Gateway authorization; #236 membership and lease concurrency

## Scope

The new `tests/test_cloud_gateway_tenant_artifact_download.py` exercises the existing OIDC tenant artifact download boundary with a real ephemeral HTTP server and disposable JobStore/ArtifactStore instances.

It verifies:
- A tenant administrator can download a build artifact whose parent Job belongs to that tenant, with the expected SHA-256 ETag and actor-attributed allow audit.
- A tenant cannot retrieve another tenant's artifact by changing the artifact resource ID or adding browser-supplied tenant/principal selector headers and query parameters.
- Foreign-tenant GET, HEAD and Range requests all fail with non-disclosing 404 before `ArtifactStore.open` is invoked.
- Audit-store failure returns 503 before the artifact blob is opened.
- An authorized Range request returns only the requested byte interval and a correct Content-Range.

The Gateway derives ownership from the verified OIDC session and resolves the artifact's parent Job through `JobStore.get_for_owner`. The artifact identifier and untrusted request selectors do not confer authority.

## Limits

This is one HTTP route-family slice, not the full #235 adversarial matrix. It does not complete upload authorization, range-stream revocation races, membership suspension races, Runner artifact publication revalidation or all other protected route families. Those remain tracked by #235/#236/#239. No production data, credentials, host settings or deployed service are changed.
