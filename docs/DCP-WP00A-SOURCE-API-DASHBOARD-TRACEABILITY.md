# WP00-A Source, API, Dashboard and Test Traceability — 2026-12-04

**State:** IN_PROGRESS — first source-to-test mapping slice; not complete acceptance.  
**Latest repository baseline:** `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`. Earlier b805/a221 audit snapshots remain historical.  
**Delivery branch:** rebuilt from the verified current `main` baseline; PR #247 audit/WBS has merged.  
**Issue:** #231, child of #230.

## 1. Inventory boundary

The recursive Git tree for the baseline returned 410 entries, comprising 381 files and 29 directories, with `truncated=false`. It includes 94 docs files, 125 test files, 107 tools files, and 10 workflow files. These counts are structural only; they do not prove imports, runtime test collection, route coverage or acceptance.

Relevant source snapshots:
- `tools/cloud_gateway/server.py` blob `91849151083f66ed2b611270f18ce5a34869c98a` — HTTP Gateway method/path dispatch.
- `tools/local_auth_proxy.py` blob `23fd3e72c197a36b48bd9d103c968978af770358` — same-origin session/CSRF proxy and route allowlist.
- `dashboard/index.html` blob `1a72ca2096cb5aa377746cb9c5c8a686dab445fb` — Dashboard views, DOM IDs, handler registry and browser API calls.
- `schemas/cloud-runner-gateway.openapi.yaml` blob `0ac5c35fdc91fab8a92f085489b420ed4ce66faf` — documented OpenAPI subset.
- `tools/cloud_gateway/service.py` blob `6140e4433f4ea9f4b6dce24f87fac489844cba74` — service façade; method/path dispatch is in `server.py`.

## 2. Gateway route-family inventory

This table records route families observed in the method dispatch. Parameterized patterns are abbreviated; exact regex and validation remain in the source. Test references identify relevant existing coverage, not a claim that every method/route permutation is covered.

| Method | Route family / operation | Primary implementation | Existing test evidence | Mapping state |
|---|---|---|---|---|
| GET | `/healthz`, `/api/auth/session` | Gateway `server.py::do_GET`; Proxy `local_auth_proxy.py::do_GET` | `tests/test_cloud_gateway.py::HTTPTests.test_auth_and_health`; `tests/test_local_auth_proxy.py::LocalAuthProxyEndToEndTests.test_full_login_gateway_session_logout_flow` | Source/test mapped; session trust integration remains open |
| POST | `/api/auth/login`, `/api/auth/logout` | Local Auth Proxy `do_POST` | `tests/test_local_auth_proxy.py::test_full_login_gateway_session_logout_flow`; `test_origin_and_csrf_protections_fail_closed` | Source/test mapped |
| GET | `/api/github/repositories`, repository refs, commit and project inspection | Gateway `do_GET`; Proxy allowlisted read routes | `tests/test_cloud_runner_openapi.py::test_repository_catalog_refs_and_commit_routes_are_documented`; `tests/test_dashboard_contract.py::test_project_import_is_authenticated_read_only_and_local_path_free` | OpenAPI + source + tests mapped; full authorization matrix pending |
| GET | `/api/local-projects`, `/roots`, `/{project_id}` | Gateway `do_GET`; Proxy exact allowlist | `tests/test_local_auth_proxy_project_routes.py::test_allows_only_project_collection_root_and_uuid_reads`; `tests/test_cloud_runner_openapi.py::test_local_project_api_is_owner_only_read_only_and_path_free` | Source/test mapped; tenant ownership gate pending |
| GET/POST | `/api/document-workflow/grants`, `target`, `proposals`, `proposals/{id}`, `approve`, `revoke` | Gateway `do_GET`/`do_POST` | `tests/test_document_workflow_gateway.py`; `tests/test_cloud_gateway.py::DocumentWorkflowHTTPTests`; `tests/test_dashboard_document_lifecycle_contract.py` | Lifecycle mapped; per-route tenant matrix pending |
| GET/POST | `/api/jobs`, `/{id}`, `logs`, `events`, `artifacts`, `resume`, `cancel` | Gateway `do_GET`/`do_POST`; Proxy read/mutation routes | `tests/test_local_auth_proxy_project_routes.py::test_dashboard_job_reads_require_authenticated_session`; `test_forwards_owner_resume_unknown_job_through_authenticated_proxy`; `test_forwards_owner_job_cancellation_through_authenticated_proxy`; `tests/test_local_auth_proxy.py::test_job_creation_proxy_forwards_idempotency_key_and_owner_csrf` | Partial; all child-resource ownership and denial side effects need matrix |
| GET/POST/DELETE | `/api/jobs/{id}/previews`, `/{runtime_id}`, content and stop | Gateway `do_GET`/`do_POST`/`do_DELETE`; Proxy preview routes | `tests/test_local_auth_proxy.py::test_preview_proxy_requires_session_and_sandboxes_preview_documents`; browser engine E2E tests in same module | Partial; cross-tenant and revoked-session streaming cases pending |
| GET | `/api/runners`, `/api/runners/{worker}` | Gateway `do_GET`; Proxy bounded read allowlist | `tests/test_cloud_gateway_runner_registry.py`; `tests/test_local_auth_proxy_project_routes.py::test_allows_bounded_dashboard_job_artifact_runner_and_terminal_reads` | Source/test mapped; worker tenant binding and role matrix pending |
| POST/DELETE | `/api/runners/{worker}/drain`, `enable` | Gateway `do_POST`/`do_DELETE`; Proxy CSRF forwarding | `tests/test_local_auth_proxy_project_routes.py::test_forwards_only_csrf_protected_local_runner_drain_and_enable`; `test_local_runner_controls_require_session_csrf_and_empty_payload` | Partial; lease/tenant authorization gate pending |
| GET/POST | `/api/terminal/templates`, template events/review/import, command preview, authorize, jobs, grants revoke | Gateway `do_GET`/`do_POST`; Proxy allowlist and CSRF forwarding | `tests/test_cloud_gateway_infrastructure_api.py` terminal catalog/import/review cases; `tests/test_cloud_gateway_runner_terminal_grant.py`; `tests/test_local_auth_proxy_project_routes.py::test_forwards_csrf_protected_terminal_studio_actions` | Source/test mapped; OS isolation and target-host acceptance remain BLOCKED |
| GET/POST/DELETE | `/api/infrastructure/gates`, inventory, resource lifecycle and delete | Gateway `do_GET`/`do_POST`/`do_DELETE`; Proxy CSRF routes | `tests/test_cloud_gateway_infrastructure_api.py`; `tests/test_local_auth_proxy_project_routes.py::test_forwards_fake_infrastructure_create_lifecycle_and_delete` | Simulation path covered; live provisioning must remain disabled |
| GET/POST/DELETE | `/api/cloud-runners/status`, collection and resource lifecycle | Gateway `do_GET`/`do_POST`/`do_DELETE`; Proxy restricted collection forwarding | `tests/test_cloud_runner_dashboard_contract.py`; `tests/test_cloud_gateway.py::LifecycleTests` | Partial; provider remains disabled and no cloud provisioning authorized |
| GET | `/api/artifacts/{id}/download` | Gateway `do_GET`; Proxy authenticated streaming route | `tests/test_local_auth_proxy_project_routes.py::test_artifact_download_streams_binary_bytes_and_sha256_headers`; `test_artifact_download_requires_authenticated_session` | Source/test mapped; tenant/job/lease provenance matrix pending |
| GET/POST | `/v1/runner/register`, `enroll`, `ping`, `claim` and job-bound runner operations | Gateway `do_GET`/`do_POST` under `/v1/runner/` | `tests/test_cloud_gateway_runner_registry.py`; `tests/test_cloud_gateway_runner_terminal_grant.py`; `tests/test_runner_agent_gateway_e2e.py` | Partial; enrollment/connection/execution authority issue #239 remains open |
| GET | `/api/recon/*` | Gateway `do_GET`; Proxy requires owner session | `tests/test_local_auth_proxy.py::test_recon_reads_require_owner_session_and_use_gateway_proxy` | Source/test mapped; route-by-route scope pending |

**Method boundary:** Gateway exposes `do_GET`, `do_POST` and `do_DELETE` dispatch in the inspected source. Proxy exposes the same method families and explicit unsupported-method behavior. The source includes an explicit test that unsupported HTTP methods are not dispatched (`tests/test_cloud_gateway_proxy_authorization.py::test_unsupported_http_methods_are_not_dispatched`). Do not infer PUT/PATCH support from OpenAPI or UI declarations without a handler.

## 3. Dashboard view-to-handler crosswalk

The in-page `CODE_NAV_MAPPINGS` registry in `dashboard/index.html` declares 23 views. It is a static source map, not a runtime call-graph engine or proof of server authorization.

| View ID | UI label | Main handler / behavior | Relevant test |
|---|---|---|---|
| contact | Contact | `initContactUI`; local mailto draft | `test_dashboard_contract.py::test_contact_form_prepares_mailto_without_claiming_delivery` |
| home | Overview | DOM and browser-local registry | `test_all_tool_views_exist` |
| project-import | Project Import | `initProjectImport`; authenticated read-only repository/local catalogs | `test_project_import_is_authenticated_read_only_and_local_path_free` |
| dev-tools | Emulators & VS Code | Copy local commands; browser does not execute them | `DevEnvironmentDashboardContractTests` |
| ui-routes | UI Route Manager | Browser-local route registry | `test_ui_route_manager_and_sandbox_simulator_contract`; route validation tests |
| ui-simulator | UI Simulator | Sandboxed iframe preview | `test_ui_route_manager_and_sandbox_simulator_contract` |
| route-colors | Route Color Manager | Browser-local presentation palette | `test_shared_route_color_manager_is_centralized_and_safe` |
| repo | Repository Explorer | Public GitHub metadata | `test_public_research_and_private_github_app_import_are_separate` |
| pr | Pull Request Review | Public PR/check metadata; no approval authority | `test_public_research_and_private_github_app_import_are_separate` |
| workspace | GitHub Workspace | Public repository/branch metadata | `test_all_tool_views_exist` |
| evidence | SHA & Evidence | Local structural evidence form | `test_evidence_requires_full_sha_and_url_for_pass` |
| gates | Quality Gate Planner | Local checklist; UNKNOWN default | `test_unknown_is_default_for_gate_results` |
| checkpoint | Checkpoint Builder | Local Markdown generation | `test_exports_and_checkpoint_tools_exist` |
| document-generator | Document Generator | Browser-local generation + owner-approved Document Workflow API | `tests/test_dashboard_document_lifecycle_contract.py` |
| audit | Audit & Safety | Local checklist only, not persistent audit log | `test_exports_and_checkpoint_tools_exist` |
| github-api | Research OS API | Staged read-only integration | `test_public_research_and_private_github_app_import_are_separate` |
| account | Password Login | Same-origin Proxy session/login/logout | `tests/test_local_auth_proxy.py::test_full_login_gateway_session_logout_flow` |
| code-navigator | Code Navigator | Static `CODE_NAV_MAPPINGS` and DOM inspection | `test_code_navigator_mapping_is_explicit_safe_and_route_aware`; mapping references resolve |
| cloud-runners | Cloud Runner Control | Proxy → Gateway runner/job APIs | `tests/test_cloud_runner_dashboard_contract.py` |
| infrastructure | Infrastructure Manager | Proxy → simulation-only infrastructure APIs and gates | `tests/test_cloud_gateway_infrastructure_api.py` |
| repo-selector | Account & Repo | Public GitHub user/repository selection | `test_shared_github_account_and_repository_selector_contract` |
| user | User Explorer | Public GitHub profile metadata | `test_public_research_and_private_github_app_import_are_separate` |
| terminal-studio | Terminal Studio | Proxy → terminal catalog/grant/job APIs | `tests/test_dashboard_contract.py::test_terminal_studio_dashboard_uses_app_authorized_fixed_template_execution`; terminal grant tests |

