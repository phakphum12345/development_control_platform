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
