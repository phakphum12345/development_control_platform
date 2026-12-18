# WSP-04 — OIDC tenant selector substitution test slice

**Status:** Candidate test slice; exact-head CI and post-merge verification pending  
**Parent:** #235 adversarial HTTP and cross-tenant negative test suite  
**Related:** #234 Gateway authorization; #236 revocation and concurrency

## Threat boundary

An OIDC request's principal and tenant scope are derived from the signed identity headers and the server-side durable session/membership lookup. Query parameters and unrelated caller-supplied headers are not authorization inputs. A request must not switch identity by adding tenant, principal, actor or worker selectors.

## Covered HTTP cases

`tests/test_cloud_gateway_tenant_selector_substitution.py` reuses the existing disposable two-tenant HTTP fixture and sends signed OIDC requests with conflicting values in:

- Query selectors: `tenant_id`, `principal_id`, `owner_tenant_id` and `worker_id`.
- Untrusted headers: `X-DCP-Tenant`, `X-DCP-Tenant-ID`, `X-DCP-Principal`, `X-DCP-Principal-ID`, `X-DCP-Actor-Principal-ID` and `X-DCP-Worker-ID`.

The collection test proves the caller receives only its tenant's job and that the allow audit retains the server-resolved principal and tenant. The foreign-job detail, logs, events and preview list/status/content tests send the *foreign resource owner's* tenant/principal selectors alongside conflicting signed-path-bound untrusted headers. Each case requires a non-disclosing 404, a deny audit for the actual signed caller/tenant, and unchanged foreign job state; logs/events prove their owner-scoped child query is not invoked, and preview tests prove the preview manager is never called.

The fixture uses temporary SQLite stores, a loopback HTTP server and synthetic identity/session records. No external GitHub/provider call, production database or host operation is used.

## Acceptance limits

This is one #235 path/query/header substitution slice, not the complete protected-route matrix. Artifact HEAD/range/upload, SSE, preview cookie revocation, document workflows, local project path/symlink defenses, infrastructure ownership and Runner lease revocation remain separate route/test cases. #236 still owns the serialized membership/lease races; #239 owns Runner execution-time grant and worker-generation checks.