## 4. Test modules mapped to route families

- Gateway dispatch/policy/lifecycle: `tests/test_cloud_gateway.py`.
- Proxy mutation role boundary: `tests/test_cloud_gateway_proxy_authorization.py`.
- Login/session/CSRF/recon and preview browser E2E: `tests/test_local_auth_proxy.py`.
- Proxy route allowlist, artifacts, runner actions, job actions, Terminal and infrastructure mutations: `tests/test_local_auth_proxy_project_routes.py`.
- Dashboard views, DOM, navigator, browser control and accessibility contracts: `tests/test_dashboard_contract.py`.
- Document write lifecycle and exact-content approval: `tests/test_dashboard_document_lifecycle_contract.py`, `tests/test_document_workflow_gateway.py`.
- Runner OpenAPI and dashboard contracts: `tests/test_cloud_runner_openapi.py`, `tests/test_cloud_runner_dashboard_contract.py`.
- Infrastructure, command-pack import and terminal preview: `tests/test_cloud_gateway_infrastructure_api.py`.
- Runner registry, lease and terminal grants: `tests/test_cloud_gateway_runner_registry.py`, `tests/test_cloud_gateway_runner_terminal_grant.py`.

## 5. Confirmed gaps / acceptance not yet met

1. This first mapping is route-family level. It does not enumerate every concrete regex path, method, auth predicate, role, tenant selector, resource-owner lookup, scoped store method, transaction boundary, audit event and negative test for each handler.
2. The OpenAPI schema currently documents a subset of the live Gateway/Proxy dispatch surface. Schema completeness must be measured against actual handlers, not inferred from the schema alone.
3. The Dashboard navigator records view/handler/service/test references but explicitly does not provide a runtime call graph or CI fetch. Each interactive DOM action still needs direct mapping to the exact API call and authorization capability.
4. Existing tests include role/CSRF and selected negative cases; there is not yet a complete route-by-route two-tenant matrix proving no unauthorized read, write, streaming or side effect.
5. Test-file path counts and AST declarations do not establish runtime collection or execution. Exact workflow/job evidence and skip/fixture conditions must be catalogued separately.
6. Production module-to-test mapping outside the Gateway, Proxy, Dashboard and OpenAPI slice is not complete.

## 6. Next WP00-A actions

- Expand the route table into one row per exact route/method/regex and record auth class, tenant scope, parent-resource owner resolution, scoped store call, audit event and positive/negative tests.
- Diff all OpenAPI paths against the live handlers and document missing/extra endpoints.
- Expand Dashboard mapping from 23 view records to every interactive DOM action and concrete API path.
- Inventory all 10 workflows and their path filters, permissions, runners, test commands, artifacts, skip conditions and target-host distinctions.
- Complete module → test → workflow mapping for every production package under `tools/`, then classify historical/current/proposal/acceptance documents.
- Reconcile stale PR candidates #180–#229 without duplicate identity, runner or application-control implementations.

**Current WP00-A status remains IN_PROGRESS.** This document is a source-backed first slice; it is not final acceptance and does not authorize any runtime, cloud, database, secret or runner mutation.


## 7. Workflow inventory

The ten workflow files below were read from the current main baseline. The inventory records triggers and operational boundaries; it does not claim that every job ran for every PR.

| Workflow | Trigger / runner / timeout | Main purpose and evidence | Boundary / WP00-A note |
|---|---|---|---|
| `.github/workflows/validate-control-plane.yml` | `pull_request`, push to main, manual dispatch; Ubuntu validation plus Windows launcher and WP-06 jobs; optional self-hosted Windows job; no explicit job-level `timeout-minutes` found | Python unittest suite, dependency audit, dashboard JS syntax, AST test inventory artifact, Chromium/Firefox/WebKit browser checks, schema validation, Windows launcher and WP-06 tests | Primary required checks include `validate`, Windows dynamic-port and WP-06. Optional self-hosted acceptance requires explicit dispatch input and is not an automatic target-host PASS. |
| `.github/workflows/local-first-emulator.yml` | `pull_request`, push to main, manual dispatch; Ubuntu and Windows; no explicit job-level timeout found | Linux minimal Gateway health/auth/safe-default emulator; Windows local stack and browser-to-Gateway authentication E2E | Supplies Linux Minimal Emulator and Windows Auth Proxy + Gateway contexts. |
| `.github/workflows/cross-platform-recovery.yml` | Current main: PR/push path filters plus manual dispatch; Ubuntu + Windows matrix; 20-minute job timeout | JobStore recovery, authenticated Runner checkpoint, Local Runner interruption/heartbeat/hardlink, Proxy recovery, Flutter executor and Linux sandbox/Terminal recovery tests | Supplies two branch-protection-required contexts. Main's path filters omit unrelated source/test paths (including Project Intelligence), so those required contexts can be absent. PR #263 removes those filters so this required workflow runs for every PR and main push; verify its exact-head CI before merging. |
| `.github/workflows/cloud-gateway-live-smoke.yml` | Manual dispatch only; Ubuntu; 5-minute timeout; opt-in input defaults false | GET-only live Gateway health and bearer-authentication preflight | Uses configured live URL/token secrets. Not run during this audit; no live environment or secret access authorized. |
| `.github/workflows/deploy-pages.yml` | Push to main for Dashboard/workflow paths, or manual dispatch; Ubuntu | Publishes static `dashboard/` artifact to GitHub Pages | Deploy job has `pages: write` and `id-token: write`; this is a deployment workflow and was not invoked. Static publication does not deploy Gateway/Runner. |
| `.github/workflows/macos-cloud-runner.yml` | Manual dispatch only; Ubuntu; 5-minute timeout; explicit opt-in plus two repository safety variables | Validates and dispatches a cloud runner provider request | Provisioning remains OFF and must not be dispatched; no cloud spend or enrollment authorized. |
| `.github/workflows/package-release.yml` | PR path filter for Dashboard/packaging/workflow; manual version dispatch; published release event; Windows | Builds PWA/portable ZIP/Windows installer and uploads artifacts | Packaging is not release acceptance or signing proof. No release/publish action performed. |
| `.github/workflows/static.yml` | Manual dispatch only; Ubuntu | Prints notice directing use of `deploy-pages.yml` | Duplicate Pages workflow is intentionally disabled; no deployment. |
| `.github/workflows/windows-psec-host-acceptance.yml` | PR/push path filters for PSEC source/tests/workflow; manual dispatch; GitHub-hosted Windows; 15-minute timeout | NTFS handle-relative ACL and AppContainer effective-access tests plus PSEC API availability artifact | Workflow labels itself a GitHub-hosted API availability probe, not supported user-host acceptance. It cannot close #237/#238 by itself. |
| `.github/workflows/dcp-automation-controller.yml` | Pull-request path filters, 30-minute schedule and manual dispatch; Ubuntu; 5-minute timeout | Read-only issue/dependency queue, unit tests and 14-day queue artifact | Read-only planning only; does not mutate issues/PRs, execute queued code, enroll runners or merge. The schedule is active only after merge to main. |

### Workflow permission and trigger observations

- The core validation/emulator/recovery and PSEC workflows declare `contents: read`; the static Pages deployment elevates only the deploy job with `pages: write` and `id-token: write`.
- The live smoke workflow is opt-in and references configured secrets; it was not dispatched.
- Cloud runner provisioning is doubly gated by explicit dispatch input and repository variables; it was not dispatched.
- The self-hosted Windows acceptance job in the validation workflow is opt-in and may remain SKIPPED on normal PR runs.
- Several Actions use major-version tags (for example `actions/checkout@v7`, `actions/setup-python@v6`, `actions/upload-artifact@v4`) rather than immutable commit SHAs. Track pinning/provenance hardening under #244; do not alter action pins without compatibility review.
- The recovery workflow's path-filter/required-check mismatch is a real CI orchestration gap. The proposed #263 correction is an execution-gate repair, not a test bypass.



## 8. Prior WP00B/WP00C evidence and current CEEP test inventory

### Historical mapping documents

- `docs/DCP-WP00B-DASHBOARD-CODE-NAVIGATOR-ACCEPTANCE.md` (blob `fdab2cac6f67e8d639380d8486f71c1dd0e5d4ea`) records 23 navigation tabs, 23 Code Navigator mappings, 18/18 Project Import DOM IDs, 25/25 Document Generator DOM IDs, and 57 declared test references across 14 test files. It explicitly leaves the full Dashboard event → handler → service trace open.
- `docs/DCP-WP00C-TEST-WORKFLOW-INVENTORY-2026-11-25.md` (blob `fe262af7d3617b32789d5f28365eaca3ed12f74b`) is an older snapshot at `875b7fd575b60cbfb3fea6d21343915ebf2a2633`: 110 Python `test_*.py` modules, 1,034 source test definitions, 27 skip decorators and 26 runtime skip calls. Its own status is PARTIAL and it must not be used as the current count.

### Newer CEEP run evidence

DCP CEEP audit workflow from PR #262 ran against head `75a74f097d2cf345a5cad3943d950041189237a5` (the only source/workflow change in that PR is the CEEP workflow file; application source corresponds to audited main baseline `b805b4acad967116d124ed0b8b4ef49e451c4d6a`).

