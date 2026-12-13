# WP00-A Route Authorization Evidence Slice — 2026-12-04

**Issue:** #231  
**PR:** #272 (draft; evidence-only increment)  
**Source baseline:** `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`  
**Source blobs:** Gateway `91849151083f66ed2b611270f18ce5a34869c98a`; Proxy `23fd3e72c197a36b48bd9d103c968978af770358`.  
**Status:** PARTIAL. This file records only branches directly inspected in the cited source ranges. It does not close #231.

## Evidence rules

- “Authenticated” is not equivalent to tenant-scoped.
- A role check is not proof of resource ownership.
- A store lookup is not proof that the lookup is scoped to the authenticated tenant.
- Audit behavior is UNKNOWN unless an explicit audit write or tested event is traced.
- Existing test references identify candidate evidence; they do not prove every route permutation is covered.
- No runtime, production, cloud, secret, or runner mutation was performed.

## Concrete handler branches inspected

| Method and branch | Authentication / role actually visible in handler | Resource/store operation visible | Tenant / resource ownership | Audit evidence | Existing test references | Status |
|---|---|---|---|---|---|---|
| GET `/api/recon/*` — Gateway `server.py::do_GET`, lines 335–347 | Signed proxy identity via `proxy_identity()`; role must be `owner` or `operator`; otherwise 401/403 | `fetch_recon_resource(path)`; maps `ReconAPIError` to its status and unexpected errors to 502 | Tenant/resource scope is delegated to Recon source and is UNKNOWN in this handler excerpt | UNKNOWN; no explicit audit write visible in this branch | `tests/test_local_auth_proxy.py::test_recon_reads_require_owner_session_and_use_gateway_proxy` | Handler/auth/test anchor mapped; tenant and audit open |
| GET `/api/document-workflow/grants`, `/target`, `/proposals/{uuid}` — Gateway `do_GET`, lines 356–377 | Signed proxy identity; Owner role only; missing identity 401, non-owner 403 | `DocumentWorkflowStore.list_grants(project_id)`, `inspect_target(project_id, relative_path)`, `get_proposal(uuid)` | Project ownership enforcement is delegated to Document Workflow store; not established by the handler alone. Query values are taken from `parse_qs`; duplicate/query-boundary behavior needs tests | UNKNOWN in inspected branch | `tests/test_document_workflow_gateway.py`, `tests/test_cloud_gateway.py::DocumentWorkflowHTTPTests`, `tests/test_dashboard_document_lifecycle_contract.py` | Role/store mapped; project tenant ownership and audit open |
| GET `/api/local-projects`, `/roots`, `/{uuid}` — Gateway `do_GET`, lines 380–407 | Signed proxy identity; Owner role only | `LocalProjectRegistry.reload()`, `list_projects()`, `list_roots()`, `get_project(uuid)`; detail path requires one UUID-shaped segment | Local registry ownership/tenant binding is not proven by this route branch; UUID shape is validation, not authorization | UNKNOWN in inspected branch | `tests/test_local_auth_proxy_project_routes.py::test_allows_only_project_collection_root_and_uuid_reads`; `tests/test_cloud_runner_openapi.py::test_local_project_api_is_owner_only_read_only_and_path_free` | Role/store/test anchor mapped; tenant and audit open |
| GET `/api/jobs` and `/api/jobs/{id}[/logs|/events|/artifacts|/previews...]` — Gateway `do_GET`, lines 446–541 | Signed proxy identity; Owner or Operator for the route family; preview listing/content has an additional Owner-only check | `JobStore.list_recent/get/logs/events`; `ArtifactStore.list_for_job`; preview manager status/content | Job and child-resource tenant ownership is not established by the common role check. Some branches first check job existence; this does not prove caller ownership. Treat tenant scope as UNKNOWN pending #232/#233/#234 | UNKNOWN in inspected branch; verify whether store/service emits audit events | `tests/test_local_auth_proxy_project_routes.py::test_dashboard_job_reads_require_authenticated_session`, `test_forwards_owner_resume_unknown_job_through_authenticated_proxy`; `tests/test_cloud_gateway_job_control.py`; `tests/test_cloud_gateway_artifact_download.py` | Partial; cross-tenant, revoked-session, streaming and audit evidence open |
| GET `/api/runners` — Gateway `do_GET`, line 542 | Signed proxy identity; Owner or Operator; absent/invalid identity returns 401 | `RunnerRegistry.list_workers()` | Registry tenant filtering is not visible in this branch; UNKNOWN | UNKNOWN in inspected branch | `tests/test_cloud_gateway_runner_registry.py`; proxy bounded-read tests in `tests/test_local_auth_proxy_project_routes.py` | Role/store mapped; tenant and audit open |
| POST `/api/terminal/jobs` — Gateway `server.py::do_POST`, lines 875 onward | Signed proxy identity; Owner only; exact same-origin check; valid CSRF required | Validates request; checks `execution_enabled`; resolves workspace through `LocalProjectRegistry.resolve_workspace`; validates a pending grant against subject, session, project, workspace, snapshot, template digest, parameter digest and `terminal.read_only`; reserves grant and creates JobStore row with session-scoped idempotency key | This branch binds grant to subject/session and project/workspace/snapshot, but complete tenant membership authority and transactional revocation/fencing remain dependent on #232–#236. Execution remains disabled until the required isolation gate | UNKNOWN in inspected branch; verify explicit audit event and rollback semantics | `tests/test_cloud_gateway_runner_terminal_grant.py`, `tests/test_terminal_grants.py`, `tests/test_dashboard_contract.py::test_terminal_studio_dashboard_uses_app_authorized_fixed_template_execution` | Strong local authorization checks visible; canonical tenant/audit/host isolation acceptance still open |

