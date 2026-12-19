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


## 7. 2026-12-06 continuation — concrete dispatch and ownership evidence

**Revalidated source baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`. The source blob SHAs below were fetched again from `main` during this continuation and match the baseline recorded above:
- Gateway `tools/cloud_gateway/server.py`: `91849151083f66ed2b611270f18ce5a34869c98a`.
- Local Auth Proxy `tools/local_auth_proxy.py`: `23fd3e72c197a36b48bd9d103c968978af770358`.
- Test files are listed per row with their independently fetched blob SHA where relevant.

This section narrows grouped route-family claims into concrete route branches and records the exact boundary that is, and is not, established by source. It is still static source evidence; it is not a runtime authorization test.

### 7.1 Dashboard proxy identity versus role / tenant / resource checks

| Method and concrete path | Gateway source branch | Proxy source branch | Exact visible predicate / store call | Exact existing test anchors | Acceptance disposition |
|---|---|---|---|---|---|
| GET `/api/cloud-runners/status` | `do_GET:720` | Generic authenticated GET path at `do_GET:625–660` | Gateway requires a signed Proxy identity at `661–665`; this branch returns `control_status()` without an explicit Owner/Operator predicate. Proxy requires a session and admits the cloud-runner status path. | `tests/test_cloud_runner_openapi.py::test_openapi_and_placeholder_server`, `::test_responses_and_gateway_lifecycle_requirements` (blob `d99697bf80102479d1b3660303141a9167dc3116`) | Role policy, tenant visibility, exact positive/negative HTTP behavior and audit are **UNKNOWN**. These OpenAPI/placeholder tests are not evidence of Dashboard object authorization. |
| GET `/api/cloud-runners` | `do_GET:722` | Generic authenticated GET path; bounded cloud-runner path branch at `do_GET:625–660` | Gateway returns `service.list_recent(50)` after Proxy identity validation; no explicit Owner/Operator check or caller/tenant filter is visible in this branch. | Same OpenAPI test module; no named two-principal cloud-runner list test identified in the inspected route suites. | Potential role and tenant disclosure gap. Product policy and service/store scope must be established; do not infer that a signed session implies permission to list all runners. |
| GET `/api/cloud-runners/{id}` | `do_GET:725–733` | Generic authenticated GET path admits a three-segment cloud-runner descendant | Gateway validates one path component and calls `service.get(rid)`; no explicit role or tenant/resource-owner predicate is visible in this branch. | Same OpenAPI test module; no named cross-owner runner-detail test identified in the inspected route suites. | Potential object-level authorization gap. Require an explicit policy decision, caller-to-runner ownership predicate, non-disclosure response and negative HTTP test. |
| GET `/api/github/repositories` | `do_GET:671–675` | Generic authenticated GET forwarding | Gateway requires Proxy identity, then calls `service.list_repositories()`; no explicit role predicate is visible at this branch. Nested refs/commit/project routes add syntax checks and service-level repository-access handling, but that is not the same as dashboard role or tenant ownership. | `tests/test_cloud_gateway.py::test_dynamic_repository_authorizer_replaces_static_allowlist`, `::test_service_revalidates_dynamic_installation_membership`; `tests/test_cloud_runner_openapi.py::test_repository_catalog_refs_and_commit_routes_are_documented`. | Confirm GitHub App installation authorization separately from Dashboard role and tenant visibility. Exact unauthorized-role and cross-tenant repository HTTP tests remain **UNKNOWN**. |
| GET `/api/jobs`, `/api/jobs/{id}`, `/logs`, `/events`, `/artifacts` | `do_GET:446–541` | Session + bounded path/query allowlist at `do_GET:625–660` | Gateway requires Owner/Operator, but uses global `jobs.list_recent`, `jobs.get`, `jobs.logs`, `jobs.events` and `artifacts.list_for_job`. The route does not visibly compare the authenticated subject/tenant with the parent Job before returning these records. | `tests/test_cloud_gateway_job_control.py` blob `01d6121c785f88084cd4136a95162baa975110a0`: `test_idempotent_create_and_event`, `test_claim_heartbeat_logs_and_finish`, `test_worker_ownership_and_missing_job`; Proxy blob `2d1c1c2de3318e755c1a399e5f707e152cd4107b`: `test_dashboard_job_reads_require_authenticated_session`. | Role and worker/lease checks are not caller-to-Job tenant ownership. Parent ownership and child-resource scoping remain **UNKNOWN / remediation owned by #233–#235**. |
| GET `/api/jobs/{id}/previews[/{runtime}/content/{path}]` | `do_GET:474–505` | Preview-cookie route is separate from generic dashboard reads; session-bound preview flow in Proxy | Gateway adds Owner role, loads the parent Job and worker ID, then calls PreviewManager. This is stronger parent existence/binding than generic Job reads, but no tenant predicate is visible in the route. | `tests/test_local_auth_proxy.py::test_preview_proxy_requires_session_and_sandboxes_preview_documents`, `::test_real_authenticated_preview_proxy_serves_and_stops_completed_job`. | Session/preview cookie and sandbox behavior are testable; tenant ownership and parent substitution remain **UNKNOWN**. |
| GET `/api/artifacts/{id}/download` | `do_GET:592–621` | Session + artifact-download UUID allowlist at `do_GET:625–660` | Gateway requires Proxy identity and Owner/Operator, then calls `artifacts.open(artifact_id)` and streams bytes. It does not load the parent Job or compare caller ownership/tenant before streaming. | `tests/test_cloud_gateway_artifact_download.py` blob `d19d3234853e25b25e258dcab82879166f878cf2`: `test_owner_download_returns_exact_bytes_and_sha256_etag`, `test_unauthenticated_download_is_denied`, `test_viewer_role_cannot_download_artifact`, `test_tampered_artifact_is_not_downloaded`. | **CONFIRMED SOURCE GAP:** no parent-Job authorization before byte stream in this branch; inspected suite has no cross-owner parent-job denial test. Remediation is assigned to WSP-02/03/04 (#233–#235); do not change security code in this documentation PR. |
| GET `/api/runners` | `do_GET:542–549` | Generic authenticated GET allowlist | Gateway requires Owner/Operator and calls RunnerRegistry list; inspected registry schema has no tenant/owner field. | `tests/test_cloud_gateway_runner_registry.py` blob `669eb0977adf100592b9016f74cc5db252b13058`: `test_register_heartbeat_drain_enable_and_target_capabilities`, `test_enrollment_records_host_offline_until_agent_starts`. | Role and capability tests do not prove administrator-to-runner tenant ownership. **UNKNOWN** pending #233/#234. |
| POST `/api/jobs`, `/api/jobs/{id}/resume`, `/cancel`, `/previews` | `do_POST:1261–1410` | Exact routes at `do_POST:758–827`; session + CSRF before forwarding | Proxy requires authenticated session + CSRF. Gateway repeats signed Proxy identity, Owner/Operator and same-origin/CSRF; resume/cancel have Owner-only checks. Job operations still use globally keyed JobStore APIs. | Proxy blob `2d1c1c2de3318e755c1a399e5f707e152cd4107b`: `test_forwards_owner_resume_unknown_job_through_authenticated_proxy`, `test_forwards_owner_job_cancellation_through_authenticated_proxy`, `test_job_cancellation_requires_session_csrf_and_exact_empty_request`; Gateway job-control tests above. | CSRF, role, lease and idempotency are distinct from tenant/parent ownership. Cross-tenant mutation and no-side-effect denial tests remain **UNKNOWN**. |
| POST `/api/infrastructure`, `/{id}/start|stop|restart` | `do_POST:1213–1260` | Exact action regex + session/CSRF at `do_POST:874–905` | Gateway requires Owner/Operator, same-origin, CSRF and provisioning gate as applicable; manager is called with provider/resource ID, but caller/tenant ownership is not visible in the route call. | `tests/test_cloud_gateway_infrastructure_api.py` blob `aa3c001e8ca4a06f209437f5825e37525eb50101`: `test_owner_can_create_list_start_stop_and_delete_fake_resource`, `test_operator_cannot_delete_resource`, `test_gate_changes_are_owner_only_and_csrf_protected`; infrastructure service tests blob `a5e93ef5556004c745fe49663de921b9319e940e`: `test_fake_lifecycle_keeps_provider_inventory_and_audit_in_sync`. | Fake-provider lifecycle and gate audit are not proof of tenant ownership or live cloud readiness. Resource ownership and actor-attributed lifecycle audit remain **UNKNOWN**. |
| DELETE `/api/infrastructure/{id}`, `/api/cloud-runners/{id}` | `do_DELETE:1648–1687` | Cloud Runner descendant only, with session + CSRF at `do_DELETE:906–942` | Gateway requires Owner, same-origin and CSRF for these Dashboard resource deletes; service deletion uses resource ID. The inspected route does not visibly compare resource tenant/owner with caller. | Infrastructure lifecycle tests above; no named two-principal resource-delete denial test identified in the inspected suites. | Denied cross-owner delete with unchanged provider/store state and actor audit is **UNKNOWN**. |
| Runner protocol `/v1/runner/*` | GET `do_GET:622–660`; POST `do_POST:1411–1550`; DELETE `do_DELETE:1688+` | Not the Dashboard session route; machine credential path | Worker bearer/credential identity and lease/worker binding are separate from Proxy session identity. | `tests/test_cloud_gateway_runner_terminal_grant.py` blob `f742cdc43b43679d0cfd5f30c90eb3b5d39196f9`: `test_authenticated_runner_consumes_job_bound_grant`, `test_replay_is_rejected_after_first_consumption`, `test_runner_cannot_verify_a_grant_for_another_job`, `test_wrong_runner_credential_is_rejected`, `test_grant_reference_must_match_queued_job`, `test_expired_job_lease_is_rejected`. | These prove selected worker/job/grant checks, not tenant isolation of worker, job or owning principal. **UNKNOWN**. |

### 7.2 Proxy method boundary and exact negative-test scope

- Proxy `GET` first requires a session for `/api/*`, then applies explicit path and query allowlists. The cloud-runner detail descendant is admitted by path shape; that allowlist is not a role or resource-owner check.
- Proxy `POST` requires session + CSRF for each explicitly forwarded mutation and constrains selected payloads (e.g. empty-object cancellation and infrastructure lifecycle). Gateway must independently enforce role, ownership and state.
- Proxy `DELETE` is limited to the Cloud Runner descendant shape and requires session + CSRF; the Gateway is responsible for the final Owner/resource policy.
- Proxy `OPTIONS` and unsupported method behavior is explicitly covered by `tests/test_local_auth_proxy_project_routes.py::test_options_and_unsupported_methods_have_explicit_boundary`; this is a method-boundary test, not a positive route authorization test.
- The Proxy test suite also covers encoded path separators and duplicate query keys (`test_rejects_encoded_path_separators_and_duplicate_query_keys`), bounded dashboard reads, and exact mutation paths. These do not prove object-level tenant isolation.

### 7.3 Confirmed versus unresolved evidence

| Finding | Evidence state | Owner / next dependency |
|---|---|---|
| Artifact download does not resolve parent Job ownership before streaming | CONFIRMED source-level gap on the recorded baseline | #233 store/ownership contract → #234 Gateway authorization → #235 adversarial HTTP tests |
| Cloud Runner status/list/detail branches do not show explicit Owner/Operator or tenant checks | CONFIRMED absence in these handler branches; intended access policy remains UNKNOWN | #234 policy/route integration; #235 negative HTTP tests |
| Generic GitHub repository catalog branch has no explicit dashboard role predicate | CONFIRMED absence in the handler branch; service installation authorization is a separate control | #234 policy decision and exact role/installation tests |
| Job list/get/log/event/artifact-list routes use global JobStore lookups without visible caller-to-parent ownership predicate | CONFIRMED source shape; exploitability depends on principal/tenant contract and deployment boundary | #233 schema/store contract → #234 Gateway → #235 two-principal tests |
| Infrastructure mutations require role, same-origin and CSRF but do not pass a visible tenant owner predicate at the route boundary | CONFIRMED source shape; global-vs-tenant product policy unresolved | #233/#234/#235 |
| Exact negative tests for cross-principal/tenant resource substitution and no side effects | NOT FOUND in the inspected test modules listed above; repository-wide absence is not claimed | #235 |
| Actor-attributed audit for every privileged mutation/read denial | NOT ESTABLISHED by these source/test slices | #234 and owning service/store issues |

**Acceptance rule:** A source-level observation, an exact test name, a green workflow, or an Owner/Operator check cannot be promoted to tenant-isolation PASS. Every unresolved route must remain UNKNOWN until a test demonstrates the intended principal/tenant/resource relationship, non-disclosure, no side effect on denial, and the expected audit outcome.

**Safety:** This continuation changes documentation only. It does not patch Gateway/Proxy behavior, schemas, stores, secrets, permissions, cloud resources, Runner enrollment, Terminal execution, deployment or production data.


## Current-main correction — 2026-12-19 (historical source map retained)

The rows above describe the recorded 2026-12-05 source baseline. Later implementation slices changed several findings; this append-only correction supersedes only the stated current status and preserves the historical evidence:

- OIDC artifact access and tenant job collection/detail/log reads gained owner-scoped lookup and audit slices (#350/#351); PR #373 now proposes the missing tenant-owned job-event read route and is still awaiting exact-head CI/merge.
- Infrastructure lifecycle decisions now have actor-attributed audit before Manager/Provider calls (#359). Infrastructure gate and Terminal template writes have audit-before-mutation and fail-closed coverage (#362). Runner registry and Cloud Runner writes plus OIDC job-submit decision audit landed in #365.
- Tenant→GitHub repository grant lifecycle is now a real canonical store, not an inferred installation allowlist: #369 adds additive versioned schema, tenant-admin scope, audit and reservations; #371 integrates it into OIDC grant routes and job submission.
- These changes do not prove the full route matrix accepted. #235 still owns broad path/body/query/header/resource substitution, non-disclosure and denied-side-effect coverage. #236 owns membership/grant revocation and lease/stream race invariants. #239 owns Runner execution-time grant and worker-generation enforcement.
- Document Workflow and Local Project OIDC reads/writes intentionally fail closed because project ownership is not yet bound to canonical tenant membership. Platform-scoped infrastructure, gates, local Runner inventory and Cloud Runner controls must not be labelled tenant isolation.

**Current interpretation:** use the current-main source and exact-head tests for status; treat every route without a demonstrated principal/tenant/resource test, no-side-effect denial and audit evidence as UNKNOWN. A green workflow or route-map document alone is not an acceptance pass.


## Current-main execution update — 2026-12-19

**Verified baseline:** `main@31c1a813776bc2f57a72d5f4fe60f95874808bdc`  
**Tree:** `baf67ebdbb898c5aa6719ea74f4c937a1745b728`

The detailed source line numbers above remain a historical 2026-12-05 inventory. They must not be used as current line references without reinspection. The following status is based on the current-main tree and the exact test files present at this SHA.

### Merged, source-backed slices now present on main

- **PR #376 — tenant artifact download boundary.** `tests/test_cloud_gateway_tenant_artifact_download.py` covers own-tenant download and audited parent ownership, forged selector denial for foreign artifact GET, foreign HEAD/Range denial before blob open, correct authorized Range bytes, and audit-store outage before blob open. This is a bounded artifact-download slice, not upload/preview/SSE acceptance.
- **PR #377 — OIDC selector substitution on job collection/logs.** `tests/test_cloud_gateway_tenant_selector_substitution.py` contains collection selector substitution and foreign-job logs denial with the then-current fixture. This did not complete detail/events selector coverage; a follow-up is tracked in open PR #380.
- **PR #378 — tenant Runner fail-closed authority.** `tests/test_cloud_gateway_job_control.py` now includes `test_runner_claim_is_platform_only_without_tenant_execution_grant`, `test_tenant_job_lease_mutations_fail_closed_without_execution_grant`, `test_tenant_job_ownership_scopes_get_list_count_and_idempotency`, `test_tenant_child_events_logs_and_orphans_fail_closed`, and `test_tenant_scoped_search_pagination_and_cancel`. `tests/test_runner_agent_gateway_e2e.py` includes `test_tenant_job_requires_execution_grant_before_runner_claim_or_writes`. The behavior is deliberately fail-closed: tenant-owned jobs remain queued without a separate execution grant; positive tenant Runner execution is not implemented by this merge.
- **PR #379 — WSP-05 lease and terminal-state races.** `tests/test_cloud_gateway_job_concurrency.py` covers `test_inflight_artifact_upload_cannot_publish_after_lease_reclaim` and `test_cancel_vs_success_race_has_one_terminal_authority`. The former proves stale fenced upload cannot publish after lease reclaim; the latter proves only one terminal authority wins. This is a bounded race slice, not the full #236 matrix.
- **PR #381 — single-database SQLite backup/restore.** `tests/test_dcp_store_backup.py` now covers verified backup and restore rehearsal, WAL capture, refusal to overwrite existing backup/manifest, incomplete WAL/rollback-journal and symlink rejection, private backup permissions, interrupted/corrupt backup cleanup, failed rehearsal cleanup, verified restore to a new location, destination overwrite refusal, manifest digest mismatch, interrupted restore cleanup, CLI restore and no-overwrite publication race. The SHA-256 manifest is an integrity check, not a digital signature.

### Open candidates — not current-main acceptance

The following are recorded as implementation candidates, not merged route acceptance:

- **PR #374** (`294896b4209540af7e6a5f53c5555825cd45f6fb`) — bounded Worker Phase 1 dry-run task lifecycle and recovery; it still has an Issue #327-specific independent security-review requirement.

- **Merged PR #382** (`2a0952fa6f0d3ad81baf099c70e0ee6c301541be`) — revalidates the durable OIDC session and canonical principal/tenant/membership/role binding immediately before artifact blob open. Current-main exact function anchors in `tests/test_cloud_gateway_proxy_authorization.py` (blob `8f399ac9a3858a25eae76297fc0fc3cfa4af1658`): `test_oidc_artifact_download_rechecks_membership_after_metadata_before_open`, `test_oidc_artifact_download_fails_closed_when_revalidation_store_unavailable`, `test_oidc_artifact_download_denies_when_membership_role_changes_before_open`, `test_oidc_artifact_download_fails_closed_when_session_store_result_is_malformed`, and `test_oidc_artifact_download_allows_owned_parent_job`. The authorization revalidation is the download-open boundary; this slice does not claim mid-stream cancellation after the blob has been opened.
**Merged PR #384 — WSP-05 cross-tenant idempotency race** (`d99a0f4a9dca1a2dbdd011794a2a563ebb956468`) adds barrier-synchronized cross-tenant same-key isolation and same-tenant replay tests using separate `JobStore` instances sharing one SQLite database. The separate instance locks ensure both contenders arbitrate at SQLite rather than being serialized by one Python lock. This closes only the two bounded idempotency cases; the full #236 matrix remains open.

These candidates must not be cited as current-main behavior until their exact-head CI, applicable review requirements, merge and post-merge checks are verified.



### Open candidates — current-main reconciliation

- **PR #385 — heartbeat vs expired-lease recovery race.** `test_heartbeat_cannot_revive_lease_recovered_by_concurrent_expiry` pauses a heartbeat after capturing a pre-expiry time, recovers the expired lease through a second `JobStore` instance, then proves the stale heartbeat cannot revive the job or append an event. Exact-head CI remains pending.
- **PR #386 — tenant-scoped Preview stop.** The proposed DELETE route derives `JobOwner` from the signed OIDC identity, checks the new `previews.stop` capability, revalidates the durable session immediately before stopping, and writes allow/deny audit before any stop side effect. Tests cover owned and foreign jobs, insufficient tenant role, session revocation/unavailability and audit outage. Exact-head CI/review remains pending.

### Current remaining authorization / E2E boundaries

- Issues #234–#236 remain open; full path/method/body/query/header/resource substitution, denied side effects, audit outage, cross-tenant idempotency and revocation/lease race coverage are not complete.
- Issue #239 remains open. Tenant repository grants currently support job submission but not a complete tenant-bound `jobs.execute` contract. The #378 fail-closed behavior must remain in place until positive grants, worker generation, source/target binding and serialized revocation are implemented and accepted.
- OIDC Document Workflow and Local Project routes remain fail-closed pending canonical tenant/project ownership. Platform-scoped infrastructure, gates, local Runner inventory and Cloud Runner controls are not evidence of tenant-owned resource access.
- Issue #243 has a local single-database restore slice; encryption/signing/key custody, multi-store recovery points, object/artifact reconciliation, target-equivalent restore drills and measured/approved RTO/RPO remain outstanding.
- Issues #237/#238 still require evidence from the supported Windows target host on the final reviewed SHA. Hosted Windows CI is not a substitute.
- Product workflows #240–#261 and final program acceptance #246 remain open.

**Acceptance rule:** a merged slice, static route inventory or green workflow does not imply whole-workstream PASS. Each protected route still needs an exact principal/tenant/resource relation, a negative cross-tenant test, non-disclosure, no-side-effect proof and the expected audit evidence.

### Current-main verification refresh — 2026-12-19

- Main now includes PR #382's artifact-download membership/session revalidation; the earlier candidate-only wording above is superseded by the merged test anchors recorded here.
- PR #380 merged as `31c1a813776bc2f57a72d5f4fe60f95874808bdc`. The five exact test functions now present in `tests/test_cloud_gateway_tenant_selector_substitution.py` (blob `bd75d59510244caa1d372163e4e5cb277763fca5`) cover collection, foreign-job logs/events/detail and preview list/status/content selector substitution. All seven required PR checks passed after retrying the hosted Windows job whose first attempt failed during GitHub checkout; post-merge workflows on `31c1a813...` were triggered; this does not close other route families.
- PR #384 merged at `d99a0f4a9dca1a2dbdd011794a2a563ebb956468`; exact-head required checks were green before merge. Post-merge workflows on that SHA must be recorded separately.
- PR #385 adds a deterministic heartbeat-vs-expiry-recovery interleaving using separate `JobStore` connections; it is reconciled to current main and awaiting exact-head CI.
- PR #386 adds tenant-scoped OIDC preview stop with owner-bound parent lookup, `previews.stop` capability, session revalidation and audit-before-side-effect; it is reconciled to current main and awaiting exact-head CI/review.
- PR #374 remains blocked from merge by Issue #327's expressly required security review, despite its 5/5 workflow success including a successful rerun of the earlier intermittent bubblewrap descendant-cleanup test. Phase 1 continues dry-run-only with ingress and execution disabled.



## Current-main refresh after PR #389 — 2026-12-19

**Main SHA:** `f458d771b1ee526d7027a1b0abb9ccb104b79c19`  
**Main tree:** `e55ca3605701ecdde66f627aa64ef44a908fa381`

This is an append-only status refresh. PR #389 changed VRAM traceability documents, not the Gateway authorization source or the authorization test anchors listed above.

- PR #385 is now MERGED at `9e3c77cb2e041ceffc49b50b536bc03ab1bbecae`; `test_heartbeat_cannot_revive_lease_recovered_by_concurrent_expiry` is present on main and was restored in PR #383's branch before this refresh.
- PR #386 is now MERGED at `e8f66584f4d32c578d22dd77b2c8e973c76a650e`; tenant-scoped Preview stop owner binding, capability check, session revalidation and audit-before-side-effect tests are current-main evidence, not an open candidate.
- PR #387 tenant submission membership/replay hardening remains OPEN at `f28259ca2c9e0132d876efd537324492ebc9e0f9`; exact-head CI is pending and its P2 race thread is not yet resolved. It is not current-main behavior.
- PR #383 itself is a documentation crosswalk only; it does not implement missing route controls or close #234–#236.
- Current-main post-merge workflows for PR #389 must be verified separately; this document refresh does not treat queued/in-progress runs as PASS.

All route acceptance claims remain bounded to the named functions and assertions. Upload/stream cancellation, document/local-project ownership, complete infrastructure/cloud mutation audit, and the full per-method negative matrix remain OPEN/UNKNOWN under #234–#236.
