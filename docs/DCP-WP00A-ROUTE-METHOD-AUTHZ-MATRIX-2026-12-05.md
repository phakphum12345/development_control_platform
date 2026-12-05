# WP00-A — Current-Main Gateway / Proxy Method and Authorization Matrix

**Snapshot:** `main@7fce61318e62593371de888e08b5b676e17ee12a`  
**Tree:** `fad68aed38861796b1217e6d752b737c8e7e9c17` (418 entries; 389 files; 29 directories; `truncated=false`)  
**Source blobs:** Gateway `tools/cloud_gateway/server.py` = `91849151083f66ed2b611270f18ce5a34869c98a`; Local Auth Proxy `tools/local_auth_proxy.py` = `23fd3e72c197a36b48bd9d103c968978af770358`; OpenAPI `schemas/cloud-runner-gateway.openapi.yaml` = `0ac5c35fdc91fab8a92f085489b420ed4ce66faf`; Dashboard `dashboard/index.html` = `3bc536d10ae0ac7ac3cc307d66fac956ad3afa42`.  
**Status:** PARTIAL source-dispatch inventory. This is not route acceptance, tenant isolation proof, or a security review.

## Evidence semantics

- Line anchors below refer only to the exact source blobs listed above. A later source change invalidates the line-number association and requires refresh.
- “Owner”, “dashboard role” (Owner or Operator), “proxy session”, “Runner bearer” and “CSRF” are distinct controls; do not collapse them into a generic “authenticated” label.
- Authentication and role checks do not prove tenant scoping, resource ownership, audit coverage, or correct transaction boundaries.
- Unless a row explicitly identifies a tenant/resource predicate and a corresponding negative test, tenant ownership and audit are **UNKNOWN**.
- Test references are candidate evidence. A test file or method name alone does not prove every path, role, tenant, query and failure permutation.
- Gateway routes not exposed by the Proxy are not automatically defects. Each difference requires an explicit “intentionally not proxied” or “required and missing” disposition.

## 1. Gateway dispatch inventory

### GET — `tools/cloud_gateway/server.py::Handler.do_GET`

| Lines | Route / matcher | Handler boundary visible in source | Store / service touched | Test anchors | Tenant / owner / audit status |
|---:|---|---|---|---|---|
| 333–347 | `/api/recon/*` | Signed Proxy identity; Owner or Operator; 401/403 on denial | `fetch_recon_resource(path)` | `tests/test_local_auth_proxy.py::test_recon_reads_require_owner_session_and_use_gateway_proxy` | Recon tenant scope and audit UNKNOWN |
| 348–350 | `/healthz` | Public health response | Service settings/status | `tests/test_cloud_gateway.py::HTTPTests` | Confirmed health-only intent; payload review still required |
| 352–377 | Document Workflow proposal UUID, `/grants`, `/target` | Signed Proxy identity; Owner only | Document Workflow store: proposal/grants/target | `tests/test_document_workflow_gateway.py`, `tests/test_cloud_gateway.py::DocumentWorkflowHTTPTests`, `tests/test_dashboard_document_lifecycle_contract.py` | Project tenant/owner enforcement and audit UNKNOWN |
| 379–412 | `/api/local-projects`, `/roots`, UUID detail | Signed Proxy identity; Owner only; UUID-shaped detail | Local Project Registry reload/list/get | `tests/test_local_auth_proxy_project_routes.py::test_allows_only_project_collection_root_and_uuid_reads`; `tests/test_cloud_runner_openapi.py` | Tenant binding and audit UNKNOWN |
| 414–428 | `/api/terminal/templates/{custom-id}/events` | Signed Proxy identity; Owner or Operator | Terminal Template Store events | `tests/test_cloud_gateway_infrastructure_api.py`; `tests/test_local_auth_proxy_project_routes.py` | Template ownership, tenant scope and audit UNKNOWN |
| 430–445 | `/api/terminal/templates` | Signed Proxy identity; Owner or Operator | Static catalog + imported templates | `tests/test_cloud_gateway_infrastructure_api.py` | Imported-template tenant scope and audit UNKNOWN |
| 446–541 | `/api/jobs`, job UUID, logs, events, artifacts, previews/content | Signed Proxy identity; Owner or Operator; preview listing/content includes Owner-only checks; cursor/limit validation in branches | JobStore, ArtifactStore, PreviewManager | `tests/test_cloud_gateway_job_control.py`; `tests/test_cloud_gateway_artifact_download.py`; `tests/test_local_auth_proxy_project_routes.py` | Job/child-resource tenant ownership and audit UNKNOWN; global ID lookups require explicit owner proof |
| 542–549 | `/api/runners` | Signed Proxy identity; Owner or Operator | RunnerRegistry list | `tests/test_cloud_gateway_runner_registry.py` | Registry tenant filtering and audit UNKNOWN |
| 550–559 | `/api/infrastructure/gates` | Signed Proxy identity; dashboard role check | Infrastructure readiness state | `tests/test_cloud_gateway_infrastructure_gates.py`; `tests/test_cloud_gateway_infrastructure_api.py` | Tenant/resource scope and audit UNKNOWN |
| 560–591 | `/api/infrastructure` and descendants | Signed Proxy identity; dashboard role; collection/catalog/detail/event dispatch | Infrastructure manager/provider | `tests/test_cloud_gateway_infrastructure_api.py` | Resource ownership/tenant scope and audit UNKNOWN |
| 592–621 | `/api/artifacts/{id}/download`, related artifact/job read paths | Signed Proxy identity; Owner or Operator; download path is a distinct streaming branch | ArtifactStore and JobStore | `tests/test_cloud_gateway_artifact_download.py`; `tests/test_local_auth_proxy_project_routes.py::test_artifact_download_streams_binary_bytes_and_sha256_headers` | Artifact-to-job tenant/owner binding and audit UNKNOWN; do not infer from artifact ID or role |
| 622–660 | `/v1/runner/*` GET protocol | Runner credential identity; worker-specific protocol checks | RunnerRegistry / JobStore / ArtifactStore as selected by branch | `tests/test_cloud_gateway_runner_registry.py`; `tests/test_runner_agent_gateway_e2e.py` | Worker/job binding and audit require per-operation tests |
| 661–719 | Auth session, GitHub repositories/refs/projects/commits, cloud runner status/list/detail | Signed Proxy identity for `/api/*`; per-branch owner/operator checks must be reviewed; repository syntax/access checks visible | GitHub App/service and Cloud Runner service | `tests/test_cloud_runner_openapi.py`; `tests/test_dashboard_contract.py`; `tests/test_cloud_runner_dashboard_contract.py` | Repository installation ownership, role matrix and audit UNKNOWN |
| 737–747 | `/v1/runners/{id}` | Gateway bearer authorization via `self.authorized()`; provider lookup by runner ID | Provider service `service.get(rid)` | OpenAPI contract: `tests/test_cloud_runner_openapi.py`; runtime route coverage must be asserted separately | Runtime GET branch EXISTS on this baseline; caller-to-runner ownership/authorization and negative tests UNKNOWN |