## Explicit unknowns and follow-up work

1. Enumerate every remaining Gateway and Proxy regex branch, including exact path normalization, query multiplicity, percent-encoding and malformed-ID behavior.
2. Trace each branch into the service/store implementation and determine whether resource lookup is tenant-scoped or globally keyed.
3. Identify explicit audit writes and assert audit behavior for success, denial, rollback, revocation and retry. Do not infer audit from ordinary application logging.
4. Add or map adversarial two-tenant tests for reads, writes, logs, event streams, artifacts, previews and child resources.
5. Crosswalk Proxy allowlist and forwarding behavior against the Gateway branch for each method/path.
6. Complete the Dashboard DOM action → callback → API helper → Proxy → Gateway → service/store → audit/test matrix.
7. Inspect runtime test collection, skipped tests and host-specific acceptance separately from static test references.

## Gate

This slice is evidence only. #231 remains **IN_PROGRESS**. It does not authorize starting #232 early, merging PR #272, enabling Terminal execution, provisioning cloud resources, changing secrets, enrolling runners or mutating production data.


## 2026-12-05 POST and DELETE dispatch evidence

**Source baseline remains** `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`. Line numbers below refer to that exact source blob, not the evolving WP00-A branch.

### Gateway POST branches

| Method / route | Handler checks and operation observed | Candidate tests | Remaining proof |
|---|---|---|---|
| POST `/api/terminal/jobs` (875–970) | Signed proxy identity; Owner; same-origin + CSRF; requires execution-enabled contract; resolves approved project/workspace snapshot; idempotency key is hashed with subject + session; validates and reserves a pending `terminal.read_only` grant before creating the Job; revokes grant if Job creation fails | `tests/test_cloud_gateway_runner_terminal_grant.py`; `tests/test_terminal_grants.py`; Dashboard fixed-template contract | Canonical tenant membership, grant/job transaction atomicity, audit event and host isolation remain separate gates |
| POST `/api/terminal/grants/{uuid}/revoke`, `/api/terminal/authorize` (973–1018) | Owner + same-origin + CSRF; grant store; revoke rejects missing/consumed/revoked grants; authorize delegates to `issue_terminal_grant` with local registry | `tests/test_terminal_grants.py`; `tests/test_cloud_gateway_runner_terminal_grant.py` | Tenant ownership, revoke-vs-consume concurrency and complete audit evidence |
| POST `/api/document-workflow/grants`, `/grants/{uuid}/revoke`, `/proposals`, `/proposals/{uuid}/approve` (1019–1087) | Owner + same-origin + CSRF; exact request-field sets; actor derived from authenticated subject; store methods `grant_scope`, `revoke_grant`, `propose`, `approve` | `tests/test_cloud_gateway.py::DocumentWorkflowHTTPTests`; `tests/test_document_workflow_gateway.py`; `tests/test_dashboard_document_lifecycle_contract.py` | Project/tenant ownership in store transaction, approval/revocation race semantics and audit coverage for every denial/rollback |
| POST `/api/infrastructure/gates/{name}` (1090–1114) | Owner + same-origin + CSRF; `gate_store.set_enabled` receives actor, confirmation and provider-readiness result | `tests/test_cloud_gateway_infrastructure_api.py::test_gate_enable_requires_owner_confirmation_and_ready_provider`; `test_gate_changes_are_owner_only_and_csrf_protected` | Gate actor audit persistence and tenant/platform-owner policy boundary |
| POST `/api/terminal/templates/{custom-id}/review`, `/import` (1116–1172) | Owner + same-origin + CSRF; review requires exact decision/confirmation/source digest; import delegates to template store with actor subject | `tests/test_cloud_gateway_infrastructure_api.py::test_owner_review_is_explicit_audited_and_never_enables_execution`; `test_command_pack_import_requires_same_origin_and_csrf`; `test_command_pack_import_denies_unauthenticated_access` | Verify persisted audit event shape and authorization/ownership on all imported template reads and mutations |
| POST `/api/terminal/commands/preview` (1173–1212) | Owner or Operator + same-origin + CSRF; validates template and parameters; imported templates are read-only previews | `tests/test_cloud_gateway_infrastructure_api.py::test_terminal_catalog_and_preview_are_authenticated_and_inert`; `test_terminal_preview_rejects_arbitrary_command_fields_and_unknown_templates` | Tenant boundary and explicit negative tests for every role and template owner |
| POST `/api/infrastructure`, `/{uuid}/(start|stop|restart)` (1213–1260) | Owner or Operator + same-origin + CSRF; non-fake provider create additionally requires effective VM-creation gate; lifecycle actions validate UUID and action | `tests/test_cloud_gateway_infrastructure_api.py::test_owner_can_create_list_start_stop_and_delete_fake_resource`; `test_operator_cannot_delete_resource`; `test_independent_gates_default_off_and_persist` | Tenant ownership and audit for resource creation/lifecycle; fake-provider tests do not prove live-provider readiness |
| POST `/api/jobs`, `/{uuid}/resume`, `/{uuid}/cancel`, `/{uuid}/previews` (1261–1410) | Owner or Operator + same-origin + CSRF at family boundary; Local Folder jobs are Owner-only and require registered project, exact snapshot, safe bounded discovery and static-web target; repository jobs require installation authorization and immutable commit resolution; resume/cancel are Owner-only; preview requires successful job and Owner approval for Next runtime | `tests/test_local_auth_proxy_project_routes.py` job create/resume/cancel/preview cases; `tests/test_cloud_gateway.py::HTTPTests`; `tests/test_cloud_gateway_infrastructure_api.py::test_next_preview_requires_completed_build_and_explicit_owner_approval` | Store-level tenant scoping, idempotency collision isolation, no-side-effect denials, job-child ownership and complete audit trace |
| POST `/v1/runner/register`, `/enroll`, `/ping`, `/claim` (1411–1461) | Runner credential via `runner_identity()`; registration records enrollment offline unless live register; heartbeat requires prior registration; claim recovers expired leases and requires registered/eligible Runner through Scheduler | `tests/test_cloud_gateway_runner_registry.py`; `tests/test_runner_agent_gateway_e2e.py` | Trusted credential-to-worker binding, tenant-scoped scheduling and lease fencing are not established by the dispatch branch alone |
| POST `/v1/runner/{job}/terminal-grant`, `/artifacts`, `/heartbeat`, `/checkpoint`, `/logs`, `/finish` (1462–1550) | Runner credential; job ID format; Terminal grant requires running job, matching worker and unexpired lease, exact queued grant reference and job-bound consume; artifact upload enforces content type and bounded size then delegates worker/job validation to ArtifactStore; job lifecycle calls pass authenticated worker to JobStore | `tests/test_cloud_gateway_runner_terminal_grant.py`; `tests/test_cloud_gateway_runner_registry.py`; recovery and artifact test modules | Tenant/principal owner binding, stale lease generation fencing, audit atomicity and cross-tenant artifact access require #233–#236 |
| POST `/api/runners/{worker}/drain|enable` (1551–1580) | Dashboard proxy identity; same-origin + CSRF; Owner; strict worker ID shape; RunnerRegistry drain/enable | `tests/test_local_auth_proxy_project_routes.py::test_forwards_only_csrf_protected_local_runner_drain_and_enable`; `test_local_runner_controls_require_session_csrf_and_empty_payload`; `tests/test_cloud_gateway_proxy_authorization.py` | Tenant scope for Runner administration and audit event proof |
| POST `/api/cloud-runners` (1581–1619) | Owner + same-origin + CSRF; provisioning, owner approval, cloud gate, provider budget, circuit breaker and provider readiness must all pass before service create | `tests/test_local_auth_proxy_project_routes.py::test_forwards_cloud_runner_create_idempotency_key`; `tests/test_cloud_gateway.py::PolicyTests`; `LifecycleTests` | No live cloud provisioning is authorized; test and retain fake/mock-only evidence |
| POST `/v1/runners` (1620–1628) | Separate legacy route uses `self.authorized()` and calls `service.create`; this is not the same path as worker-agent `/v1/runner/*` | `tests/test_cloud_gateway.py::HTTPTests`; lifecycle/policy tests | Document the exact bearer/authority contract and ensure no confused-deputy or unintended cloud activation |