- Workflow run: [47195845320](https://github.com/phakphum12345/development_control_platform/actions/runs/47195845320).
- Audit job: `144573584082` — SUCCESS.
- Artifact: `dcp-ceep-audit-evidence`, artifact ID `15770348707`.
- Full unittest discovery: **1,134 tests**, completed in 113.610 seconds; job conclusion SUCCESS.
- AST source inventory: 117 modules; 1,112 declared test definitions; 0 parse errors; 111 lifecycle hooks; 30 skip decorators; 29 runtime skip call sites; 0 pytest fixture decorators; 0 parametrize decorators; 19 subprocess call sites.
- Local Mode Doctor: PASS.
- Project Intelligence: UNKNOWN at that head because root-level split `requirements-*.txt` manifests were not recognized. This is the defect corrected by PR #263; do not count the older UNKNOWN as a successful detection.

These are distinct measures: 1,134 runtime test executions vs 1,112 AST declarations. The mismatch is not necessarily a defect because unittest discovery and AST method-name counting have different semantics. The AST inventory is a source declaration census, not a collection report.

### Remaining WP00-C closure work

- Re-run the CEEP inventory after PR #263 is integrated and compare exact outputs.
- Classify all 30 skip decorators and 29 runtime skip sites by condition, platform, reason and required acceptance alternative.
- Inspect the 19 subprocess call sites for process ownership, timeout, cleanup and test isolation semantics.
- Record unittest collection/runtime counts separately for each workflow job; matrix jobs execute different subsets.
- Map every test module and requirement to source modules, API route families, workflow jobs and acceptance evidence. Do not infer this from filename similarity alone.


## 9. Verified production-module → test-module import crosswalk (core slice)

The following edges were verified from test-module imports on the current main source baseline. This is stronger than filename similarity, but still not a complete proof of every function, branch or requirement being exercised.

| Production module(s) | Importing test module(s) | Test responsibility |
|---|---|---|
| `tools/cloud_gateway/server.py`, `service.py`, `policy.py`, `store.py` | `tests/test_cloud_gateway.py`; `tests/test_cloud_gateway_artifact_download.py`; `tests/test_cloud_gateway_infrastructure_api.py` | HTTP dispatch, service integration, policy defaults, runner store lifecycle, artifact download and infrastructure routes |
| `tools/cloud_gateway/job_control.py` | `tests/test_cloud_gateway_job_control.py`; `tests/test_cloud_gateway_artifacts.py`; `tests/test_cloud_gateway_artifact_download.py`; `tests/test_cloud_gateway_scheduler_integration.py`; `tests/test_local_runner_pipeline_e2e.py` | Durable job state, checkpoint/replay, artifact association, scheduler integration and end-to-end Runner pipeline |
| `tools/cloud_gateway/artifacts.py` | `tests/test_cloud_gateway_artifacts.py`; `tests/test_cloud_gateway_artifact_download.py`; `tests/test_local_runner_pipeline_e2e.py` | Artifact store, digest/metadata and download/provenance path |
| `tools/cloud_gateway/scheduler.py`, `runner_registry.py`, `infrastructure.py` | `tests/test_cloud_gateway_scheduler_integration.py`; `tests/test_cloud_gateway_runner_registry.py`; `tests/test_cloud_gateway_infrastructure_api.py` | Capability-aware scheduling, worker registration/heartbeat and infrastructure lifecycle |
| `tools/cloud_gateway/oidc_auth_service.py`, `oidc_client.py`, `oidc_config.py`, `oidc_session_store.py` | `tests/test_cloud_gateway_oidc_auth_service.py`; `tests/test_cloud_gateway_oidc_session_store.py` | OIDC provider/auth service and persistent session-store behavior |
| `tools/cloud_gateway/infrastructure_gates.py`, `tools/cloud_gateway/terminal_templates.py` | `tests/test_cloud_gateway_infrastructure_api.py` | Infrastructure gate state and terminal catalog/import/review behavior |
| `tools/document_workflow/gateway.py`, `tools/local_runner_agent/local_project.py` | `tests/test_document_workflow_gateway.py`; `tests/test_cloud_gateway.py` | Document grant/proposal/approval/readback and local project scope |
| `tools/local_auth_proxy.py` | `tests/test_local_auth_proxy.py`; `tests/test_local_auth_proxy_project_routes.py` | Session, CSRF, same-origin routing, route allowlist, artifacts, runner/job/Terminal/infrastructure proxy behavior |
| `tools/local_runner_agent.client`, `execution`, `pipeline`, `service`, `workspace`, `local_project`, `checkout`, `terminal_executor`, `terminal_isolation` | `tests/test_local_runner_pipeline_e2e.py`; `tests/test_local_runner_agent.py`; `tests/test_runner_preflight.py` | Runner agent, source checkout, workspace, build/test pipeline, terminal execution and isolation assessment |
| `tools/project_intelligence.py`, `tools/universal_runner_factory.py` | `tests/test_project_intelligence.py` | Bounded project discovery, manifest/framework classification and runner-profile generation |

### Core source/test edges not yet closed

- The import crosswalk does not prove route-by-route authorization, full branch coverage, correct tenant scope or absence of unauthorized side effects.
- The OIDC crosswalk does not complete issuer/audience-bound session acceptance; #248 remains the integration gate.
- The Runner import crosswalk does not complete lease fencing, enrollment/revocation or supported-host execution authority; #236/#239 remain open.
- Terminal test imports do not prove OS isolation; #238/#240 remain hard gates and templates stay disabled.
- Production modules outside this core slice (provider adapters, Azure/Orka, GitHub App, network policy, safe HTTP, local project lifecycle, recovery, packaging, etc.) still need explicit test and workflow mapping.



## 10. Documentation freshness and evidence classification

| Document / artifact | Classification at this audit | Correct use |
|---|---|---|
| `docs/DCP-CEEP-PROTOCOL.md` | Current adopted operating protocol (v1.0) | Governs execution, evidence, checkpoints and merge gates |
| `docs/DCP-CEEP-UNIVERSAL-v2.0.md` and `docs/DCP-CEEP-V2-MIGRATION.md` | Proposal only; not adopted | Do not replace v1.0 controls with proposal language |
| `checkpoints/DCP-CEEP-CONTINUITY.md` | Historical checkpoint captured 2026-11-14 | Useful for old WP-18 history only; must be refreshed before use as live continuity state |
| `docs/DCP-CURRENT-MAIN-AUDIT-2026-12-04.md` merged from PR #247 | Current-main audit snapshot, IN_PROGRESS | Live PR/issue metadata must be re-fetched; not final acceptance |
| `docs/DCP-MASTER-WBS-DEPENDENCY-GRAPH.md` in PR #247 | Active delivery register | Dependency and exit-evidence planning, not implementation proof |
| `docs/DCP-IMPLEMENTATION-STATUS.md` | Historical baseline plus current-main reconciliation appended in PR #247 | Read the latest reconciliation section; earlier baseline is not current-main proof |
| `docs/DCP-REQUIREMENTS-TRACEABILITY.md` | Historical baseline plus current-main task mapping appended in PR #247 | Use exact source/test/evidence references; several workstreams remain IN_PROGRESS/UNKNOWN |
| `docs/DCP-TEST-AND-ACCEPTANCE-MATRIX.md` | Historical baseline plus 2026-12-04 exact-main snapshot | Historical test counts are not current; re-fetch exact-head CI |
| `docs/DCP-REPOSITORY-INVENTORY.md` | 2026-11-30 historical snapshot plus 2026-12-04 reconciliation | Use latest reconciliation only for present state |
| `docs/DCP-WP00B-DASHBOARD-CODE-NAVIGATOR-ACCEPTANCE.md` | Historical WP00-B source mapping | Confirms 23-view registry/reference checks; full event/service trace remains open |
| `docs/DCP-WP00C-TEST-WORKFLOW-INVENTORY-2026-11-25.md` | Historical WP00-C inventory, PARTIAL | Do not use its 1,034 test-definition count as current |
| `docs/DCP-WP00A-SOURCE-API-DASHBOARD-TRACEABILITY.md` | Current WP00-A first slice, IN_PROGRESS (this PR) | Source-backed route-family and test crosswalk; remaining gaps listed explicitly |
| PRs #225–#229 | Design/governance proposals until merged and reconciled | Contracts and runbooks are not runtime enforcement or acceptance |
| `docs/DCP-WINDOWS-PSEC-ISOLATION.md` and PSEC filesystem authorization design | Architecture/acceptance plan | Does not prove target-host PSEC capability or enforced isolation |
| `docs/DCP-WP06-WINDOWS-TARGET-HOST-ACCEPTANCE.md` | Target-host acceptance procedure | Requires supported Windows NTFS host evidence; hosted CI is not equivalent |

### Stale-document rules

- Preserve old snapshots as historical evidence; do not rewrite them to pretend they were authored on the current baseline.
- Current status belongs in the dated reconciliation section and in the active WBS register.
- A design, ADR, architecture diagram, checklist or target-host procedure is not implementation evidence.
- A CI workflow conclusion is not sufficient if the required internal artifact says BLOCKED/UNKNOWN or if a target-host run was skipped.
- Reconcile duplicated identity, tenant, persistence, runner and Application Control documents against the canonical workstream before merging older PRs #180–#229.


## 11. Per-module skip and subprocess source inventory

The following counts come from the AST artifact in run [47195845320](https://github.com/phakphum12345/development_control_platform/actions/runs/47195845320), artifact ID `15770348707`. They count source call sites, not actual skips or subprocess executions at runtime.

| Test module | Skip decorators | Runtime skip call sites | Subprocess call sites |
|---|---:|---:|---:|
| `tests/test_browser_test.py` | 0 | 3 | 0 |
| `tests/test_cloud_gateway_orka_bootstrap.py` | 0 | 0 | 1 |
| `tests/test_cloud_gateway_runner_bootstrap.py` | 0 | 0 | 1 |
| `tests/test_document_workflow_writer.py` | 0 | 1 | 0 |
| `tests/test_linux_sandbox.py` | 4 | 0 | 3 |
| `tests/test_local_auth_proxy.py` | 3 | 2 | 2 |
| `tests/test_local_browser_testing.py` | 1 | 0 | 0 |
| `tests/test_local_project_registry.py` | 0 | 2 | 0 |
| `tests/test_local_project_snapshot.py` | 0 | 2 | 0 |
| `tests/test_local_runner_artifacts.py` | 0 | 1 | 0 |
| `tests/test_local_runner_execution.py` | 3 | 0 | 0 |
| `tests/test_local_runner_hardlink_containment.py` | 0 | 1 | 0 |
| `tests/test_local_runner_heartbeat_io_integration.py` | 1 | 0 | 0 |
| `tests/test_local_runner_pipeline_e2e.py` | 5 | 0 | 0 |
| `tests/test_local_runner_workspace.py` | 0 | 3 | 1 |
| `tests/test_local_runtime.py` | 1 | 2 | 0 |
| `tests/test_local_web_build.py` | 2 | 1 | 0 |
| `tests/test_protected_bootstrap_transaction.py` | 0 | 2 | 4 |
| `tests/test_runner_agent.py` | 1 | 1 | 0 |
| `tests/test_sqlite_security.py` | 1 | 0 | 0 |
| `tests/test_terminal_executor.py` | 3 | 3 | 2 |
| `tests/test_windows_handle_relative_file_ops.py` | 2 | 1 | 2 |
| `tests/test_windows_psec_acl_handles.py` | 1 | 1 | 0 |
| `tests/test_windows_psec_acl_real_host.py` | 1 | 0 | 0 |
| `tests/test_windows_psec_appcontainer_effective_access.py` | 1 | 0 | 3 |
| `tests/test_windows_psec_host_acceptance.py` | 0 | 1 | 0 |
| `tests/test_windows_psec_launcher.py` | 0 | 1 | 0 |
| `tests/test_windows_psec_projection.py` | 0 | 1 | 0 |

### Interpretation

- The highest host-gated areas are Linux sandbox/Terminal, Windows native NTFS/PSEC/AppContainer, browser engines and POSIX-vs-Windows Runner fixtures.
- The 19 subprocess call sites are concentrated in sandbox/Terminal, bootstrap, Runner and browser-related test modules; each needs an explicit timeout, process-tree and cleanup review.
- Runtime skip call sites frequently guard symlink/hardlink/junction fixture setup. A skip caused by missing host capability must be recorded against the relevant OS job; it is not a passing security test.


## 12. Exact Gateway dispatch patterns and Proxy exposure (main source line anchors)

Source files are unchanged on the baseline SHA recorded above. Line anchors below are for `tools/cloud_gateway/server.py` blob `91849151083f66ed2b611270f18ce5a34869c98a` and `tools/local_auth_proxy.py` blob `23fd3e72c197a36b48bd9d103c968978af770358`.

### Gateway GET dispatch

| Exact path / pattern | Handler lines | Role / trust boundary observed in source |
|---|---:|---|
| `/healthz` | server.py:348–351 | Public health response; no user session check in this branch |
| `/api/document-workflow/grants`, `/api/document-workflow/target`, `/api/document-workflow/proposals/{36-char-id}` | 353–377 | Authenticated Owner only |
| `/api/local-projects`, `/api/local-projects/roots`, `/api/local-projects/{36-char-id}` | 380–414 | Authenticated Owner only |
| `/api/terminal/templates/{custom-id}/events`, `/api/terminal/templates` | 415–444 | Owner or Operator |
| `/api/jobs`, `/api/jobs/{36-char-id}`, `/logs`, `/artifacts`, `/events` | 446–541 | Owner or Operator; child resources resolve through JobStore; artifact list through ArtifactStore |
| `/api/jobs/{36-char-id}/previews`, `/api/jobs/{36-char-id}/previews/{36-char-id}[/content/{path}]` | 480–513 | Owner only; preview content resolved from job/runtime identity |
| `/api/runners` | 542–549 | Owner or Operator |
| `/api/infrastructure/gates`, `/api/infrastructure`, `/api/infrastructure/{id}`, `/api/infrastructure/{id}/events` | 550–591 | Owner or Operator |
| `/api/artifacts/{artifact-id}/download` | 592–620 | Owner or Operator; artifact lookup and stream path |
| `/v1/runner/{job-id}/{action}` | 622–659 | Runner credential identity; job/action path validated |
| `/api/auth/session`, `/api/github/repositories`, `/api/github/repositories/{owner}/{repo}/refs`, `/commits/{40-hex-sha}`, `/projects/{40-hex-sha}` | 661–719 | Authenticated session; repository authorization callback applies to private repo/commit inspection |
| `/api/cloud-runners/status`, `/api/cloud-runners`, `/api/cloud-runners/{id}` | 720–740 | Authenticated Gateway API branch; role and provider-state details need separate negative-test crosswalk |

### Gateway POST dispatch

| Exact path / pattern | Handler lines | Role / trust boundary observed in source |
|---|---:|---|
| `/api/terminal/jobs` | 875–972 | Owner + same-origin + CSRF; execution fails closed while Terminal templates are disabled; idempotency key required |
| `/api/terminal/grants/{36-char-id}/revoke`, `/api/terminal/authorize` | 973–1021 | Owner + same-origin + CSRF |
| `/api/document-workflow/grants`, `/api/document-workflow/grants/{id}/revoke`, `/api/document-workflow/proposals`, `/api/document-workflow/proposals/{id}/approve` | 1022–1089 | Owner + same-origin + CSRF; exact body-key sets and explicit confirmation enforced |
| `/api/infrastructure/gates/{[a-z_]+}` | 1090–1115 | Owner + same-origin + CSRF |
| `/api/terminal/templates/{custom-id}/review`, `/api/terminal/templates/import` | 1116–1172 | Owner + same-origin + CSRF |
| `/api/terminal/commands/preview` | 1173–1212 | Owner or Operator + same-origin + CSRF; preview only, not execution |
| `/api/infrastructure`, `/api/infrastructure/{id}/(start|stop|restart)` | 1213–1260 | Owner or Operator + same-origin + CSRF; VM Creation gate and provider readiness must pass |
| `/api/jobs/{36-char-id}/previews` | 1275–1314 | Owner + same-origin + CSRF; job state and runtime target validated |
| `/api/jobs` | 1315–1381 | Owner for Local Folder jobs; repository job path uses repository authorization and project fingerprint checks |
| `/api/jobs/{36-char-id}/resume`, `/api/jobs/{36-char-id}/cancel` | 1382–1410 | Owner; resume requires explicit confirmation for UNKNOWN jobs |
| `/v1/runner/register`, `/v1/runner/enroll`, `/ping`, `/claim` | 1411–1461 | Runner credential identity; register/enroll deliberately offline; claim requires registered, eligible worker and scheduler |
| `/v1/runner/{job-id}/terminal-grant`, `/artifacts`, `/heartbeat`, `/checkpoint`, `/logs`, `/finish` | 1462–1550 | Runner credential identity plus current running job/worker lease checks; artifact upload binds job and worker |
| `/api/runners/{worker-id}/drain`, `/enable` | 1561–1578 | Owner + same-origin + CSRF |
| `/api/cloud-runners` and `/v1/runners` | 1580–1625 | Owner session + explicit Cloud Provisioning/provider budget gates for API path; token authorization for v1 path |

### Gateway DELETE dispatch

| Exact path / pattern | Handler lines | Role / trust boundary observed in source |
|---|---:|---|
| `/api/jobs/{36-char-id}/previews/{36-char-id}` | 1629–1647 | Owner + same-origin + CSRF |
| `/api/infrastructure/{36-char-id}` | 1648–1670 | Owner + same-origin + CSRF |
| `/api/cloud-runners/{id}` | 1671–1688 | Owner + same-origin + CSRF |
| `/v1/runners/{id}` | 1689 onward | Runner/provider token authorization; separate from browser session |

### Local Auth Proxy allowlist

- `ALLOWED_GET` is declared at `tools/local_auth_proxy.py:37`; it includes cloud-runner status/list, local-project collection/roots, GitHub repository catalog, infrastructure gates/catalog, Runner collection and Terminal template catalog.
- Additional exact GET allowlist regexes at lines 629–685 cover GitHub refs/commit/project reads, Job list/detail/logs/artifacts/events, artifact downloads, Terminal template events, infrastructure resource/events, one local-project UUID route, cloud-runner item reads and recon reads. Query strings are restricted to explicit bounded patterns (lines 658–677).
- POST forwarding at lines 719–903 covers login/logout, Job create/resume/cancel, preview start, infrastructure gates, cloud-runner collection only, Terminal import/command-preview/review, infrastructure create/start/stop/restart and Runner drain/enable. Every mutation requires a session and CSRF; login requires a pre-auth CSRF session.
- DELETE forwarding at lines 916–941 covers preview stop, infrastructure delete and cloud-runner item termination; session and CSRF are required.
- Proxy returns 405 for OPTIONS (line 944). Gateway dispatch is implemented for GET/POST/DELETE; unsupported methods are not a supported API surface.

**Important distinction:** Proxy allowlisting is not the authorization authority. The Gateway performs role/resource/provider checks. The route table above records observed source branches; the next WP00-A step must tie every path to exact tests and assert both denial and no-side-effect behavior, including cross-tenant cases after WSP-02/03 integration.


## 13. Skip conditions and subprocess execution review

### Skip decorator source conditions

| Module | Source condition | Coverage interpretation |
|---|---|---|
| `test_linux_sandbox.py` | Linux-only; real bwrap tests additionally require `/usr/bin/bwrap` | Must run on Linux host with bubblewrap installed; otherwise host isolation remains UNKNOWN |
| `test_local_auth_proxy.py` | Chromium, Firefox and WebKit each require Python Playwright plus the respective browser engine | Each engine result must be reported separately |
| `test_local_browser_testing.py` | Python Playwright and Chromium availability | Optional browser prerequisite; not a substitute for the real browser workflow |
| `test_local_runner_execution.py` | POSIX fixture tests skipped on Windows; Windows batch shim requires real Windows `cmd.exe` | Linux and Windows matrix jobs provide complementary, not interchangeable, coverage |
| `test_local_runner_heartbeat_io_integration.py` | POSIX fixture executable skipped on Windows | Requires a matching POSIX test host |
| `test_local_runner_pipeline_e2e.py` | POSIX fixture tests skipped on Windows; Windows pipeline suite requires `cmd.exe` | Both OS suites are needed for cross-platform pipeline claims |
| `test_local_runtime.py`, `test_local_web_build.py` | POSIX fake Node launchers skipped on Windows | Platform fixture limitation, not evidence that Windows runtime is accepted |
| `test_runner_agent.py` | Legacy Runner batch tests require Windows `cmd.exe` | Windows-only launcher path |
| `test_sqlite_security.py` | POSIX file mode assertions do not apply to Windows ACL semantics | Must pair with Windows ACL evidence; not equivalent coverage |
| `test_terminal_executor.py` | Linux-only; selected Git hook tests require Git 2.36+ | Linux sandbox and Terminal host gates remain separate |
| `test_windows_handle_relative_file_ops.py` | Native handle and race tests require Windows NTFS | Hosted Windows job is useful but user target-host acceptance remains separate |
| `test_windows_psec_acl_handles.py` | Real host test requires Windows and `DCP_PSEC_HANDLE_ACL_TEST=1` | Explicitly opt-in host evidence |
| `test_windows_psec_acl_real_host.py` | Real host test requires the configured Windows host acceptance flag | Explicitly opt-in host evidence |
| `test_windows_psec_appcontainer_effective_access.py` | Windows plus `DCP_PSEC_APPCONTAINER_ACL_TEST=1` | Explicitly opt-in AppContainer effective-access evidence |

Runtime skip call sites additionally guard symlink, hardlink and junction fixture creation. These are host capability checks. A skipped reparse-point security test must be reported as SKIPPED/UNKNOWN for that host, not PASS.

### Subprocess call-site audit

| Module / line | Operation | Bound / cleanup observed | Follow-up |
|---|---|---|---|
| `test_cloud_gateway_orka_bootstrap.py:68` | `bash -n` syntax check | No explicit timeout; short parser invocation | Consider a small timeout for uniform process bounds |
| `test_cloud_gateway_runner_bootstrap.py:91` | `bash -n` syntax check | No explicit timeout; short parser invocation | Consider a small timeout for uniform process bounds |
| `test_linux_sandbox.py:138,210,251` | Real bwrap execution | Explicit 15-second timeout; sandbox FD passed; cleanup in test fixture | Bounded |
| `test_local_auth_proxy.py:135` | Gateway `Popen` for E2E | 60 × 0.2-second readiness loop with 1-second HTTP timeout; class teardown calls shared cleanup | Verify cleanup's process wait/kill timeout as part of E2E review |
| `test_local_auth_proxy.py:521` | OpenSSL certificate generation | No explicit subprocess timeout | Add bounded timeout if this path remains in CI |
| `test_local_runner_workspace.py:42` | PowerShell ACL query | No explicit subprocess timeout | Add bounded timeout for Windows host |
| `test_protected_bootstrap_transaction.py:338` | Lock-holder child process | Readiness event bounded to 15 seconds; wait bounded to 15 seconds; failure path kill + wait(5); finally releases/joins/closes streams | Bounded with explicit cleanup |
| `test_protected_bootstrap_transaction.py:412,422` | Concurrent writer child processes | `communicate(timeout=30)`; streams closed afterward | Bounded; ensure timeout failure path terminates both writers (review required) |
| `test_protected_bootstrap_transaction.py:451` | Bootstrap transaction CLI | No explicit timeout | Add bounded timeout if retained in cross-platform CI |
| `test_terminal_executor.py:133,141` | Git version and fixture commands | No explicit subprocess timeout; multiple sequential git invocations | Add per-command timeout to avoid hanging hooks |
| `test_windows_handle_relative_file_ops.py:404,416` | `cmd.exe mklink /J` and `rmdir` | No explicit subprocess timeout; junction fixture cleanup in `finally` | Add bounded timeout for Windows host |
| `test_windows_psec_appcontainer_effective_access.py:258,404,418` | C# compiler, PowerShell ACL and icacls evidence | No explicit subprocess timeout; native AppContainer process has separate WaitForSingleObject/TerminateProcess cleanup | Add bounded timeout to helper commands; preserve native process cleanup |

**Audit result:** all 19 subprocess call sites are located. Several have explicit bounds and cleanup; several short helper commands still lack an explicit timeout. This is a test-harness hardening finding, not a reported CI failure. Track a focused follow-up rather than silently changing unrelated tests in this inventory PR.


## 14. Dashboard action → API call crosswalk (source-observed)

The following maps concrete Dashboard action groups to the browser API helpers and Gateway endpoints observed in `dashboard/index.html`. View IDs are those in `CODE_NAV_MAPPINGS`. This table identifies the request path and contract-test family; it does not assert that every response branch, permission denial or side effect is covered.

| Dashboard view / DOM action | Browser helper and method | Gateway path(s) | Relevant tests / boundary |
|---|---|---|---|
| Password Login: session refresh | session check; GET | `/api/auth/session` | `tests/test_local_auth_proxy.py`; session/CSRF contract |
| Password Login: sign in / sign out | direct same-origin fetch; POST | `/api/auth/login`, `/api/auth/logout` | `tests/test_local_auth_proxy.py`; login throttling, pre-auth CSRF and cookie revocation |
| Project Import: refresh session | `projectImportApi`; GET | `/api/auth/session` | `tests/test_dashboard_contract.py` Project Import contract |
| Project Import: GitHub catalog | `projectImportApi`; GET | `/api/github/repositories` | `tests/test_dashboard_contract.py`; read-only repository catalog |
| Project Import: load refs | `projectImportApi`; GET | `/api/github/repositories/{owner}/{repo}/refs?kind=branches|tags` | `tests/test_cloud_runner_openapi.py`; Proxy query allowlist |
| Project Import: verify commit / inspect project | `projectImportApi`; GET | `/api/github/repositories/{owner}/{repo}/commits/{40-hex-sha}`, `/projects/{40-hex-sha}` | `tests/test_dashboard_contract.py`, `tests/test_cloud_runner_openapi.py`; repository allowlist and exact SHA |
| Project Import: local folder catalog | `projectImportApi`; GET | `/api/local-projects/roots`, `/api/local-projects`, `/api/local-projects/{uuid}` | `tests/test_local_auth_proxy_project_routes.py`; owner-only and path-free |
| Document Generator: inspect target/grants/proposal | `docWorkflowGet`; GET | `/api/document-workflow/grants`, `/target`, `/proposals/{uuid}` | `tests/test_dashboard_document_lifecycle_contract.py`, `tests/test_document_workflow_gateway.py` |
| Document Generator: grant/revoke/propose/approve | `docWorkflowPost`; POST | `/api/document-workflow/grants`, `/grants/{uuid}/revoke`, `/proposals`, `/proposals/{uuid}/approve` | Same document workflow tests; Owner + CSRF + exact body + explicit confirmation/read-back |
| Terminal Studio: load catalogs | `terminalStudioRequest`; GET | `/api/local-projects`, `/api/runners`, `/api/jobs?limit=50`, `/api/terminal/templates` | `tests/test_dashboard_contract.py`, `tests/test_cloud_gateway_runner_terminal_grant.py` |
| Terminal Studio: preview command | `terminalStudioRequest`; POST | `/api/terminal/commands/preview` | `tests/test_cloud_gateway_infrastructure_api.py`, `tests/test_terminal_command_pack_schema.py`; inert preview only |
| Terminal Studio: authorize / submit / revoke grant | `terminalStudioRequest`; POST | `/api/terminal/authorize`, `/api/terminal/jobs`, `/api/terminal/grants/{uuid}/revoke` | `tests/test_cloud_gateway_runner_terminal_grant.py`, `tests/test_terminal_grants.py`; execution disabled until OS isolation acceptance |
| Terminal Studio: inspect job/logs/events | `terminalStudioRequest`; GET | `/api/jobs/{uuid}`, `/api/jobs/{uuid}/logs`, `/api/terminal/templates/{custom-id}/events` | `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_terminal_templates.py` |
| Terminal Studio: cancel job / review / import pack | `terminalStudioRequest`; POST | `/api/jobs/{uuid}/cancel`, `/api/terminal/templates/{custom-id}/review`, `/api/terminal/templates/import` | `tests/test_cloud_gateway_infrastructure_api.py`, `tests/test_cloud_gateway_runner_terminal_grant.py`; Owner/CSRF and inert import |
| Cloud Runner Control: session/status/catalog | `runnerJson`; GET | `/api/auth/session`, `/api/cloud-runners/status`, `/api/github/repositories`, `/api/cloud-runners` | `tests/test_cloud_runner_dashboard_contract.py`; provider readiness and Cloud Provisioning OFF |
| Cloud Runner Control: verify repository/project | `runnerJson`; GET | `/api/github/repositories/{owner}/{repo}/projects/{sha}`, `/commits/{sha}` | `tests/test_cloud_runner_openapi.py`; exact commit and repository allowlist |
| Cloud Runner Control: local runners / drain / enable | `runnerJson`; GET/POST | `/api/runners`, `/api/runners/{worker}/drain`, `/enable` | `tests/test_cloud_gateway_runner_registry.py`, `tests/test_local_auth_proxy_project_routes.py`; Owner/CSRF for mutations |
| Cloud Runner Control: jobs/artifacts/previews | `runnerJson`; GET | `/api/jobs?limit=25`, `/api/jobs/{uuid}/artifacts`, `/api/jobs/{uuid}/previews` | `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_artifact_download.py` |
| Cloud Runner Control: job cancel/resume/preview | `runnerJson`; POST/DELETE | `/api/jobs/{uuid}/cancel`, `/resume`, `/previews`, `/previews/{runtime-id}` | `tests/test_cloud_gateway_job_control.py`, `tests/test_local_auth_proxy_project_routes.py`; Owner/CSRF and explicit confirmation |
| Cloud Runner Control: create local build/test job | `runnerJson`; POST | `/api/jobs` | `tests/test_local_runner_pipeline_e2e.py`, `tests/test_cloud_gateway_local_projects.py`; source fingerprint and allowlisted target |
| Cloud Runner Control: cloud create/terminate | `runnerJson`; POST/DELETE | `/api/cloud-runners`, `/api/cloud-runners/{id}` | `tests/test_cloud_runner_dashboard_contract.py`; provider budget, Owner approval and gate; must remain OFF in this project run |
| Infrastructure Manager: session/catalog/resources/gates | `infraRequest`; GET | `/api/auth/session`, `/api/infrastructure?view=catalog`, `/api/infrastructure`, `/api/infrastructure/gates` | `tests/test_cloud_gateway_infrastructure_api.py`; simulation/catalog only |
| Infrastructure Manager: gate toggles | `infraRequest`; POST | `/api/infrastructure/gates/{cloud_provisioning|vm_creation}` | `tests/test_cloud_gateway_infrastructure_api.py`; Owner-only and provider readiness |
| Infrastructure Manager: create/start/stop/restart/delete | `infraRequest`; POST/DELETE | `/api/infrastructure`, `/api/infrastructure/{uuid}/(start|stop|restart)`, `/api/infrastructure/{uuid}` | `tests/test_cloud_gateway_infrastructure_api.py`; gates must remain OFF; no provisioning performed |

### Browser-only / external integration views

- Overview, Developer Tools, UI Route Manager, UI Simulator, Route Color Manager, Evidence, Quality Gate Planner, Checkpoint Builder, Audit & Safety, Workspace, Repository Explorer, Pull Request Review, Account & Repo selector, User Explorer and Code Navigator primarily operate on local DOM state or public GitHub metadata. They must not be described as server-authorized DCP control actions unless a concrete Gateway API call exists.
- Public GitHub research uses direct unauthenticated `https://api.github.com` fetches for public metadata; private repository import is a separate authenticated GitHub App → Gateway flow.
- Research OS API view calls its own `/v1/auth/*` and `/v1/github/dashboard` endpoints. This does not transfer Research OS Friend's AI provider authority to DCP.
- UI visibility, button disablement and Code Navigator metadata are not authorization controls. Gateway role/tenant/resource checks remain authoritative.

### Remaining Dashboard acceptance gaps

1. Expand every dynamic action in the 23 views into individual DOM ID → event callback → helper → exact method/path → auth capability → server handler → store operation → audit event → test.
2. Verify every dynamic route parameter and query string against Gateway and Proxy allowlists, including malformed IDs, encoded path segments and pagination bounds.
3. For each mutation, assert no DB or external side effect on unauthenticated, wrong-role, cross-tenant, revoked-membership, stale-lease and disabled-provider requests.
4. Include browser state transitions for sign-in/out, tenant switching, session revocation, denied actions and stale evidence.
5. Keep public GitHub metadata, private GitHub App access and Research OS integration as separate trust domains.


## 15. OpenAPI ↔ live dispatch parity findings

The current OpenAPI document `schemas/cloud-runner-gateway.openapi.yaml` (blob `0ac5c35fdc91fab8a92f085489b420ed4ce66faf`) declares 13 paths covering the cloud Runner lifecycle, GitHub repository reads, session, cloud runners and local projects. It is a subset of the Gateway surface, not a complete API catalog.

**Corrected runtime finding — Issue #266**

- OpenAPI declares `GET /v1/runners/{id}` as `getRunner`, Bearer-authenticated, returning a Runner lifecycle object.
- Re-verification of current `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` confirms `tools/cloud_gateway/server.py::do_GET` handles the `/v1/runners/` prefix, requires `self.authorized()`, validates a single opaque ID, calls `service.get(rid)`, and returns 200 or 404. A malformed ID with an extra path segment returns 400.
- `tools/cloud_gateway/service.py::GatewayService.public` allowlists only public lifecycle fields (`id`, `state`, `target_os`, timestamps, `runner_name`, and `labels`); credentials and token fields are not returned.
- Existing `tests/test_cloud_gateway.py` exercises unauthenticated GET/health and authenticated POST/replay, but does not yet exercise GET for an existing runner, unknown ID, malformed ID, redaction, or provider mutation invariants.

The original Issue #266 claim that the GET handler was absent was incorrect. Issue #266 has been corrected to track the remaining runtime HTTP test coverage. Do not add a duplicate handler or remove the valid OpenAPI operation. Final test acceptance remains gated by #234's canonical protected-route authorization contract.


## 16. Identity-chain preflight findings for WP00-A → WP00-B

The current candidate identity chain (#218 → #219 → #222 → #223 → #224) is still draft/stacked and not integrated into Gateway runtime. Source review found the following contract points that must be reconciled before #232 accepts the chain:

1. **Role taxonomy separation:** `schemas/workspace-membership.schema.json` defines workspace roles `viewer`, `contributor`, `maintainer`, `tenant_admin`. PR #219's tenant-level `identity_memberships.role` CHECK and PR #223's `TENANT_ROLES` reuse `member`, `viewer`, `contributor`, `maintainer`, `tenant_admin`. The #232 acceptance explicitly requires tenant membership roles and workspace roles to remain distinct. The canonical contract must define separate enums and ensure resolver, authorization service, migrations, schemas and docs agree.
2. **Runtime integration boundary:** PR #219 explicitly says migrations are not wired into Gateway startup; PR #222 says verified identity resolution is not wired into Gateway request handling; PR #223 says tenant authorization primitives are not wired into Gateway routes. They are foundations, not end-to-end identity acceptance.
3. **Issuer/audience trust:** PR #222 accepts only a verified issuer/subject pair from a trusted server-side caller, but the actual OIDC issuer/audience-bound session integration is separate workstream #248. Do not treat caller-provided strings as proof that issuer/audience verification exists.
4. **Workspace persistence:** PR #218 defines workspace and workspace-membership JSON Schemas, while PR #219's first migration creates principal, tenant, tenant membership, legacy quarantine and audit tables. Confirm the staged boundary and later workspace migration dependency; do not silently imply the workspace schema is persisted by migration v1.
5. **Revocation and races:** PR #223 requires authorization to execute inside the protected resource transaction; race/fencing acceptance remains #236. Unit authorization tests alone do not prove revocation serialization or lease fencing.

This preflight is not a rejection of the candidate implementations. It records explicit reconciliation requirements for #232 and is why the stacked identity PRs remain drafts until canonical role scopes, OIDC trust and store migrations are accepted.


## 17. Identity candidate test evidence and branch readiness preflight

| PR | Candidate scope | Test inventory observed | Branch/acceptance observation |
|---|---|---|---|
| #218 | Identity, tenant, workspace and membership JSON Schemas | 7 schema contract tests: Draft 2020-12 validation, no implicit platform authority, field limits, forged role rejection, explicit tenant scope and workspace-role restrictions | Draft; main-based contract/schema proposal. Does not create persisted identity state |
| #219 | Additive SQLite identity migration v1 | 27 migration tests: fresh/idempotent apply, issuer/subject uniqueness, tenant ownership constraints, membership revocation timestamps, FK enforcement, quarantine classification, interrupted rollback/retry, newer schema, checksum tamper and append-only audit | Draft; migration explicitly not wired to Gateway startup and does not migrate existing job/runner/artifact stores |
| #222 | Verified identity resolver and personal tenant provisioning | 12 resolver tests: first-login provisioning, idempotency, issuer separation, disabled/quarantined principal, suspended tenant, missing/invited/revoked membership, invalid inputs, outer transaction rejection, audit rollback and schema tampering | Draft and stacked on an older #219 base SHA; resolver explicitly not wired to Gateway request handling |
| #223 | Tenant authorization primitives and DB-backed membership lookup | 13 policy tests plus 13 database service tests: explicit role actions, unknown role/action denial, tenant/resource match, inactive/revoked/invited membership denial, private-owner restriction, caller transaction and DB failure fail-closed | Draft and stacked on #222; authorization explicitly not wired to Gateway routes |
| #224 | Resource ownership inventory and tenant-scoped migration plan | Documentation-only; no implementation tests | Draft and stacked on #223; design states every current store lacks canonical tenant owner in inspected schema and calls for additive migration/quarantine |

### Candidate branch readiness

- #218 and #219 target main but are behind the post-#263 main commit; their exact-head checks from the prior base do not prove the current merge candidate.
- #222 base SHA `951cf43...` does not match current #219 head `6997d6e...`; it must be refreshed after #219 is accepted.
- #223 correctly stacks on #222's recorded head; #224 stacks on #223. Do not retarget these to main independently or their dependency chain will be lost.
- Review records and unresolved-thread lists were empty at the last snapshot, but every PR must be re-fetched before action.
- Passing unit tests do not make these modules runtime integrated. The issue #232 integration gate must prove the canonical contract is consumed by actual Gateway/Proxy protected routes and backed by the scoped stores.



## 18. Current-main reconciliation — 2026-12-04

- Current main SHA: `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`; complete tree: 410 entries (381 files, 29 directories), 94 docs, 125 test files, 107 tools files and 10 workflows.
- PR #267 added the read-only DCP Automation Controller at merge SHA `a2213b3d6bb4ee23abe19040c7b00fddd3447127`. Its prior queue artifact reported 35 open issues, 0 ready candidates, 0 blocked-ready issues and 35 untriaged issues; it does not mutate issues, execute code or merge.
- PR #268 added the Linux Bubblewrap PID-1 descendant-cleanup correction. Its targeted Ubuntu host acceptance passed 5/5; this does not constitute full WP-18 cross-platform acceptance.
- PR #247 merged the current-main audit and WBS. Its historical baseline sections remain snapshots and must not be mistaken for live metadata.
- Post-merge main CI on exact SHA `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`: Validate run `47317755522`, Local-first Emulator run `47317755502`, and Cross-platform Recovery run `47317755552` all SUCCESS. Optional self-hosted Windows acceptance remains SKIPPED and is not target-host evidence.
- The current open register is 35 issues and 38 PRs at the snapshot used by WP00-A; refresh before decisions.
- The WP00-A inventory remains IN_PROGRESS. The route-family and 23-view crosswalk above is not a complete per-method authorization/tenant/store/audit/test matrix. Complete every route, DOM action, module-to-test/workflow edge and per-PR review/check classification before closing #231.
- Issue #266 is a runtime test-coverage follow-up, not an absent-handler implementation.


## 19. Exact HTTP dispatch anchors — current main source

**Source baseline:** `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`. The line numbers below refer to the immutable source blobs listed in §1. They are navigation anchors, not a substitute for reviewing the complete branch body or proving runtime authorization.

### Gateway dispatch index — `tools/cloud_gateway/server.py`

| Handler | Source line | Dispatch condition / route family |
|---|---:|---|
| `do_GET` | 333–748 | Entry point; query is normalized with `urlparse(self.path).path`. |
| GET | 335 | `/api/recon/*` |
| GET | 348 | `/healthz` |
| GET | 356, 366, 370 | Document Workflow grants, target inspection and proposal lookup (proposal ID matched separately). |
| GET | 380, 391, 398 | Local Project collection, roots and UUID detail. |
| GET | 430 | Terminal template catalog. |
| GET | 446, 455 | Job collection and job child-resource dispatch (detail/logs/events/artifacts/previews are selected within this block). |
| GET | 542 | Local Runner collection. |
| GET | 550 | Infrastructure gate status. |
| GET | 560, 570 | Infrastructure catalog/resource collection and resource detail/events. |
| GET | 592 | Artifact download suffix route. |
| GET | 622 | Runner-agent `/v1/runner/*` operations. |
| GET | 661, 665 | Authenticated API fallback and `/api/auth/session`. |
| GET | 671, 678 | GitHub repository catalog and repository refs/commit/project subroutes. |
| GET | 720, 722, 725 | Cloud Runner status, collection and ID-prefixed status. |
| `do_POST` | 873 onward | Mutation/creation entry point. |
| POST | 875 | Terminal job submission. |
| POST | 996 | Terminal authorization grant. |
| POST | 1152 | Terminal template import/review operations. |
| POST | 1173 | Terminal command preview. |
| POST | 1213, 1227 | Infrastructure gate and resource lifecycle operations. |
| POST | 1261, 1315 | Job mutation/creation and child actions. |
| POST | 1411, 1419, 1434, 1443 | Runner register/enroll, ping and claim. |
| `do_DELETE` | 1551 onward | API deletion/control entry point. |
| DELETE | 1551, 1561, 1571, 1573 | API fallback, local Runner drain/enable controls. |
| DELETE | 1580 | Cloud Runner collection guard. |
| DELETE | 1611 | Runner collection guard. |
| DELETE | 1648 | Infrastructure resource deletion. |
| DELETE | 1671 | Cloud Runner resource deletion. |

### Local Auth Proxy dispatch index — `tools/local_auth_proxy.py`

| Handler | Source line | Dispatch condition / route family |
|---|---:|---|
| `do_GET` | 547–709 | Entry point; health/session/preview/API allowlist/static dashboard routing. |
| GET | 550 | `/healthz` loopback health response. |
| GET | 553 | `/api/auth/session` session view. |
| GET | 583, 591 | Preview read routing and query restrictions. |
| GET | 625 | `/api/*` authenticated API gate. |
| GET | 661, 663 | Infrastructure catalog and bounded job-list query handling. |
| GET | 679 | Exact `ALLOWED_GET` and bounded dynamic read allowlist enforcement. |
| `do_POST` | 711–905 | Login/logout, job, preview, cloud-runner, infrastructure and Runner mutation routing. |
| POST | 719, 747 | `/api/auth/login` and `/api/auth/logout`. |
| POST | 758 | Job creation. |
| POST | 839, 842 | Cloud Runner collection and path restriction. |
| POST | 874 | Infrastructure collection/lifecycle action. |
| `do_DELETE` | 906–942 | Authenticated deletion/control forwarding. |
| `do_OPTIONS` | 943 | Explicit 405 method-not-allowed response. |

### Method and trust-boundary notes

- Gateway exposes `do_GET`, `do_POST` and `do_DELETE` in this source snapshot. The Proxy exposes GET/POST/DELETE and an explicit OPTIONS rejection path. Unsupported methods must not be inferred from OpenAPI or browser code.
- The Proxy's `ALLOWED_GET` constant is at line 37. Dynamic job-list and preview reads are separately constrained in the GET handler; the allowlist is not a tenant-ownership check.
- The Gateway has multiple trust classes: server-to-server Bearer auth (`authorized()`), per-runner Bearer identity (`runner_identity()`), signed proxy identity (`proxy_identity()`), role checks, same-origin checks and CSRF checks. The correct predicate varies by route branch; this index intentionally does not claim one global auth rule.
- Several GET routes are authenticated but are not yet proven tenant-scoped. Current code and test evidence do not establish a complete canonical tenant resolver/store ownership path across every resource family. Record tenant ownership as UNKNOWN until #232/#233/#234 implement and test it.
- Some mutation families are intentionally disabled or gated (notably Terminal execution and cloud provisioning). A visible route or a passing simulation test does not authorize enabling those capabilities.

### Remaining work after this dispatch index

1. Split every child-resource branch within the Gateway job, Runner, infrastructure, Terminal and document-workflow blocks into exact regex/path + method rows, including malformed and encoded path behavior.
2. For every row, capture the actual auth predicate and role, identity/tenant resolution, parent resource lookup, store method, transaction boundary, audit event and matching positive/negative test.
3. Cross-check every Proxy path/query allowlist entry against the corresponding Gateway path and method; identify unreachable, over-broad and undocumented paths.
4. Convert the Dashboard action table in §14 into a per-control DOM ID → callback → helper → method/path matrix, then trace through Proxy → Gateway → service/store and test.
5. Keep this section as a source-navigation aid only. **WP00-A remains IN_PROGRESS and must not be closed on the basis of line anchors.**


## 20. Dashboard DOM action → API helper → server boundary crosswalk (2026-12-05)

**Source baseline:** `dashboard/index.html` blob `1a72ca2096cb5aa377746cb9c5c8a686dab445fb` on `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`. The rows below group related controls by functional view; they are not a claim that every one of the 105 statically referenced interactive element IDs has a complete end-to-end negative-test mapping.

| Dashboard view / controls | DOM handlers and helper range | Browser API destinations | Server / trust boundary | Candidate tests and remaining evidence |
|---|---|---|---|---|
| Repository Explorer, PR Review, User Explorer, GitHub Workspace (521, 545–650) | Public GitHub API helper `api()`; repo/pr/user load/clear; workspace owner/repo/branch selection | Direct `https://api.github.com` requests for public repository, branch, PR, review/check and user metadata | Does not use DCP Gateway for these public lookups and does not grant private-repository write or approval authority | `tests/test_dashboard_contract.py::test_public_research_and_private_github_app_import_are_separate`; verify no UI action implies private installation authority |
| Contact, evidence, gate planner, checkpoint, audit (653–660, 701–815) | Local validation, copy/download, mailto preparation and checklist handlers | No DCP API write; browser-local state and generated Markdown/JSON | Client-side helpers only; evidence and gate results are not persisted audit records or server authorization | `tests/test_dashboard_contract.py::test_contact_form_prepares_mailto_without_claiming_delivery`, `test_evidence_requires_full_sha_and_url_for_pass`, `test_unknown_is_default_for_gate_results`; confirm UI wording continues to distinguish local checklist from verified server evidence |
| Document Generator / Document Workflow (710–810) | `docWorkflowGet`, `docWorkflowPost`, project refresh, grant scope, inspect target, propose and approve write | GET `/api/auth/session`, `/api/local-projects`, `/api/document-workflow/target`, `/api/document-workflow/proposals/{id}`; POST `/api/document-workflow/grants`, `/api/document-workflow/proposals`, `/approve` | Same-origin session; POST obtains server-issued CSRF token; Gateway derives actor from signed proxy identity and requires Owner + CSRF | `tests/test_dashboard_document_lifecycle_contract.py`, `tests/test_document_workflow_gateway.py`; add per-project tenant, revoke/approve race, denial side-effect and audit assertions |
| UI Route Manager, Simulator, Route Colors (850–950) | Browser-local add/edit/delete/reset/export, drag/drop route edges, sandbox iframe open/run/reset/download, palette controls | No DCP API; route registry uses localStorage; simulator uses a sandboxed iframe | UI route access values are metadata only; local registry and preview are not server-side policy or code execution authority | `tests/test_dashboard_contract.py::test_ui_route_manager_and_sandbox_simulator_contract`, `test_shared_route_color_manager_is_centralized_and_safe`; verify all generated previews remain sandboxed and no API authority is implied |
| Research OS API adapter (994–1103) | Health check, OAuth start/handoff, dashboard sync and signout | Separate configured Research OS origin: `/health`, `/v1/auth/google/start`, `/v1/auth/google/handoff`, `/v1/github/dashboard`, `/v1/auth/signout` | Cross-application adapter, not DCP Gateway; uses Research OS session handoff/header. Research OS Friend remains authority for AI providers/usage/cost/policy | Need contract tests for audience, origin, session revocation, outage and version skew under #245; do not move provider authority into DCP |
| Account / Password Login (1201–1238) | `initPasswordAuth`, session refresh, login and logout form/click handlers | GET `/api/auth/session`; POST `/api/auth/login` and `/api/auth/logout` | Same-origin Proxy session; pre-auth CSRF for login, session CSRF for logout; HttpOnly session cookie | `tests/test_local_auth_proxy.py::test_full_login_gateway_session_logout_flow`, `test_origin_and_csrf_protections_fail_closed`; issuer/audience binding and canonical membership freshness remain #248/#232 |
| Project Import (1248–1462) | Session, GitHub catalog, refs, immutable commit verify, project inspection and local project selection | GET `/api/auth/session`, `/api/github/repositories`, `/refs?kind=...`, `/commits/{sha}`, `/projects/{sha}`, `/api/local-projects/roots`, `/api/local-projects` | Authenticated same-origin Proxy read allowlist → Gateway; repository service must validate GitHub App installation membership and immutable commit; Local Project Registry must enforce approved roots | `tests/test_dashboard_contract.py::test_project_import_is_authenticated_read_only_and_local_path_free`, `tests/test_cloud_runner_openapi.py`; tenant scoping and service-level installation audit remain open |
| Terminal Studio (1483–1953) | `terminalStudioRequest`, template/project/Runner/job loads, preview, authorize, confirm, revoke, polling/logs/cancel, template events/review/import | GET `/api/local-projects`, `/api/runners`, `/api/jobs`, `/api/terminal/templates`, `/api/terminal/templates/{id}/events`, `/api/jobs/{id}`, `/logs`; POST `/api/terminal/commands/preview`, `/api/terminal/authorize`, `/api/terminal/jobs`, grant revoke, job cancel, template review/import | Helper first obtains session and server CSRF; every non-GET includes `X-CSRF-Token`; Gateway applies Owner/Operator checks by operation and grant/job binding; execution remains disabled until isolation gates | `tests/test_dashboard_contract.py::test_terminal_studio_dashboard_uses_app_authorized_fixed_template_execution`, `tests/test_terminal_grants.py`, `tests/test_cloud_gateway_runner_terminal_grant.py`, `tests/test_cloud_gateway_infrastructure_api.py`; full tenant/lease/host isolation remains #233–#240 |
| Runner, Build Jobs and Cloud Runner controls (2005–2440) | `runnerJson`, runner refresh, GitHub repo/ref/commit selection, local Runner list/control, job list/create/cancel/resume, artifact/preview load/start/stop, cloud create/terminate | GET `/api/auth/session`, `/api/cloud-runners/status`, `/api/cloud-runners`, `/api/runners`, `/api/jobs`, job artifacts/previews, GitHub refs/commits/projects; POST runner drain/enable, job create/cancel/resume/preview, cloud create; DELETE cloud runner | Same-origin cookies; mutating call sites supply CSRF header; Gateway applies role, immutable commit, approved-root, idempotency, job and provider gates. The `runnerJson` wrapper itself does not synthesize CSRF; each mutating caller must supply it | `tests/test_cloud_runner_dashboard_contract.py`, `tests/test_local_auth_proxy_project_routes.py`, `tests/test_cloud_gateway_runner_registry.py`, `tests/test_cloud_gateway.py`; map every mutation caller to its matching Proxy exact route and verify no missing CSRF header |
| Infrastructure Manager (2444–2581) | `infraRequest`, session, catalog, gate toggles, inventory, create and lifecycle actions | GET `/api/auth/session`, `/api/infrastructure/gates`, `/api/infrastructure?view=catalog`, `/api/infrastructure`; POST `/api/infrastructure/gates/{name}`, `/api/infrastructure`; POST lifecycle `/{id}/start|stop|restart`; DELETE `/api/infrastructure/{id}` | Helper obtains same-origin session/CSRF; Gateway requires Owner/Operator for create/start/stop/restart and Owner for gate/delete; non-fake providers require explicit gates/readiness | `tests/test_cloud_gateway_infrastructure_api.py`; live provider, tenant ownership, audit and operational recovery remain unaccepted; keep provisioning OFF |

### DOM/API findings and open checks

1. The static view map has 23 views, while the parser observed 332 DOM IDs and 105 distinct IDs referenced by direct inline/event registration. These counts are not a complete action inventory. Dynamic `querySelectorAll(...data-*)` handlers create additional controls after rendering; those generated actions must be included in the final DOM-action register.
2. The Document Workflow, Terminal Studio and Infrastructure helpers explicitly acquire/use server-issued CSRF tokens. `runnerJson` only wraps fetch/JSON handling; individual mutation call sites must be checked for the CSRF header. A wrapper-level same-origin credential setting is not proof of CSRF protection by itself.
3. Public GitHub metadata views, the Research OS adapter, browser-local route/simulator tools and DCP Gateway-backed controls are four different trust paths. They must remain separately labeled in the UI and in authorization evidence.
4. The Project Import and Runner UI share some Gateway routes but use different helper wrappers and state. Verify that all mutations remain Owner-gated server-side; hiding/disabling a button is not authorization.
5. The complete acceptance register must enumerate each static and dynamically generated DOM action, handler, API helper, HTTP method/path, Proxy allowlist rule, Gateway branch, service/store, role/tenant owner, audit event and positive/negative test. This grouped table is a first pass, not that final register.

**Status:** Dashboard-to-API mapping is improved but still partial. #231 remains IN_PROGRESS; do not mark the UI or server authorization complete from this grouped crosswalk.


## 21. Test collection, skip and fixture evidence — exact-main runtime checkpoint

**Runtime source SHA:** `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`.  
**Validate Control Plane run:** [47317755522](https://github.com/phakphum12345/development_control_platform/actions/runs/47317755522).  
**Validate job:** [144989037681](https://github.com/phakphum12345/development_control_platform/actions/runs/47317755522/job/144989037681).  
**Inventory artifact:** [dcp-test-inventory-e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4](https://github.com/phakphum12345/development_control_platform/actions/runs/47317755522/artifacts/15832009162), SHA-256 `33f4e1d1ade0af69fe1df20cba48b5a28ebd6be6bc8105c3a858e5d2482bd7ac`.

### Static AST inventory versus runtime execution

| Evidence | Observed value | Interpretation |
|---|---:|---|
| Test Python modules scanned | 118 | `scripts/audit_test_inventory.py` scans `tests/test_*.py` without importing or executing code |
| AST test definitions | 1,118 | Source declarations only; not the number of collected test cases |
| Lifecycle hook declarations | 111 | Static setUp/tearDown and related hooks |
| Skip decorator declarations | 30 | AST decorator occurrences; not runtime skip results |
| Runtime skip call sites | 29 | AST calls to `self.skipTest` / `pytest.skip`; not the number of skipped test cases |
| Pytest fixture declarations | 0 | No `pytest.fixture` / `fixture` declarations were detected by this scanner |
| Parametrize decorators | See artifact | Static declaration count is in the JSON artifact |
| Subprocess call sites | 19 | AST calls matching the scanner's fixed subprocess/multiprocessing allowlist |
| AST parse errors | 0 | The workflow rejects a nonzero parse-error count |
| Runtime unittest result | 1,140 tests in 133.529 seconds | Actual `python -m unittest discover -s tests -v` result on this exact SHA |
| Runtime skips | 43 | Actual unittest summary: `OK (skipped=43)`; no test failures/errors reported |

**Important metric distinction:** the workflow log currently prints the field label `runtime_skips=29`, but the JSON field and scanner semantics are `runtime_skip_call_count`: it counts source call sites, not tests skipped during execution. The actual test-runner result is 43 skipped. Do not compare these as if they were the same metric. The log label should be clarified in a follow-up so it cannot be mistaken for runtime skipped-test count.

The 1,118 AST definitions and 1,140 runtime tests are also different measures. The 22-case difference is not yet explained by this evidence slice; inspect inheritance, generated suites, dynamic test construction and collection rules before treating it as a defect or assuming equivalence.

### Runtime skip breakdown observed in the Validate job

| Skip category | Count | Reason / acceptance boundary |
|---|---:|---|
| Optional Python Playwright browser tests during the initial unittest discovery | 6 | Browser prerequisites are installed later in the workflow; four browser paths are then explicitly rerun in dedicated Chromium/Firefox/WebKit steps. The two remaining optional browser tests are not proven by those four steps alone |
| Windows `cmd.exe` launcher and Runner pipeline acceptance classes | 26 | Linux discovery host cannot exercise real Windows batch launcher semantics; dedicated Windows dynamic-port workflow runs the Windows shim, Runner pipeline and legacy Runner acceptance classes |
| Windows NTFS race / native handle acceptance tests | 8 | Require Windows NTFS; hosted Linux discovery is not evidence for those cases |
| Opt-in real Windows ACL/AppContainer target-host tests | 3 | Require explicit dedicated-host opt-in; remain skipped in the standard hosted run |
| **Total** | **43** | Matches unittest runtime summary |

### Separate workflow evidence on the same main SHA

- Validate Control Plane `47317755522`: PASS. Includes 1,140-test unittest discovery, inventory artifact upload, explicit browser acceptance steps, Node Dashboard smoke and registry/schema validation. The optional self-hosted Windows Runner acceptance job was SKIPPED.
- Local-first Minimal Emulator `47317755502`: PASS. Linux Gateway diagnostics/unit tests and Windows 11 Auth Proxy + Gateway end-to-end job both succeeded.
- Cross-platform Recovery Acceptance `47317755552`: PASS. Ubuntu and Windows recovery jobs succeeded. Linux-only Bubblewrap/Terminal host steps were SKIPPED on Windows by platform condition; Linux host acceptance succeeded on the ephemeral Ubuntu host.
- Windows dynamic-port launcher integration was part of Validate and passed its real `cmd.exe` and Runner pipeline steps.
- A successful hosted job is not a supported-user-host acceptance result. The self-hosted Windows Runner acceptance remained SKIPPED, and the opt-in NTFS/PSEC target-host cases remain separate.

### Acceptance gaps

1. Reconcile the 22-case difference between AST test definitions and runtime unittest test count, with exact test IDs or an explicit explanation (inheritance/generated suites/collection behavior).
2. Rename or clarify the workflow log metric `runtime_skips` to `runtime_skip_calls`; preserve the separate runtime skipped-test count from the unittest result.
3. Inspect the JSON artifact to map every test module, test definition, skip decorator, runtime skip call, lifecycle hook, fixture and subprocess call to its workflow selection.
4. Identify which of the two optional browser tests skipped during discovery are later executed by a dedicated step, and which remain intentionally optional/uncovered.
5. Keep opt-in Windows NTFS, AppContainer and self-hosted Runner acceptance as UNKNOWN/SKIPPED until the exact supported target host supplies its complete evidence artifact.

**Evidence boundary:** These counts apply to main SHA `e12f007...`, not to a later PR head. The current WP00-A documentation commits must receive their own exact-head required CI. Static AST inventory is not runtime coverage; runtime CI is not target-host acceptance.


### Follow-up correction on the inventory metric label

The main-baseline workflow logged the AST field `runtime_skip_call_count` as `runtime_skips`, which could be mistaken for the unittest run's 43 skipped cases. In this WP00-A branch, `.github/workflows/validate-control-plane.yml` now prints `runtime_skip_calls` for the 29 AST call sites. The separate unittest summary remains the authority for runtime skipped-test count. This workflow change must be checked on the exact PR head; no current-head CI result is inferred from the main-baseline run.


### Cross-host execution reconciliation

The 43 skipped tests above describe the single Ubuntu `unittest discover` run, not the union of all workflow jobs.

- The Windows dynamic-port job `144989037236` on Validate run `47317755522` executed `WindowsFlutterBatchShimAcceptanceTests` (12 cases, 2 skipped because they require POSIX fixture executables) and `WindowsRunnerPipelineAcceptanceTests` (13 cases, 4 skipped for the same POSIX-fixture reason). It also ran artifact, Local Folder, legacy Runner and protected credential setup tests; the job reported `RESULT: WINDOWS DYNAMIC-PORT INTEGRATION PASSED`.
- WP-06 native Windows job `144989037613` executed `tests.test_windows_handle_relative_file_ops` and `tests.test_protected_bootstrap_transaction`: 41 tests, no skipped cases in the log, job SUCCESS. This includes the 7 Windows NTFS race cases and native handle smoke case that were skipped in Ubuntu discovery. These hosted Windows tests are PASS; they are not equivalent to the separate opt-in real ACL/AppContainer acceptance.
- Cross-platform Recovery Windows job `144989038418` ran additional runner, heartbeat, hardlink, proxy, execution and Linux-sandbox selections. It recorded 8 POSIX-fixture skips in the Runner pipeline selection, 1 POSIX-fixture skip in long-I/O heartbeat, 3 optional browser skips, 4 POSIX-fixture skips in the Windows execution selection, and 7 Linux-only sandbox skips.
- Cross-platform Recovery Ubuntu job `144989038056` ran Linux host tests and recorded Windows-only / optional-browser skips; its Linux Bubblewrap and Terminal host acceptance steps succeeded on the ephemeral Ubuntu host.

**Corrected interpretation:** the 8 Windows NTFS race/native handle tests are PASS on the hosted Windows WP-06 job, not UNKNOWN. The 3 opt-in PSEC ACL/AppContainer target-host tests remain SKIPPED. The optional self-hosted Runner acceptance job remains SKIPPED. The six optional browser tests skipped during initial Ubuntu discovery are handled separately: four were rerun in explicit Chromium/Firefox/WebKit steps, while two optional browser tests are not proven by those dedicated steps.

The POSIX-fixture skips on Windows are not evidence of a platform defect by themselves; they identify tests whose deterministic fixture executable is POSIX-specific. Their corresponding real `cmd.exe` acceptance cases are exercised in the dedicated Windows dynamic-port workflow. Keep any case not explicitly rerun on a supported host classified as SKIPPED/UNKNOWN rather than inferring coverage from a sibling test.


## 2026-12-05 — Work Playlist source/action crosswalk

- View: `dashboard/index.html` `data-tab="work-playlist"`; Code Navigator id `work-playlist`.
- Module: `dashboard/work-playlist.js`.
- Read sources: public GitHub REST `GET /issues?state=all` and `GET /pulls?state=open`; no DCP Gateway or Local Auth Proxy route is called by this view.
- Controls: Refresh, Play All (Planner), Pause, Resume, Stop, Next Eligible, select issue, mark reviewed/reset review. All actions modify browser-local planner state only.
- Persistent state: browser `localStorage` stores planner mode, selected issue, cursor and review marks; this is not a server-side or cross-device checkpoint.
- Authority: no Issue/PR write, branch creation, code execution, Runner, deployment or merge capability.
- Tests: `tests/work_playlist.test.cjs`; Dashboard contract: `tests/test_dashboard_contract.py`; CI includes Node tests in DCP Automation Controller.
- The mapping covers this new view only; other Dashboard views/actions still require full route/handler/permission/evidence mapping.