### POST — `tools/cloud_gateway/server.py::Handler.do_POST`

| Lines | Route / matcher | Handler boundary visible in source | Store / service touched | Test anchors | Tenant / owner / audit status |
|---:|---|---|---|---|---|
| 873–972 | `/api/terminal/jobs` | Signed Proxy identity; Owner; same-origin + CSRF; fixed request contract; execution-enabled guard; idempotency key | Local Project Registry, Terminal Grants, JobStore | `tests/test_cloud_gateway_runner_terminal_grant.py`; `tests/test_terminal_grants.py` | Subject/session/project binding visible; canonical tenant membership, atomicity and audit UNKNOWN |
| 973–995 | Terminal grant revoke UUID | Owner; same-origin + CSRF | Terminal Grant Store | `tests/test_terminal_grants.py`; `tests/test_cloud_gateway_runner_terminal_grant.py` | Grant owner/tenant and audit UNKNOWN |
| 996–1020 | `/api/terminal/authorize` | Owner; same-origin + CSRF | Terminal Grant Store + Local Project Registry | `tests/test_cloud_gateway_runner_terminal_grant.py` | Project tenant/membership and audit UNKNOWN |
| 1021–1089 | Document Workflow grants/revoke/proposals/approve | Owner; same-origin + CSRF; branch-specific body validation | Document Workflow Store | `tests/test_document_workflow_gateway.py`; `tests/test_dashboard_document_lifecycle_contract.py` | Project tenant, actor/resource ownership and audit UNKNOWN |
| 1090–1151 | Infrastructure gate matcher; Terminal template review/import; command preview | Owner or dashboard role according to branch; same-origin + CSRF | Infrastructure gates, template store/catalog, preview policy | `tests/test_cloud_gateway_infrastructure_gates.py`; `tests/test_cloud_gateway_infrastructure_api.py`; `tests/test_local_auth_proxy_project_routes.py` | Per-operation tenant, side-effect and audit proof incomplete |
| 1152–1260 | Terminal import/preview and Infrastructure create/lifecycle | Signed Proxy identity; role, origin and CSRF checks; owner-only sensitive operations | Template store, command preview, infrastructure manager | `tests/test_cloud_gateway_infrastructure_api.py`; `tests/test_cloud_gateway_infrastructure_gates.py` | Resource owner/tenant, no-side-effect denial and audit matrix UNKNOWN |
| 1261–1410 | Jobs create, previews, resume/cancel and related actions | Signed Proxy identity; dashboard role; Owner-only sensitive branches; origin + CSRF | JobStore, WorkspaceManager, PreviewManager | `tests/test_cloud_gateway_job_control.py`; `tests/test_local_auth_proxy_project_routes.py` | Job tenant/owner, child-resource scope, state races and audit UNKNOWN |
| 1411–1550 | `/v1/runner/*` register/enroll/ping/claim/lease/log/artifact/finish | Runner credential identity; worker/job/lease checks and request-boundary validation in branches | RunnerRegistry, JobStore, ArtifactStore | `tests/test_cloud_gateway_runner_registry.py`; `tests/test_runner_agent_gateway_e2e.py` | Wrong-worker, stale-lease, tenant and audit proof must be mapped per action |
| 1551–1628 | Dashboard Runner controls, Cloud Runner create, `/v1/runners` create | Signed Proxy identity for Dashboard routes; owner/origin/CSRF and provisioning gates; Runner bearer for protocol route | RunnerRegistry, Cloud Runner service/provider | `tests/test_cloud_gateway_runner_registry.py`; `tests/test_cloud_runner_dashboard_contract.py` | Principal separation, resource tenant and audit UNKNOWN |