### Gateway DELETE branches

| Method / route | Handler checks and operation observed | Candidate tests | Remaining proof |
|---|---|---|---|
| DELETE `/api/jobs/{job}/previews/{runtime}` (1629–1647) | Owner proxy identity + same-origin + CSRF; loads job and preview manager; calls `previews.stop` | `tests/test_local_auth_proxy.py` preview lifecycle tests; `tests/test_local_auth_proxy_project_routes.py` | Confirm job ownership before preview lookup/stop, tenant binding and revocation races |
| DELETE `/api/infrastructure/{uuid}` (1648–1670) | Owner + same-origin + CSRF; UUID validation; Infrastructure Manager delete | `tests/test_cloud_gateway_infrastructure_api.py::test_owner_can_create_list_start_stop_and_delete_fake_resource`; `test_operator_cannot_delete_resource` | Tenant ownership, deletion audit and no-side-effect denial evidence |
| DELETE `/api/cloud-runners/{id}` (1671–1688) | Owner + same-origin + CSRF; rejects empty or slash-containing ID; calls provider service terminate | `tests/test_cloud_gateway.py::LifecycleTests`; Proxy exact-route tests | Keep provider disabled; prove owner/tenant mapping and termination audit before live use |
| DELETE `/v1/runners/{id}` (1689–1705) | Separate legacy route uses `self.authorized()`, validates a single ID segment and calls `service.terminate` | `tests/test_cloud_gateway.py::LifecycleTests` | Exact legacy bearer authority and resource ownership remain to be mapped |

