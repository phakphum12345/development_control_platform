# WP00-A — Gateway and Local Auth Proxy route/method trace (main@8800e90, 2026-12-08)

**Issue:** #231  
**Baseline:** `main@8800e90e941ef8179cb94274bb2b5fc2a5da0856`  
**Status:** PARTIAL source trace; not route acceptance or tenant-isolation proof.

## 1. Source anchors

| Source | Exact blob SHA | Lines |
|---|---|---:|
| `tools/cloud_gateway/server.py` | `56606cb90ed78d28602ce1d31136fc579dddc293` | 2,099 |
| `tools/local_auth_proxy.py` | `1d6523915db66b1ddb55cb5dad57edf37b043c3f` | 1,004 |
| `schemas/cloud-runner-gateway.openapi.yaml` | `0ac5c35fdc91fab8a92f085489b420ed4ce66faf` | 570 |

Gateway dispatch methods: `do_GET` lines 407–969, `do_POST` lines 971–1768, `do_DELETE` lines 1770–1832. Local Auth Proxy dispatch: `do_GET` 547–709, `do_POST` 711–905, `do_DELETE` 906–944.

## 2. Authority classes — do not conflate

| Authority | Source | Intended boundary |
|---|---|---|
| Dashboard Proxy identity | `proxy_identity()` / signed verifier | Subject, role, session and signed request claims. Mutations also require same-origin + CSRF. |
| Local Auth Proxy browser session | `require_session()`, session cookie and CSRF | Browser boundary; forwards allowed API requests to Gateway with session-bound signed identity. |
| Runner worker identity | `runner_identity()` | Runner credential resolves a worker; job operations require worker/lease checks. |
| Gateway Bearer authority | `authorized()` | Separate server-to-server /v1/runners authority; not Dashboard Proxy identity. |
| Public health | No identity | Health-only response; must not disclose secrets or sensitive configuration. |

Client-supplied tenant, subject, role, worker ID or resource ID is not proof of ownership. The `/api/*`, `/v1/runner/*` and `/v1/runners/*` surfaces are separate authority domains.

## 3. Gateway GET inventory