### DELETE — `tools/cloud_gateway/server.py::Handler.do_DELETE`

| Lines | Route / matcher | Handler boundary visible in source | Store / service touched | Test anchors | Tenant / owner / audit status |
|---:|---|---|---|---|---|
| 1629–1647 | Job preview UUID pair | Signed Proxy identity; Owner; same-origin + CSRF | PreviewManager / JobStore | `tests/test_cloud_gateway_job_control.py`; Proxy preview tests | Job/preview tenant ownership and audit UNKNOWN |
| 1648–1670 | Infrastructure descendant | Signed Proxy identity; Owner; same-origin + CSRF; resource identifier checks | Infrastructure manager | `tests/test_cloud_gateway_infrastructure_api.py` | Resource tenant/owner and audit UNKNOWN |
| 1671–1687 | Cloud Runner descendant | Signed Proxy identity; Owner; same-origin + CSRF | Cloud Runner service/provider | `tests/test_cloud_gateway.py::LifecycleTests`; `tests/test_cloud_runner_dashboard_contract.py` | Runner tenant/owner and audit UNKNOWN |
| 1688 onward | Provider Runner descendant | Runner bearer identity and worker identifier checks | Provider service | Runner protocol tests | Worker-to-resource ownership and audit UNKNOWN |

## 2. Local Auth Proxy dispatch inventory

Source: `tools/local_auth_proxy.py`, blob `23fd3e72c197a36b48bd9d103c968978af770358`.

| Method / lines | Route / matcher | Proxy boundary visible in source | Candidate tests | Gateway relation / remaining proof |
|---|---|---|---|---|
| GET 550–562 | `/healthz`, `/api/auth/session` | Public health; cookie-backed session lookup | `tests/test_local_auth_proxy.py::test_full_login_gateway_session_logout_flow` | Proxy-local; cookie flags and session lifecycle tests |
| GET 565–624 | Job preview, artifact download special paths | Authenticated session; dedicated preview/download handling | `tests/test_local_auth_proxy.py`; `tests/test_local_auth_proxy_project_routes.py::test_artifact_download_requires_authenticated_session` | Gateway forwarding; owner/resource scope and stream errors need per-route checks |
| GET 625–718 | Explicit `/api/*` allowlist: jobs, logs, artifacts, runners, Terminal, Infrastructure, GitHub, Local Projects, Cloud Runners and Recon as constrained | `require_session()`; allowlist/path/query parsing before Gateway request | `tests/test_local_auth_proxy_project_routes.py::test_allows_bounded_dashboard_job_artifact_runner_and_terminal_reads`; `test_rejects_unbounded_or_unapproved_dashboard_read_routes`; `test_rejects_encoded_path_separators_and_duplicate_query_keys` | Gateway repeats identity/role checks; exact path-to-Gateway call graph still needs parameter-level mapping |
| POST 719–746 | `/api/auth/login` | Pre-auth session + CSRF + same-origin and rate-limit/body checks | `tests/test_local_auth_proxy.py::test_full_login_gateway_session_logout_flow`; `test_origin_and_csrf_protections_fail_closed` | Proxy-local identity establishment |
| POST 747–757 | `/api/auth/logout` | Session + CSRF + same-origin | Same end-to-end and CSRF tests | Proxy-local session termination |
| POST 758–838 | Jobs create/resume/cancel, preview start, infrastructure gate mutation | Session + CSRF; exact route/query/body validation | `tests/test_local_auth_proxy_project_routes.py` job/preview/gate tests | Gateway repeats authority checks; tenant and audit UNKNOWN |
| POST 839–873 | Cloud Runner create; Terminal import/command preview/template review | Session + CSRF; bounded exact routes and body validation | `tests/test_local_auth_proxy_project_routes.py::test_forwards_csrf_protected_terminal_studio_actions`; cloud runner create tests | Gateway repeats role/policy; provisioning gates remain separate |
| POST 874–937 | Infrastructure create/lifecycle; Runner controls | Session + CSRF; exact path/action and empty-body constraints | `tests/test_local_auth_proxy_project_routes.py::test_forwards_fake_infrastructure_create_lifecycle_and_delete`; Runner control tests | Gateway repeats role/policy; no proof of cross-tenant resource ownership |
| DELETE 938 onward | Cloud Runner descendant | Session + CSRF + same-origin; constrained descendant path | `tests/test_local_auth_proxy_project_routes.py` | Gateway repeats Owner/policy checks; exact identifier grammar and audit UNKNOWN |