### Local Auth Proxy forwarding crosswalk

| Method / source range | Proxy-side boundary | Forwarded route families / tests |
|---|---|---|
| GET 548–695 | Public health/session endpoints are separate; preview endpoints use session/preview-cookie checks; other `/api/*` reads require a session and pass exact allowlist + query-shape checks before Gateway forwarding | Jobs, logs, events, artifacts, terminal events, infrastructure, local projects, GitHub reads and Recon; `tests/test_local_auth_proxy_project_routes.py::test_rejects_encoded_path_separators_and_duplicate_query_keys`, `test_rejects_unbounded_or_unapproved_dashboard_read_routes`, `test_allows_bounded_dashboard_job_artifact_runner_and_terminal_reads` |
| POST 714–908 | Same-origin is checked first; login uses pre-auth CSRF and rate limiting; logout requires session + CSRF; every mutation route requires authenticated session + CSRF and exact path/payload/query constraints before Gateway forwarding | Job create/resume/cancel/preview; infrastructure gates/lifecycle; cloud-runner create; Terminal import/review/preview; Runner drain/enable. Tests: `tests/test_local_auth_proxy_project_routes.py` mutation forwarding and denial cases |
| DELETE 909–941 | Same-origin, no query string, authenticated session + CSRF; exact preview and infrastructure patterns; cloud-runner delete limited to one path segment | Preview stop, infrastructure delete, cloud-runner terminate; test coverage is present for infrastructure/preview flows but must be reconciled to every malformed and denied case |

