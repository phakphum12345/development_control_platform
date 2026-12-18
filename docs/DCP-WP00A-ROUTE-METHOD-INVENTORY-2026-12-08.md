# WP00-A — Gateway and Local Auth Proxy Route/Method Inventory

**Status:** Current source inventory / partial authorization trace; not final acceptance.  
**Baseline:** main@b908f35daec496a6ed40d80fffcce1a35bbcee17.

Source blobs:
- tools/cloud_gateway/server.py — 7789f77bae2c183d17e9095ec8c21f14b16a21e8 (1,983 lines)
- tools/local_auth_proxy.py — 23fd3e72c197a36b48bd9d103c968978af770358 (1,003 lines)
- schemas/cloud-runner-gateway.openapi.yaml — 0ac5c35fdc91fab8a92f085489b420ed4ce66faf (570 lines)

A related test-file reference means the suite exists; it does not prove every route/method is exercised. UNKNOWN/GAP is not PASS.

## 1. Authority classes

| Class | Source | Boundary |
|---|---|---|
| Signed Dashboard Proxy identity | self.proxy_identity() | Subject, role, session and signed request claims; mutating routes also check same-origin and CSRF. |
| Gateway Bearer authority | self.authorized() | Gateway API bearer credential; distinct from Proxy identity and Runner credentials. |
| Runner worker identity | self.runner_identity() | Runner credential resolves a worker; job operations bind to job/worker lease state. |
| Public health | No identity | Health-only response; no sensitive configuration. |