## 3. Method and OpenAPI parity note

The inspected Gateway source defines `do_GET`, `do_POST` and `do_DELETE`; the Proxy defines its corresponding method handlers and explicit unsupported-method behavior. Do not infer PUT/PATCH support from the OpenAPI file or Dashboard declarations.

**Correction to earlier inventory note:** On the exact current-main Gateway blob listed above, `GET /v1/runners/{id}` is implemented in `do_GET` at lines 737–747: the handler applies Gateway bearer authorization, validates the identifier, calls `service.get(rid)`, and returns 200/404 (or 503 on provider failure). Issue #266 should therefore be treated as a runtime *coverage/contract regression* question, not as proof that the route is absent from the handler. Its acceptance must establish positive and negative HTTP tests and OpenAPI parity on the same SHA.

## 4. Cross-cutting findings that remain UNKNOWN

1. **Tenant and resource ownership:** Role checks are visible, but most route branches do not visibly bind a principal to a tenant and then constrain each Job, Artifact, Runner, Preview, Infrastructure resource, Project and Document Workflow object by that tenant/owner. Track the source chain through services and stores; do not mark tenant scope PASS from route authentication.
2. **Artifact provenance:** The dedicated artifact download route must prove artifact → parent job → tenant/owner linkage before returning bytes. A successful hash/ETag proves integrity of returned bytes, not caller authorization.
3. **Audit:** No audit event is credited unless an explicit event write or an assertion in a test is located. Application logs and CI logs are not an authorization audit trail.
4. **Proxy/Gateway parity:** The Proxy is a narrower allowlist, not a transparent tunnel. Every Gateway route not exposed through Proxy must be classified intentionally-not-proxied or required-missing, with product owner and test.
5. **Request normalization:** Duplicate query keys, encoded separators, dot segments, UUID casing/canonicalization, empty bodies, content-length bounds and malformed JSON require explicit route-specific test mapping.
6. **Unsupported verbs:** Preserve the explicit unsupported-method boundary. No PUT/PATCH route should be considered implemented without a handler and positive/negative tests.
7. **Dashboard action mapping:** This document maps HTTP dispatch families only. It does not yet cover every Dashboard DOM ID, event listener, callback, helper, API request, authorization state and resulting evidence. Issue #242 remains open and is a dedicated continuation slice.

## 5. Required next work

- Expand each route family into individual path/method/query variants, then trace handler → service → store → schema → audit → positive/negative test.
- Resolve the known artifact parent-job ownership gap and runner identity/resource ownership gaps through the owning WSP issues; do not patch security policy in this documentation-only PR.
- Build a DOM action inventory from all 24 Dashboard views and trace each action to helper/API/proxy/Gateway or mark browser-local/static/no-API.
- Reconcile every route with OpenAPI operations and tests at the same source SHA, including #266.
- Keep #231 IN_PROGRESS until every acceptance item has source/test/evidence or explicit UNKNOWN and all PR review/check/thread evidence is current.

## 6. Safety and non-claims

No runtime code, database, credentials, secrets, cloud resource, Runner enrollment, Terminal execution, deployment, publish, branch protection or production state was changed by this evidence slice. No route is declared secure merely because a handler checks a session or role. This document does not authorize merging, enabling execution, or starting #232 ahead of WP00-A acceptance.