### Cross-cutting findings (do not promote to PASS)

1. Dashboard session checks and role checks are visible at Gateway/Proxy boundaries, but canonical tenant membership and resource-owner scoping are not consistently visible in the inspected handlers. Treat those dimensions as **UNKNOWN**, not PASS, until #232–#234 and #233 store evidence are traced.
2. Runner credential routes are a distinct authority plane from browser sessions. Passing worker IDs into JobStore/ArtifactStore is necessary but not sufficient proof of tenant ownership, current membership, lease-generation fencing or audit atomicity.
3. The legacy plural `/v1/runners` routes use `self.authorized()`; they must not be conflated with the singular `/v1/runner/*` worker-agent API. Their exact token/audience and provisioning policy must be documented separately.
4. Tests listed above are candidate references. This source pass did not execute tests and does not prove every branch, malformed path, query permutation, denial side effect, audit write or tenant-isolation case.
5. No runtime/production DB, secrets, cloud resources, deployment, Runner enrollment or Terminal enablement was changed.

**Status:** this POST/DELETE increment improves source navigation only. #231 remains IN_PROGRESS; do not close it, start #232 early or mark any route family accepted from this document alone.


## 2026-12-05 GET dispatch evidence expansion

**Source:** `tools/cloud_gateway/server.py` at the exact baseline blob recorded above. The following branches were inspected in addition to the initial GET slice.

