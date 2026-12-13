# WSP-01H — Adversarial Tenant HTTP Test Plan

**Status:** TEST PLAN / NOT RUN — no passing HTTP acceptance is claimed  
**Baseline:** `main@a9407522c8ad9a92411868d9c431d93a94bf1e0e`

## 1. Test environment

Use disposable isolated stores and a local Gateway/Proxy instance. Create Tenant A and Tenant B, separate principals, roles, projects, jobs, workers, leases, events, logs, artifacts and infrastructure resources. Use deterministic fixtures and record exact source SHA, tool versions and workflow IDs. Never use production/user databases or real paid providers.

## 2. Test dimensions

For each route test:
- authenticated and unauthenticated caller;
- active, suspended and revoked membership;
- member/viewer/operator/tenant_admin/owner roles;
- correct and incorrect tenant selector;
- own, shared, foreign, missing and malformed resource IDs;
- GET/HEAD/list/count/search/pagination and all mutation methods;
- normal, expired, revoked and reassigned worker lease;
- CSRF/origin and service audience/scope where applicable.

## 3. Route families

| Family | Required negative cases |
|---|---|
| Tenants/memberships | enumerate tenant, self-grant role, mutate another tenant membership |
| Runners | foreign runner ID, global list leakage, tenant spoof, unauthorized revoke |
| Jobs | get/list/cancel/retry foreign job, duplicate idempotency key, cross-tenant filter |
| Logs/events | foreign job log, SSE/websocket subscription, event cursor replay |
| Artifacts | metadata/HEAD/range/download/preview IDOR, stale worker upload, path traversal |
| Infrastructure | inspect/list/stop/delete foreign resource, idempotency collision |
| Document workflow | foreign project/grant/proposal, revoked grant race |
| Local projects | project ID/path substitution, symlink/traversal, snapshot mismatch |
| Health/metrics | tenant counts, identifiers, labels or resource state leaked |

## 4. Assertions

Every denied request must:
- avoid returning another tenant's data or existence metadata;
- perform no protected state mutation or external side effect;
- produce the documented status/error envelope;
- record a redacted audit event where required;
- preserve response-size and timing behavior within reasonable non-disclosure bounds.

Test side effects with spies/fakes and inspect database rows after every denial. A status code alone is insufficient.

## 5. Required scenarios

1. Tenant B substitutes Tenant A's resource ID in path, body, query and nested reference.
2. Tenant B changes tenant selector and pagination cursor.
3. A revoked member reuses old session, cursor, artifact URL and event subscription.
4. Viewer attempts mutation; member attempts admin action; tenant admin attempts global role grant.
5. Unauthenticated request calls each protected route.
6. Worker accesses another job or uses expired/reassigned lease.
7. Client forges actor, tenant, role, owner, worker or policy fields.
8. Cross-tenant idempotency-key collision.
9. Cross-tenant artifact metadata, range and download.
10. Cross-tenant background cleanup/export/event fan-out.

## 6. Coverage and evidence

Maintain a route-to-test matrix with every route marked PASS/FAIL/SKIPPED/UNKNOWN. Require negative tests for every protected route, not just representative samples. Capture test reports, sanitized logs, database before/after assertions and exact-head CI evidence. Real target-host and production-like acceptance remain separate.