| Route / method | Handler lines | Auth / role | Service or store | Test anchors | Classification |
|---|---:|---|---|---|---|
| `GET /healthz` | 440–444 | Public | health/settings projection | `tests/test_cloud_gateway.py` | Public health only; verify no sensitive config. |
| `GET /api/automation/tasks` | 409–426 | Proxy Owner | WorkerTaskStore.list_recent(200) | `tests/test_cloud_gateway.py` | Durable planning-only; execution_enabled false. |
| `GET /api/recon/*` | 427–439 | Proxy Owner/Operator | `fetch_recon_resource` | `tests/test_cloud_gateway_preflight.py`, `tests/test_live_gateway_preflight.py` | Source-backed recon read; per-resource policy still needs route tests. |
| `GET /api/document-workflow/grants`, `/target`, `/proposals/{uuid}` | 445–470 | Proxy Owner | DocumentWorkflowStore | `tests/test_document_workflow_gateway.py`, `tests/test_cloud_gateway.py` | Project/path scope and actor events exist in store; no canonical tenant owner passed by handler. |
| `GET /api/local-projects`, `/roots`, `/{uuid}` | 472–506 | Proxy Owner | LocalProjectRegistry | `tests/test_cloud_gateway_local_projects.py` | Local single-user registry; subject/tenant owner binding not visible in records. |
| `GET /api/terminal/templates`, `/templates/{custom-id}/events` | 507–537 | Proxy Owner/Operator | TerminalTemplateStore + built-in catalog | `tests/test_cloud_gateway_terminal_templates.py`, `tests/test_cloud_gateway_infrastructure_api.py` | Imported templates remain inert; decide catalog/global vs tenant visibility explicitly. |
| `GET /api/jobs`, `/{uuid}`, `/{uuid}/logs`, `/{uuid}/events`, `/{uuid}/artifacts` | 538–633 | Proxy Owner/Operator | JobStore; ArtifactStore.list_for_job | `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_artifacts.py` | Global ID/list reads; no caller/tenant owner predicate in inspected call sites. |
| `GET /api/jobs/{uuid}/previews[/{runtime}[/content/{path}]]` | 572–606 | Proxy Owner only | JobStore + PreviewManager | `tests/test_cloud_gateway_infrastructure_api.py`, `tests/test_local_auth_proxy.py` | Owner role and parent job existence; tenant/resource ownership still unproven. |
| `GET /api/runners` | 634–641 | Proxy Owner/Operator | RunnerRegistry.list_workers | `tests/test_cloud_gateway_runner_registry.py` | Platform registry; visibility is global and should be explicitly classified. |
| `GET /api/infrastructure/gates` | 642–651 | Proxy Owner/Operator | InfrastructureGateStore | `tests/test_cloud_gateway_infrastructure_api.py` | Global platform safety gates with actor audit on mutation. |
| `GET /api/infrastructure[/{uuid}[/events]]` | 652–683 | Proxy Owner/Operator | InfrastructureManager + store | `tests/test_cloud_gateway_infrastructure_api.py` | Global resource IDs; no tenant/resource owner argument in inspected calls. |
| `GET /api/artifacts/{id}/download` | 684–713 | Proxy Owner/Operator | ArtifactStore.open(id) | `tests/test_cloud_gateway_artifact_download.py`, `tests/test_cloud_gateway_artifacts.py` | **Known ownership gap:** global artifact ID opens/streams without caller-scoped parent-job ownership check. |
| `GET /v1/runner/{job_id}/workspace-cleanup-status` | 714–752 | Runner credential | JobStore | `tests/test_runner_agent_gateway_e2e.py`, `tests/test_cloud_gateway_runner_terminal_grant.py` | Worker/job binding and terminal-state/lease checks present; tenant ownership is inherited but not proven by current store model. |
| `GET /api/auth/session` | 753–762 | Authenticated Proxy identity | signed verifier | `tests/test_cloud_gateway.py`, `tests/test_cloud_gateway_proxy_authorization.py` | Returns subject/role and CSRF token; verify disclosure boundaries. |
| `GET /api/github/repositories`, `/{owner}/{repo}/refs`, `/commits/{sha}`, `/projects/{sha}` | 763–817 | Authenticated Proxy identity; repository access checks | Gateway service / GitHub App | `tests/test_cloud_gateway.py`, `tests/test_cloud_gateway_local_projects.py` | Repository authorization is separate from tenant resource ownership. |
| `GET /api/cloud-runners/status`, `/`, `/{id}` | 818–837 | Proxy Owner/Operator | GatewayService | `tests/test_cloud_gateway_runtime.py`, `tests/test_cloud_gateway_proxy_authorization.py` | Role-gated global provider inventory; paid provisioning remains separately gated. |
| `GET /v1/runners/{id}` | 838–869 | Gateway Bearer | GatewayService.get(id) | `tests/test_cloud_gateway.py` | Handler implemented; HTTP GET test coverage is incomplete (#266). |

## 4. Gateway POST inventory

| Route / method | Handler lines | Auth / request controls | Service or store | Test anchors | Classification |
|---|---:|---|---|---|---|
| `POST /api/automation/tasks/plan` | 973–1021 | Proxy Owner; same-origin + CSRF; exact fields/source SHA | verify_playlist_queue + WorkerTaskStore.enqueue | `tests/test_cloud_gateway.py` | Planning-only; does not execute tasks. |
| `POST /api/terminal/jobs` | 1022–1119 | Proxy Owner; same-origin + CSRF; Idempotency-Key; session-scoped key | TerminalGrantStore + LocalProjectRegistry + JobStore | `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_local_projects.py`, `tests/test_terminal_grants.py` | Grant/workspace/snapshot bound; execution remains disabled unless trusted catalog/gate permits. |
| `POST /api/terminal/grants/{uuid}/revoke`, `/authorize` | 1120–1168 | Proxy Owner; same-origin + CSRF | TerminalGrantStore + issue_terminal_grant | `tests/test_terminal_grants.py`, `tests/test_cloud_gateway_local_projects.py` | Subject/session/project/workspace binding and revocation tests exist. |
| `POST /api/document-workflow/grants`, `/grants/{id}/revoke`, `/proposals`, `/proposals/{id}/approve` | 1169–1236 | Proxy Owner; same-origin + CSRF; actor subject | DocumentWorkflowStore | `tests/test_document_workflow_gateway.py` | Project/path grants and actor events exist; tenant owner boundary still needs proof. |
| `POST /api/infrastructure/gates/{gate}` | 1237–1262 | Proxy Owner; same-origin + CSRF; confirmation/readiness | InfrastructureGateStore | `tests/test_cloud_gateway_infrastructure_api.py` | Global gate with persisted actor audit. |
| `POST /api/terminal/templates/{custom-id}/review`, `/templates/import` | 1263–1319 | Proxy Owner; same-origin + CSRF; source SHA/confirmation | TerminalTemplateStore | `tests/test_cloud_gateway_terminal_templates.py` | Import/review events audited; approval does not make template executable. |
| `POST /api/terminal/commands/preview` | 1320–1359 | Proxy Owner/Operator; same-origin + CSRF | typed template preview | `tests/test_cloud_gateway_terminal_templates.py`, `tests/test_cloud_gateway_infrastructure_api.py` | Preview only; no execution authority implied. |
| `POST /api/infrastructure`, `/{uuid}/{start,stop,restart}` | 1360–1407 | Proxy Owner/Operator; same-origin + CSRF; non-fake provider requires VM gate | InfrastructureManager | `tests/test_cloud_gateway_infrastructure_api.py` | Global resource operations; no tenant owner predicate visible. Fake provider tests do not authorize live provisioning. |
| `POST /api/jobs` | 1408–1527 | Proxy Owner/Operator; same-origin + CSRF; Local Folder Owner-only; repository authorization + immutable commit resolution | JobStore + LocalProjectRegistry | `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_local_projects.py` | Creation policy exists; canonical tenant owner is not attached to generic JobStore row. |
| `POST /api/jobs/{uuid}/previews` | 1422–1459 | Proxy Owner only; same-origin + CSRF; Next runtime requires explicit code-execution confirmation | PreviewManager + JobStore | `tests/test_cloud_gateway_infrastructure_api.py`, `tests/test_local_auth_proxy.py` | Parent job and runtime checks exist; tenant ownership still unproven. |
| `POST /api/jobs/{uuid}/resume`, `/cancel` | 1528–1557 | Proxy Owner only; same-origin + CSRF; exact resume confirmation | JobStore | `tests/test_cloud_gateway_job_control.py`, `tests/test_local_auth_proxy_project_routes.py` | Owner lifecycle controls; caller-scoped tenant ownership absent from inspected store API. |
| `POST /v1/runner/register`, `/enroll`, `/ping`, `/claim`, `/{job}/terminal-grant`, `/artifacts`, `/{job}/{heartbeat,checkpoint,logs,finish}` | 1558–1693 | Runner credential; worker and lease-generation checks | RunnerRegistry/Scheduler + JobStore + TerminalGrantStore + ArtifactStore | `tests/test_cloud_gateway_runner_registry.py`, `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_artifacts.py`, `tests/test_terminal_grants.py` | Worker/lease fencing exists; tenant authority must be inherited from verified job and tested end-to-end. |
| `POST /api/runners/{id}/drain`, `/enable` | 1694–1722 | Proxy Owner; same-origin + CSRF | RunnerRegistry | `tests/test_cloud_gateway_runner_registry.py`, `tests/test_local_auth_proxy_project_routes.py` | Platform-wide Runner administration. |
| `POST /api/cloud-runners` | 1723–1753 | Proxy Owner; same-origin + CSRF; owner approval, cloud gate, provider readiness, budget, circuit breaker | GatewayService | `tests/test_cloud_gateway_runtime.py`, `tests/test_cloud_gateway_budget_lifecycle.py` | Paid/cloud provisioning stays OFF absent explicit approved gates. |
| `POST /v1/runners` | 1754–1768 | Gateway Bearer | GatewayService.create | `tests/test_cloud_gateway.py` | Separate provisioning API; default-deny gates required. |

## 5. Gateway DELETE inventory

| Route / method | Handler lines | Auth / request controls | Service or store | Test anchors | Classification |
|---|---:|---|---|---|---|
| `DELETE /api/jobs/{job}/previews/{runtime}` | 1770–1790 | Proxy Owner; same-origin + CSRF | JobStore + PreviewManager.stop | `tests/test_local_auth_proxy.py`, `tests/test_cloud_gateway_infrastructure_api.py` | Preview cleanup; parent job lookup global, tenant ownership unproven. |
| `DELETE /api/infrastructure/{uuid}` | 1791–1813 | Proxy Owner; same-origin + CSRF | InfrastructureManager.delete | `tests/test_cloud_gateway_infrastructure_api.py` | Global resource ID; tenant owner predicate absent from call. |
| `DELETE /api/cloud-runners/{id}` | 1814–1830 | Proxy Owner; same-origin + CSRF | GatewayService.terminate | `tests/test_cloud_gateway_runtime.py` | Global provider ID; tenant ownership unresolved. |
| `DELETE /v1/runners/{id}` | after 1830 | Gateway Bearer | GatewayService.terminate | `tests/test_cloud_gateway.py` | Handler exists; verify HTTP method parity and negative tests. |

## 6. Local Auth Proxy method boundary

Local Auth Proxy is a separate browser/session surface. It enforces same-origin and CSRF on mutating requests, validates query strings and path patterns, and forwards only allowlisted routes to the Gateway.

| Proxy method / routes | Handler lines | Browser/session boundary | Test anchors | Remaining proof |
|---|---:|---|---|---|
| GET `/healthz`, `/api/auth/session`, preview routes, allowlisted dashboard reads, static assets | 547–710 | Session required for protected API; exact route/query allowlists; preview cookies are scoped | `tests/test_local_auth_proxy.py`, `tests/test_local_auth_proxy_project_routes.py` | Ensure every dashboard read action is represented in allowlist and unauthorized requests produce no sensitive read. |
| POST `/api/auth/login`, `/logout` | 711–757 | Same-origin; pre-auth/auth session; CSRF; login rate limit | `tests/test_local_auth_proxy.py` | Browser auth boundary; credential lifecycle review remains separate. |
| POST `/api/jobs`, `/{id}/resume`, `/{id}/cancel`, `/{id}/previews` | 758–824 | Authenticated session + CSRF; exact request body and preview response identity | `tests/test_local_auth_proxy.py`, `tests/test_local_auth_proxy_project_routes.py` | Gateway still owns role/resource authorization; proxy pass-through is not ownership proof. |
| POST infrastructure gates, cloud runners, Terminal template actions, infrastructure lifecycle, Runner drain/enable | 825–905 | Authenticated session + CSRF + same-origin; explicit path and body allowlists | `tests/test_local_auth_proxy_project_routes.py` | Confirm every mutating route has denial-side-effect tests at both Proxy and Gateway layers. |
| DELETE preview stop, infrastructure delete, cloud-runner terminate | 906–944 | Authenticated session + CSRF + same-origin | `tests/test_local_auth_proxy_project_routes.py` | Proxy auth does not replace Gateway owner/tenant predicate. |

## 7. Route-test inventory for this slice

Static test-method scan on the exact main source found the following methods in 13 route-related test files:

| Test file | Test methods | Exact blob SHA |
|---|---:|---|
| `tests/test_cloud_gateway.py` | 22 | `3918cb562a0cdbb0674645be3dbf38480b9be974` |
| `tests/test_cloud_gateway_artifact_download.py` | 4 | `c517e90651313884b9c554223979d5279dd92b5c` |
| `tests/test_cloud_gateway_artifacts.py` | 6 | `cb384763e688753a07b658a1033da2b426c5ab11` |
| `tests/test_cloud_gateway_job_control.py` | 30 | `af6997905e511e16c41c4ffc24769e21a8788688` |
| `tests/test_cloud_gateway_proxy_authorization.py` | 5 | `0a393b7f7bf0eaeb2477b8f2df4c00aa59359f89` |
| `tests/test_cloud_gateway_infrastructure_api.py` | 16 | `57a01fd63c5f36997e6cdaf3da0bb4a3ebd7523b` |
| `tests/test_cloud_gateway_runner_registry.py` | 11 | `669eb0977adf100592b9016f74cc5db252b13058` |
| `tests/test_cloud_gateway_terminal_templates.py` | 8 | `55ce09663698bee2d0eb6f0cf408b19b0a095a73` |
| `tests/test_document_workflow_gateway.py` | 11 | `08f85e87a207adeb55d98a507ad0cd7df7ca0820` |
| `tests/test_cloud_gateway_local_projects.py` | 22 | `eb0048e3e48c76cdceb5322d53de71664598bc7f` |
| `tests/test_terminal_grants.py` | 11 | `eca000ba4e4888dbd5f46c146358cc3a178c9e26` |
| `tests/test_local_auth_proxy.py` | 31 | `d7fcb761a4faa8d85d33fc10a37e56f670aaa50b` |
| `tests/test_local_auth_proxy_project_routes.py` | 21 | `2d1c1c2de3318e755c1a399e5f707e152cd4107b` |

**Static count:** 198 test methods across these 13 files. This is not the runtime executed count, not a route-to-test one-to-one mapping, and not proof that every route/method has positive and negative HTTP coverage.

## 8. Explicit gaps and follow-up work

1. **Tenant ownership:** JobStore, ArtifactStore and InfrastructureManager paths still use global IDs/list operations without canonical tenant/principal owner predicates in inspected call sites. #233–#236 remain the implementation and adversarial-test sequence.
2. **Artifact download:** `GET /api/artifacts/{id}/download` opens by artifact ID alone. Add parent-job resolution and caller/tenant authorization before opening or streaming; add two-tenant substitution, revoked-membership and no-side-effect denial tests.
3. **Jobs:** list/detail/logs/events/previews and lifecycle operations need tenant/resource-owner predicates, not only Owner/Operator role.
4. **Infrastructure and cloud runners:** explicitly decide global platform-admin vs tenant-owned resource semantics; apply the same decision to list/detail/events/create/action/delete.
5. **Runner protocol:** bind every Runner job/artifact action to the verified job's tenant and current worker lease; do not trust Runner-supplied tenant/subject.
6. **Audit:** map authorization success/denial and sensitive reads to durable audit evidence; generic GET/denial audit coverage is not established by this route scan.
7. **API parity:** #266 requires HTTP GET coverage for `/v1/runners/{id}`; ensure GET/DELETE declarations and handlers agree with OpenAPI.
8. **Dashboard crosswalk:** this document covers server route families, not every Dashboard DOM action. Complete DOM action → JS handler → state → API → proxy route → Gateway route → owner predicate → store → audit → test mapping in #231/#242.
9. **Test evidence:** collect/execute tests on exact SHA and separate static methods, unittest collection, runtime execution, skips, fixtures and workflow jobs.

## 9. Safety classification

- No route was invoked and no runtime state was changed during this source audit.
- Source presence and unit tests are not target-host acceptance.
- Cloud provisioning remains disabled absent explicit approval and all gates.
- Terminal templates/execution remain disabled until #240 OS-isolation and process-cleanup acceptance.
- A role check is not a tenant/resource ownership check; UNKNOWN/GAP is not PASS.