| Method / route | Handler checks and operation observed | Candidate tests | Remaining proof |
|---|---|---|---|
| GET `/api/terminal/templates`, `/api/terminal/templates/{custom-id}/events` (415–444) | Signed proxy identity; Owner or Operator; reads imported template store and template events; combines built-in and imported templates and exposes an execution-enabled aggregate | `tests/test_cloud_gateway_infrastructure_api.py::test_terminal_catalog_and_preview_are_authenticated_and_inert`; terminal template review/import tests | Tenant ownership and whether event reads expose cross-tenant template history |
| GET `/api/infrastructure/gates`, `/api/infrastructure`, `/api/infrastructure/{uuid}`, `/events` (550–591) | Signed proxy identity; Owner or Operator; reads gate readiness/status, catalog, resource list/detail and event history through Infrastructure Manager | `tests/test_cloud_gateway_infrastructure_api.py::test_unauthenticated_inventory_is_rejected`; `test_owner_can_create_list_start_stop_and_delete_fake_resource`; gate tests | Resource tenant ownership and event-history scope; fake-provider coverage is not live-provider acceptance |
| GET `/api/artifacts/{id}/download` (592–621) | Signed proxy identity; Owner or Operator; opens artifact through ArtifactStore and streams bytes with private/no-store, nosniff and SHA-256 ETag headers | `tests/test_local_auth_proxy_project_routes.py::test_artifact_download_streams_binary_bytes_and_sha256_headers`; `test_artifact_download_requires_authenticated_session` | Handler does not visibly bind artifact to a tenant/job/principal; prove that ArtifactStore.open enforces owner/tenant and job provenance before returning a handle |
| GET `/v1/runner/{job}/workspace-cleanup-status` (622–660) | Runner credential; exact two-segment route and UUID-shaped job; job must be Terminal target and worker must match current or last worker; response computes cleanup_safe only for terminal state, no active lease, matching last worker and allowed terminal outcomes | WP-06 / Terminal cleanup tests and Runner recovery suites; exact HTTP branch coverage must be located | Credential-to-worker trust, lease generation and cross-tenant job binding; map a dedicated HTTP negative test for wrong worker, active lease and non-Terminal job |
| GET `/api/auth/session` (661–670) | Signed proxy identity; returns subject display name, role and CSRF token | `tests/test_local_auth_proxy.py::test_full_login_gateway_session_logout_flow` | Issuer/audience-bound session and canonical membership freshness depend on #232/#248 |
| GET `/api/github/repositories`, `/{owner}/{repo}/refs`, `/projects/{sha}`, `/commits/{sha}` (671–719) | Signed proxy identity; validates repository slug and 40-hex commit; delegates repository access to service methods; refs query accepts one branches/tags kind | `tests/test_cloud_runner_openapi.py::test_repository_catalog_refs_and_commit_routes_are_documented`; `tests/test_dashboard_contract.py::test_project_import_is_authenticated_read_only_and_local_path_free` | Confirm every service method checks GitHub App installation membership and records actor/audit; repository authorization is not tenant resource authorization |
| GET `/api/cloud-runners/status`, `/api/cloud-runners`, `/api/cloud-runners/{id}` (720–735) | Signed proxy identity required; status/list/get are readable without a role predicate in this handler branch | `tests/test_cloud_runner_dashboard_contract.py`; `tests/test_cloud_gateway.py::LifecycleTests` | Explicitly decide whether any authenticated role may see all cloud-runner metadata; tenant and secret-field redaction must be verified in service/public serialization |
| GET `/v1/runners/{id}` (736 onward) | Separate legacy plural route uses `self.authorized()` rather than `proxy_identity()` or `runner_identity()` | Existing Runner lifecycle and OpenAPI contract tests; dedicated live HTTP coverage is Issue #266 | Document exact token/audience, redaction, resource ownership and no-mutation HTTP tests; do not conflate with singular worker-agent API |

### GET-specific observations

- `/healthz` is intentionally public and reports health/provisioning state; it is not a user-data route.
- `/api/recon/*` uses Owner/Operator in the Gateway handler and delegates to the Recon source; tenant and audit semantics remain outside this inspected branch.
- Several route families perform a role check before calling a store, but that alone does not prove tenant scope. In particular, jobs, job logs/events, artifacts, previews, Runner registry, Infrastructure events and cloud-runner metadata require service/store-level ownership evidence.
- Artifact download is a streaming path: authorization must be established before `ArtifactStore.open` returns a file handle. The HTTP handler does not visibly pass a tenant selector to `open`; inspect the store implementation and adversarial tests before accepting it.
- The legacy plural `/v1/runners/{id}` path is distinct from `/v1/runner/{job}/workspace-cleanup-status` and the other singular worker-agent endpoints.

**Status:** GET mapping is still partial. This expansion does not establish full per-route tenant/resource ownership, audit, runtime coverage or adversarial denial behavior. #231 remains IN_PROGRESS.


## 2026-12-05 artifact-download ownership trace — explicit UNKNOWN / implementation gap

**Exact source baseline:** `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`. This is a static source review, not a live exploit test.

### Observed source chain

1. Gateway `tools/cloud_gateway/server.py::do_GET`, lines 592–621:
   - `GET /api/artifacts/{artifact_id}/download` verifies a signed Proxy identity and restricts role to `owner` or `operator`.
   - It extracts the artifact ID and calls `ArtifactStore.open(artifact_id)`.
   - The handler does not pass authenticated subject, tenant ID, project ID, job ID or a parent-resource ownership predicate to the store before streaming bytes.