Do not trust request-supplied tenant, subject, role, worker ID or resource ID as proof of membership/ownership. /api/*, /v1/runner/* and /v1/runners/* are separate authority domains.

## 2. Gateway GET inventory

Source: tools/cloud_gateway/server.py::do_GET.

| Route family | Lines | Principal / role | Store and ownership boundary | Related tests | Status |
|---|---:|---|---|---|---|
| /healthz | 389–393 | Public | Health payload only | tests/test_cloud_gateway.py | Implemented; keep non-sensitive. |
| /api/automation/tasks | 358–374 | Proxy Owner | WorkerTaskStore read; no tenant-owned resource predicate | tests/test_cloud_gateway.py | Owner gate; tenant/read-audit proof incomplete. |
| /api/recon/* | 376–387 | Proxy Owner/Operator | Recon/preflight services | tests/test_cloud_gateway_preflight.py; tests/test_live_gateway_preflight.py | Role gate; per-route audit mapping incomplete. |
| Document workflow grants/target/proposal | 394–419 | Proxy Owner | Project/path-scoped store; no canonical tenant owner on project | tests/test_document_workflow_gateway.py; tests/test_cloud_gateway.py | Project scope exists; tenant owner UNKNOWN. |
| Local projects/roots/project ID | 421–455 | Proxy Owner | LocalProjectRegistry local JSON registry; no subject/tenant owner in record | tests/test_cloud_gateway_local_projects.py; tests/test_local_project_registry.py | Single-user local scope only until owner binding defined. |
| Terminal templates/events | 456–485 | Proxy Owner/Operator | TerminalTemplateStore; actor/source-SHA event; imported templates inert | tests/test_cloud_gateway_terminal_templates.py | Actor/audit evidence; shared visibility policy remains. |
| Jobs/detail/logs/events/artifact list | 487–581 | Proxy Owner/Operator | JobStore global ID/list/log/event lookups; no canonical tenant owner on job root | tests/test_cloud_gateway_job_control.py; tests/test_cloud_gateway_artifacts.py | Tenant isolation GAP (#233–#235). |
| Job previews/content | 521–554 | Proxy Owner only | Global job lookup + PreviewManager by job/runtime | tests/test_cloud_gateway_job_control.py | Owner gate; tenant/resource owner UNKNOWN. |
| /api/runners | 583–589 | Proxy Owner/Operator | RunnerRegistry global worker inventory | tests/test_cloud_gateway_runner_registry.py | Platform registry; tenant visibility must be explicit. |
| Infrastructure gates | 591–599 | Proxy Owner/Operator | Global platform safety gates; actor audit on mutation | tests/test_cloud_gateway_infrastructure_gates.py | Global control, not tenant-owned resource. |
| Infrastructure list/detail/events | 601–631 | Proxy Owner/Operator | InfrastructureManager global resource ID; no tenant context in call sites | tests/test_cloud_gateway_infrastructure_api.py; tests/test_cloud_gateway_infrastructure.py | Tenant/resource ownership UNKNOWN. |
| Artifact download | 633–661 | Proxy Owner/Operator | ArtifactStore global open(artifact_id); no caller-scoped parent-job check before stream | tests/test_cloud_gateway_artifact_download.py; tests/test_cloud_gateway_artifacts.py | Known ownership GAP (#233–#235). |
| /v1/runner/{job_id}/{action} | 663–700 | Runner credential | JobStore worker/lease checks | tests/test_runner_agent_gateway_e2e.py; tests/test_cloud_gateway_runner_terminal_grant.py | Worker/job binding exists; tenant inherited from job still needs proof. |
| Auth session, GitHub reads, cloud-runner status/list/detail | 702–779 | Proxy authenticated; repository authorizer for GitHub reads | OIDC/Proxy identity; cloud-runner IDs globally addressed | tests/test_cloud_gateway_proxy_authorization.py; tests/test_cloud_gateway.py; tests/test_cloud_gateway_runtime.py | Authentication gates present; cloud tenant ownership UNKNOWN. |
| /v1/runners/{id} | 782–790 | Gateway Bearer | GatewayService.get(id); public projection omits credentials/tokens | tests/test_cloud_gateway.py has POST/auth/replay but no GET case | Handler IMPLEMENTED; runtime GET gap #266. |

## 3. Gateway POST inventory

Source: tools/cloud_gateway/server.py::do_POST.

| Route family | Lines | Principal / request controls | Store / side effect | Related tests | Status |
|---|---:|---|---|---|---|
| /api/automation/tasks/plan | 916–963 | Proxy Owner; same-origin + CSRF | Verifies source SHA/queue; planning only, no execution | tests/test_cloud_gateway.py | Dry-run boundary tested; task tenant ownership unresolved. |
| /api/terminal/jobs | 965–1061 | Proxy Owner; same-origin + CSRF; idempotency | Subject/session/project/workspace-bound grant and job | tests/test_terminal_grants.py; tests/test_cloud_gateway_runner_terminal_grant.py | Domain binding/revocation tested; not general tenant isolation. |
| Terminal grant revoke/authorize | 1063–1110 | Proxy Owner; same-origin + CSRF | Subject-aware issue/revoke | tests/test_terminal_grants.py | Grant scope/revocation tests exist. |
| Document workflow grant/revoke/propose/approve | 1112–1178 | Proxy Owner; same-origin + CSRF; actor passed | Project/path store; actor event persisted | tests/test_document_workflow_gateway.py; tests/test_cloud_gateway.py | Project scope/actor evidence; tenant owner UNKNOWN. |
| Infrastructure gate set | 1180–1204 | Proxy Owner; same-origin + CSRF | Global gate store; actor audit | tests/test_cloud_gateway_infrastructure_gates.py | Platform safety gate, not resource tenancy. |
| Terminal template review/import | 1206–1261 | Proxy Owner; same-origin + CSRF; source SHA/confirmation | Actor/source-SHA event; approved import remains inert | tests/test_cloud_gateway_terminal_templates.py | Audit/inertness tested. |
| Terminal command preview | 1263–1301 | Proxy Owner/Operator; same-origin + CSRF | Typed preview only | tests/test_cloud_gateway_terminal_templates.py | No execution permission implied. |
| Infrastructure create/action | 1303–1350 | Proxy Owner/Operator; same-origin + CSRF; provisioning gates | Global resource ID; budget/provider gates | tests/test_cloud_gateway_infrastructure_api.py | Tenant ownership UNKNOWN; live provisioning remains OFF unless authorized. |
| Jobs/create/preview/resume/cancel | 1351–1499 | Proxy Owner/Operator; same-origin + CSRF; Owner-only sub-actions | Global JobStore; local-folder jobs add project/snapshot checks | tests/test_cloud_gateway_job_control.py; tests/test_cloud_gateway_local_projects.py | Lifecycle tests exist; tenant-scoped store prerequisite remains. |
| Runner register/enroll/ping/claim/heartbeat/checkpoint/logs/finish/artifacts | 1501–1635 | Runner credential | RunnerRegistry + JobStore worker/lease binding | tests/test_cloud_gateway_runner_registry.py; tests/test_runner_agent_gateway_e2e.py; tests/test_cloud_gateway_runner_terminal_grant.py | Worker is not tenant owner; tenant inherits from verified job. |
| Runner drain/enable | 1637–1659 | Proxy Owner; same-origin + CSRF | Platform RunnerRegistry admin | tests/test_cloud_gateway_runner_registry.py | Platform admin operation; shared-mode boundary must be explicit. |
| POST /api/cloud-runners | 1660–1696 | Proxy Owner; same-origin + CSRF; provisioning, cloud gate, provider budget and circuit-breaker checks | GatewayService.create; provider lifecycle and idempotency | tests/test_cloud_gateway_runtime.py; tests/test_cloud_gateway_budget_lifecycle.py; tests/test_cloud_gateway_infrastructure_api.py | Paid/cloud provisioning remains OFF by default; tenant owner of cloud resource remains UNKNOWN. |
| POST /v1/runners | 1697–1712 | Gateway Bearer | GatewayService.create; policy/budget/idempotency | tests/test_cloud_gateway.py; tests/test_cloud_gateway_budget_lifecycle.py | Separate provisioning API; default-deny safety required. |

## 4. Gateway DELETE inventory

Source: tools/cloud_gateway/server.py::do_DELETE.

| Route family | Lines | Principal / request controls | Store / side effect | Related tests | Status |
|---|---:|---|---|---|---|
| Job preview stop | 1715–1732 | Proxy Owner; same-origin + CSRF | Parent job + PreviewManager stop | tests/test_cloud_gateway_job_control.py | Tenant/resource ownership unproven. |
| Infrastructure delete | 1734–1755 | Proxy Owner; same-origin + CSRF | InfrastructureManager global ID | tests/test_cloud_gateway_infrastructure_api.py | Tenant ownership GAP. |
| Cloud-runner terminate | 1757–1776 | Proxy Owner; same-origin + CSRF | GatewayService.terminate | tests/test_cloud_gateway_runtime.py; tests/test_cloud_gateway_budget_lifecycle.py | Tenant owner UNKNOWN. |
| /v1/runners/{id} | 1777–1800 | Gateway Bearer | GatewayService.terminate | tests/test_cloud_gateway.py has POST lifecycle but lacks full GET/DELETE HTTP coverage | Handler IMPLEMENTED; method-specific test gap. |

## 5. Local Auth Proxy inventory

Source: tools/local_auth_proxy.py (1,003 lines). Proxy routes are a separate browser/session boundary; they do not replace Gateway authorization.

| Method / route family | Lines | Behavior | Related tests | Status |
|---|---:|---|---|---|
| GET health/session, jobs/logs/previews, artifact download/range, GitHub, infrastructure/cloud-runner/local-project reads | 548–696 | Session-bound browser routes; signs/forwards Gateway headers for protected reads; static assets separate | tests/test_local_auth_proxy.py; tests/test_local_auth_proxy_project_routes.py; tests/test_cloud_gateway_proxy_authorization.py | Route-family tests exist; Gateway owner/tenant and denial-side-effect proof remains. |
| POST login/logout, job lifecycle, preview start, gate changes, cloud-runner create, Terminal template actions, infrastructure lifecycle, Runner control | 712–906 | Browser session + CSRF/origin checks; signed Gateway forwarding | tests/test_local_auth_proxy.py; tests/test_local_auth_proxy_project_routes.py; tests/test_local_auth_proxy_workflow_contract.py | Proxy controls tested at family level; full DOM/API/method crosswalk remains open. |
| DELETE preview stop, infrastructure delete, cloud-runner terminate | 907–938 | Session-bound signed forwarding + CSRF/origin | tests/test_local_auth_proxy.py; tests/test_local_auth_proxy_project_routes.py | Method-specific tenant/negative coverage remains #234/#235. |

## 6. Cross-cutting store/ownership findings

| Store/domain | Evidence | Remaining classification |
|---|---|---|
| JobStore + events/logs | Lifecycle, worker and lease state; child rows relate to job | No canonical tenant owner on job root; global ID/list reads are GAP (#233). |
| ArtifactStore | Hash/size/integrity, job/worker refs; upload validates active lease | Global artifact ID open/get; no caller-scoped parent-job owner check before download (#233–#235). |
| InfrastructureStore/Manager | Lifecycle and audit data; global resource IDs | No canonical tenant owner visible in inspected schema/calls; UNKNOWN. |
| DocumentWorkflowStore | Project/path scope, actor/event persistence, idempotency/conflict | Project ID is not canonical tenant owner; shared-mode boundary UNKNOWN. |
| TerminalGrantStore | Subject/session/project/workspace/job/worker binding, revocation and single-consumer race tests | Domain-specific binding; do not generalize to JobStore/ArtifactStore. |
| TerminalTemplateStore | Actor/source-SHA events; approved templates remain disabled | Shared catalog/tenant visibility policy must be explicit. |
| InfrastructureGateStore | Actor audit and readiness checks | Global platform gates, not tenant-owned resources. |
| LocalProjectRegistry | Local UUID/path/snapshot registry and path checks | No explicit tenant/subject owner; single-user local scope pending design. |
| RunnerRegistry/Scheduler | Worker identity, eligibility and lease mechanics | Worker is execution principal, not owner; job tenant must be inherited from verified job. |
| GatewayService RunnerStore | Lifecycle, idempotency and audit | Bearer API has global runner IDs; define platform-owner vs tenant-owned resource kind. |

## 7. Gaps and next actions

1. #233: tenant-first JobStore/ArtifactStore/InfrastructureStore APIs and immutable ownership roots; quarantine ambiguous legacy rows.
2. #234: integrate canonical identity/membership and tenant-scoped repositories into every protected Gateway/Proxy method; audit success and denial at transaction boundary.
3. #235: two-tenant HTTP substitution tests for job, logs, events, artifact list/download/range, preview, infrastructure, document workflow and Runner controls; assert non-disclosure and no unauthorized side effects.
4. #236: define revocation/stream serialization and lease-generation fencing races.
5. #266: GET /v1/runners/{id} handler exists but lacks runtime HTTP tests for existing/unknown/malformed IDs, redaction and no provider mutation; DELETE also needs method-specific coverage.
6. #231/#242: complete Dashboard static and dynamic DOM action → handler → API → method → principal → owner predicate → store → audit → test mapping, with browser evidence. WP00-B records 24 views after Work Playlist integration; that is not full action coverage.
7. Complete test collection/runtime/skip/fixture and workflow mapping. A related test filename alone is not acceptance evidence.

## 8. Safety and acceptance boundary

Read-only source inventory only. No live HTTP service, database mutation, Runner enrollment, cloud provisioning, Terminal execution or production readiness is implied. UNKNOWN/GAP remains non-PASS until implementation and adversarial evidence exist. #231 remains IN_PROGRESS; #232 remains gated.


---

## Current-main correction — GET /v1/runners/{id} runtime acceptance (2026-12-19)

The historical 2026-12-08 row above is superseded for runtime-test status by the current-main evidence below. The original finding correctly identified a handler but its test-gap statement is no longer current.

- Handler: `tools/cloud_gateway/server.py::do_GET` handles the `/v1/runners/{id}` Gateway-Bearer route and returns the allowlisted `GatewayService.public` projection.
- Runtime HTTP tests: `tests/test_cloud_gateway.py::HTTPTests` now covers unauthenticated 401; an existing runner 200 with the exact public field set; exclusion of provider IDs, registration/API tokens and secret fields; unknown ID 404; malformed extra path segment 400; and no create/terminate/state/audit mutation on GET (provider status read is distinguished).
- Validation: this test file is present on `main@cfda97f413deab9309460e801d462f8403fa078e`. The post-merge `Validate Control Plane` workflow run `50372597096` completed SUCCESS; its validation job completed all steps successfully. The four post-merge workflows for that main commit completed 4/4 SUCCESS.
- Classification: **IMPLEMENTED / TESTED on hosted CI**. This does not imply local Windows target-host acceptance or per-tenant authorization of the separate Dashboard/Proxy surfaces.


## Current-main correction — OIDC POST /api/jobs authorization audit (2026-12-19)

The earlier POST row is supplemented by the current implementation evidence in PR #365:

- OIDC tenant submissions resolve the verified session tenant and apply the `jobs.submit` action check.
- The route now appends a durable `jobs.submit` allow/deny authorization decision before calling `JobStore.create`.
- Repository access and immutable commit verification are required; audit append failure returns 503 with no JobStore create.
- The resulting job is created with `JobOwner.tenant(tenant_id, principal_id)` and actor/issuer/audience provenance in the JobStore event.

**Not accepted yet:** `service.tenant_repository_authorizer` is not wired by `server.main`; it exists only as a guarded injection point and in tests. Consequently production OIDC job submission remains fail-closed until the canonical tenant-to-repository grant resolver and revocation/transaction acceptance are implemented. The platform GitHub App installation allowlist is not a tenant grant.
