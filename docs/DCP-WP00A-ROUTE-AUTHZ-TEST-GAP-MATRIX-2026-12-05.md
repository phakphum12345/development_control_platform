# WP00-A — Route-Level Authorization and Test Gap Matrix (2026-12-05)

**Baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`  
**Gateway blob:** `tools/cloud_gateway/server.py` — `91849151083f66ed2b611270f18ce5a34869c98a`  
**Proxy blob:** `tools/local_auth_proxy.py` — `23fd3e72c197a36b48bd9d103c968978af770358`  
**Status:** Source-dispatch review with test-name crosswalk. Not a runtime test execution and not tenant-isolation acceptance.

## Interpretation

- “Role/session present” reports only the explicit handler boundary; it is not a claim of object authorization.
- “No object predicate visible” means the inspected route does not visibly resolve an authenticated principal's tenant/project membership and constrain the requested resource to it.
- Test names below are evidence candidates only. A named test does not establish cross-tenant isolation unless its fixture creates distinct principals/owners and asserts denial before any data or side effect is returned.
- This document does not alter runtime code, authorization, schema, secrets or cloud state.

## 1. GET route families

| Route / Gateway lines | Visible control and operation | Test evidence on current main | Authorization gap / next test |
|---|---|---|---|
| `GET /api/jobs?limit=` and `GET /api/jobs/{job_id}` — 446–470 | Proxy identity; Owner/Operator; `list_recent(limit)` or global `jobs.get(job_id)` | `tests/test_cloud_gateway_job_control.py`; `tests/test_local_auth_proxy_project_routes.py::test_dashboard_job_reads_require_authenticated_session` | No principal/tenant predicate is passed to list/get. Add two-principal fixture; list must exclude other's jobs and guessed foreign ID must deny/not disclose. |
| `GET /api/jobs/{id}/logs` — 471–480 | Owner/Operator; `jobs.logs(job_id,...)` | Job control tests; Proxy read allowlist tests | No visible owner/tenant predicate at route; verify foreign logs cannot be read and malformed/large cursors remain bounded. |
| `GET /api/jobs/{id}/artifacts` — 514–520 | Owner/Operator; checks job exists then `artifacts.list_for_job(id)` | `tests/test_cloud_gateway_artifacts.py`; Proxy bounded-read tests | Existence check is global; no principal-to-job predicate. Add cross-owner list denial and ensure artifact metadata is not disclosed. |
| `GET /api/jobs/{id}/events` — 521–523 | Owner/Operator; `jobs.events(id)` | Job control tests | No visible owner/tenant predicate; add cross-owner event denial. |
| `GET /api/jobs/{id}/previews...` — 477–513 | Owner only; job lookup and preview manager binding by job/runtime ID | `tests/test_cloud_gateway_infrastructure_api.py` preview tests; Proxy preview tests | Owner role is not resource ownership. Add foreign-job status/content denial and no-content-leak assertions. |
| `GET /api/runners` — 542–549 | Owner/Operator; registry list | `tests/test_cloud_gateway_runner_registry.py` | Registry tests cover worker lifecycle/capabilities, not tenant-filtered dashboard listing. Define global-vs-tenant runner visibility and test. |
| `GET /api/infrastructure` and `/{id}`, `/{id}/events` — 560–591 | Owner/Operator; global list, inspect and store events | `tests/test_cloud_gateway_infrastructure_api.py` | No visible tenant/owner predicate on list/inspect/events. Add foreign-resource list/detail/event denial and assert no metadata leakage. |
| `GET /api/artifacts/{id}/download` — 592–621 | Owner/Operator; calls `artifacts.open(artifact_id)` and streams bytes | `tests/test_cloud_gateway_artifact_download.py`; Proxy download tests | **CONFIRMED HIGH PRIORITY SOURCE GAP:** route does not load parent Job or authorize caller against parent before streaming. Existing tests cover owner success, unauthenticated/viewer denial and tamper rejection, not cross-owner denial. |
| `GET /api/document-workflow/*` — 352–377 | Owner; proposal/grant/target lookup | `tests/test_document_workflow_gateway.py` | Project-scoped grants/proposals exist, but handler must prove caller's project/tenant membership for read operations. Add distinct project-owner/principal fixtures. |
| `GET /api/local-projects/{id}` — 380–412 | Owner; UUID syntax and registry lookup | `tests/test_local_auth_proxy_project_routes.py::test_allows_only_project_collection_root_and_uuid_reads` | Test proves bounded route shape, not that an authenticated owner is entitled to a particular project. Add cross-principal project visibility test or document single-user local boundary. |

## 2. POST / DELETE mutation families

| Route / Gateway lines | Visible control and operation | Test evidence on current main | Authorization gap / next test |
|---|---|---|---|
| `POST /api/jobs` — 1261–1364 | Owner/Operator + same-origin + CSRF; GitHub repository authorizer and immutable commit resolver; Local Folder branch is Owner-only and resolves project ID/snapshot | Job control tests; Proxy job-create/session tests | GitHub App repository authorization is distinct from tenant ownership of created Job. Local Project Registry resolution proves approved-root registration, not necessarily caller membership. Add explicit principal/project binding tests. |
| `POST /api/jobs/{id}/resume` — 1365–1387 | Owner + same-origin + CSRF + explicit confirmation; global `resume_unknown(job_id, actor)` | `tests/test_local_auth_proxy_project_routes.py::test_forwards_owner_resume_unknown_job_through_authenticated_proxy` and exact-route denial test | Owner role/confirmation are not job ownership. Add foreign-job resume denial and ensure no state/lease mutation. |
| `POST /api/jobs/{id}/cancel` — 1388–1410 | Owner + same-origin + CSRF; global `jobs.cancel(job_id)` | Proxy cancellation forward/CSRF tests; JobStore tests | No visible principal-to-job owner predicate. Add foreign-job cancel denial and unchanged state/event assertions. |
| `POST /api/document-workflow/grants`, `/proposals`, `/{id}/revoke`, `/approve` — 1021–1089 | Owner + same-origin + CSRF; actor subject passed into Workflow Store; project_id or proposal/grant ID passed | `tests/test_document_workflow_gateway.py` covers explicit grant, path confinement, stale base, revoke and digest approval | Tests cover project path/digest rules; no evidence here of caller-to-project tenant membership. Add principal membership tests for grant/propose/revoke/approve, including cross-project IDs. |
| `POST /api/infrastructure`, `/{id}/start|stop|restart` — 1213–1260 | Owner/Operator + same-origin + CSRF; create or lifecycle action by resource ID; provider gate for non-fake creation | Infrastructure API tests: Owner create/list/start/stop/delete, Operator cannot delete, gate/CSRF tests | No visible resource owner predicate on lifecycle action; audit store lacks actor. Add foreign-resource action denial and assert provider receives no call. |
| `POST /api/infrastructure/gates/{gate}` — 1090+ | Owner + same-origin + CSRF; actor subject stored by gate store | `tests/test_cloud_gateway_infrastructure_gates.py`; Infrastructure API gate tests | Actor-attributed gate event exists. Confirm whether gates are platform-global by design; if tenant-scoped, add tenant key and tests only after design approval. |
| `POST /api/terminal/jobs` / `/api/terminal/authorize` — 873–1020 | Owner + same-origin + CSRF; grant bound to subject/session/project/workspace and typed template | `tests/test_cloud_gateway_runner_terminal_grant.py`; `tests/test_terminal_grants.py` | Project membership/tenant relationship still requires proof. Keep execution disabled until separate isolation acceptance. |
| `POST /api/terminal/templates/import`, `/review` — 1152+ | Owner + same-origin + CSRF; actor passed to template store | `tests/test_cloud_gateway_infrastructure_api.py` import/review tests | Determine whether templates are platform-global or tenant-owned. Tests prove inert import/review policy, not tenant separation. |
| `DELETE /api/infrastructure/{id}` — 1648–1670 | Owner + same-origin + CSRF; `manager.delete(resource_id)` | Infrastructure API Owner delete and Operator denial tests | No visible resource owner predicate; add foreign-resource deletion denial and no-provider-side-effect assertion. |
| `DELETE /api/jobs/{job}/previews/{runtime}` — 1629–1647 | Owner + same-origin + CSRF; preview deletion by job/runtime | Preview tests | Add cross-owner preview deletion denial and ensure another owner's preview remains available. |
| `DELETE /api/cloud-runners/{id}` — 1671–1687 | Owner + same-origin + CSRF; `service.terminate(rid)` | Proxy authorization tests include Operator cannot terminate runner; Cloud Runner lifecycle tests | Role matrix exists; caller-to-runner tenant/owner binding is not established. Add foreign-runner termination denial. |

## 3. Existing test strengths versus missing proof

**Existing strengths observed from test declarations and source references**
- Proxy allowlist and request normalization: encoded path separators, duplicate query keys, bounded query strings, unsupported methods and explicit 404 behavior.
- Session/CSRF forwarding for Job, Terminal, Infrastructure and Runner mutations.
- Role distinction: Operator cannot create/terminate selected runner operations or delete Infrastructure resource.
- Artifact download integrity and unauthenticated/viewer denial.
- Document Workflow path confinement, explicit grant confirmation, stale-base rejection, revocation and digest-bound approval.
- Terminal grant subject/session/project/workspace binding and typed-template constraints.

**Missing high-value adversarial evidence**
1. Principal A cannot list/read/log/events/cancel/resume/preview Principal B's Job.
2. Principal A cannot list/read/download artifacts belonging to Principal B's Job; download denial occurs before headers/body bytes.
3. Principal A cannot list/inspect/read events/start/stop/restart/delete Principal B's Infrastructure resource; denied requests cause no provider side effect.
4. Principal A cannot inspect or mutate Principal B's Document Workflow project/grants/proposals.
5. Dashboard runner administration cannot inspect/control a runner outside its assigned tenant/owner scope.
6. Every privileged mutation records actor, tenant (if applicable), resource, operation, outcome and correlation ID; denied attempts are handled according to an explicit audit policy.
7. Proxy and Gateway agree on exact method/path/query normalization and reject ambiguous encodings consistently.

## 4. Dependency and ownership register

| ID | Dependency / owner area | Required next artifact | State |
|---|---|---|---|
| WSA-02 | Artifact → Job parent authorization | Authorization contract + cross-owner HTTP denial/no-byte-leak tests | CONFIRMED SOURCE GAP — HIGH PRIORITY |
| WSA-01 | Job read/mutation ownership | Principal/tenant/project → Job predicate; list/get/log/event/preview/cancel/resume tests | OPEN — UNKNOWN |
| WSA-04 | Infrastructure resource ownership | Resource owner contract; list/get/events/lifecycle/delete tests; actor audit | OPEN — UNKNOWN |
| WSA-05 | Document Workflow membership | Principal-to-project membership contract across read/grant/propose/revoke/approve | OPEN — UNKNOWN |
| WSA-03 | Runner tenant/admin scope | Distinguish runner credential, lease owner and dashboard admin authority | OPEN — UNKNOWN |
| WSA-06 | Security audit coverage | Privileged mutation → actor/tenant/resource/outcome/correlation → test | OPEN — PARTIAL |
| WSA-07 | Tenant model decision | Explicit single-user/local vs multi-tenant/cloud boundary and migration strategy | BLOCKED — design decision required |

## 5. Acceptance gate

- Do not mark any domain tenant-isolated until both positive and negative HTTP tests exercise two different principals and resources.
- Role-only tests remain role acceptance, not resource authorization acceptance.
- A denial test must also assert no response data/bytes and no external side effect.
- Any DB schema, migration or authorization-policy remediation requires a separately reviewed design and approval.
- WP00-A remains **IN_PROGRESS**; this document is evidence for prioritization, not a remediation or merge approval.