2. `tools/cloud_gateway/artifacts.py::ArtifactStore`, baseline blob `597498d8f8447cb04d43c934bc90bc957aff7f49`:
   - The SQLite artifact table is globally keyed by artifact `id`; recorded columns are `job_id`, `worker_id`, name, storage key, size, digest and creation time. There is no tenant or principal owner column.
   - `get(artifact_id)` selects by artifact ID only; `open(artifact_id)` calls that global lookup and verifies file integrity, not caller ownership.
   - `list_for_job(job_id)` scopes by job ID but the artifact ID download path does not first resolve and authorize that parent job.
3. `tools/cloud_gateway/job_control.py::JobStore`, baseline blob `c89f0e233ab62586f7846523290218310502e3dd`:
   - The current jobs schema is keyed by globally unique job ID and records repository/commit/target/lifecycle/worker fields, with no canonical tenant/principal ownership column in the inspected schema.
4. Existing HTTP tests in `tests/test_cloud_gateway_artifact_download.py`, blob `d19d3234853e25b25e258dcab82879166f878cf2`:
   - Prove Owner download bytes/hash, unauthenticated denial, Viewer denial and tamper detection.
   - They do not create two principals/tenants, attempt cross-tenant artifact-ID substitution, verify parent-job ownership, assert audit events, or assert no unauthorized read side effect.
5. Existing `tests/test_cloud_gateway_artifacts.py`, blob `c1506405b349d2033314dc039aedf0c76c611add`, proves upload lease worker matching, size/name validation, integrity and retention, but does not prove tenant-scoped reads.

### Classification

| Dimension | Evidence result |
|---|---|
| Authentication | PASS for signed Proxy identity at Gateway handler |
| Role | PASS for Owner/Operator allowlist; Viewer denied |
| Artifact identifier / storage integrity | PASS for UUID validation, regular-file checks and SHA-256 verification |
| Canonical tenant owner | **UNKNOWN / not represented in inspected ArtifactStore schema** |
| Parent job owner resolution before download | **NOT OBSERVED in Gateway handler or ArtifactStore.open** |
| Principal-to-artifact authorization | **NOT OBSERVED** |
| Audit event for successful/denied download | **UNKNOWN; no explicit audit write in inspected branch** |
| Cross-tenant HTTP negative test | **MISSING** |
| Unauthorized side-effect/read non-disclosure test | **MISSING** |

### Required remediation / downstream ownership

- #233 must add canonical tenant ownership and tenant-first ArtifactStore/JobStore APIs, parent-child integrity, quarantine of ambiguous legacy rows and two-tenant store tests. No implicit default tenant.
- #234 must derive the caller's canonical tenant/principal from #232/#248, resolve the artifact's parent job using a tenant-scoped API, authorize the requested download capability, and only then open/stream the artifact. Caller-supplied tenant or principal values must not be trusted.
- #235 must add two-tenant live HTTP tests for artifact ID substitution, cross-tenant job/artifact download, Owner/Operator/Viewer role matrix, unauthenticated/expired/revoked sessions, response non-disclosure, unchanged store state and required audit behavior.
- #236 must cover membership revocation and download-vs-revocation concurrency where streaming authorization lifetime requires a defined policy.

**Do not mark this route PASS for tenant/resource authorization.** No code, database, artifact, production state or credentials were changed in this review.


## 2026-12-05 — Work Playlist authority classification

- `work-playlist` is a static Dashboard view that calls only public GitHub REST GET endpoints for public repository Issues and Pull Requests.
- No DCP Gateway, Local Auth Proxy, tenant-scoped store, authenticated service route, or GitHub write token is used by this view.
- Queue checkpoint and review marks are stored in the current browser's `localStorage`; no server-side owner/tenant claim is made.
- Classification: PUBLIC_READ_ONLY / BROWSER_LOCAL_STATE. No repository mutation authority exists in the view.
- This is not evidence that the other Dashboard actions are correctly authorized; complete the route-by-route matrix before WP00-A acceptance.
