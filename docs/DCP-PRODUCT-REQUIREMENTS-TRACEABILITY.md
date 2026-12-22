# DCP Product Requirements Traceability — Master Matrix

**Baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Product specification:** [DCP Master Product Specification](DCP-MASTER-PRODUCT-SPECIFICATION.md)  
**Capability status:** [DCP Complete Capability Catalog](DCP-CAPABILITY-CATALOG.md)  
**Method:** Recursive Git tree + source/document inspection + GitHub issue/PR/workflow evidence.  
**Status:** PARTIAL — product-level first-pass map; atomic function/route/schema/test-runner mapping remains required.

## Traceability rules

- Every requirement has a stable ID and one accountable module.
- Source path is implementation evidence only; test file presence is not a pass.
- A verified result must cite exact commit, workflow/run, job, environment and test/artifact evidence.
- CI SKIPPED, UNKNOWN, stale SHA, different SHA, mock-only and documentation-only results are not acceptance PASS.
- Capability must be authorized server-side at every API and storage boundary.
- Product requirements can be PLANNED while related infrastructure is EXISTING or PARTIAL.
- No row becomes VERIFIED until UI, API, backend, permission, test and acceptance criteria all pass.

## Requirement matrix

| Requirement ID | Product area | Primary source / current evidence | Test / workflow evidence | Status | Required acceptance / blocker |
|---|---|---|---|---|---|
| DCP-PRD-001 | Product vision and lifecycle | `docs/DCP-ARCHITECTURE.md`, `docs/DCP-IMPLEMENTATION-ROADMAP.md`, this spec | Product E2E not yet complete | PARTIAL | Adopt one product lifecycle and definition of done |
| DCP-SHELL-001 | Global app shell and navigation | `dashboard/index.html` | `tests/test_dashboard_contract.py` | PARTIAL | Verify each visible action, responsive states, auth and API wiring |
| DCP-WS-001 | Persistent workspace lifecycle | `tools/local_runner_agent/local_project.py`, `workspace.py`, Dashboard workspace view | `tests/test_local_project_registry.py`, `tests/test_local_runner_workspace.py` | PARTIAL | Persistent resumable workspace, member access, snapshots and restore |
| DCP-PROJ-001 | Project creation/import | GitHub App, `local_project.py`, `checkout.py`, Project Import view | `tests/test_cloud_gateway_github_app.py`, `tests/test_cloud_gateway_local_projects.py`, `tests/test_local_project_snapshot.py` | PARTIAL | Safe scaffolding and full authenticated import-to-job-to-preview flow |
| DCP-SRC-001 | File/source management | `tools/document_workflow/`, `tools/mcp_engine/`, local project snapshots | `tests/test_document_workflow_writer.py`, `tests/test_dashboard_document_lifecycle_contract.py` | PARTIAL | Full editor, project-scoped write grants, diff, history and rollback |
| DCP-VIS-001 | Visual App Studio | UI Simulator is prototype only; no production canvas/component model verified | `tests/test_dashboard_contract.py` covers dashboard contracts, not visual builder | PLANNED | Drag/drop, component tree, inspector, pages/tabs, responsive, logic/data binding and UI↔code adapter acceptance |
| DCP-CODE-001 | Code Studio | `dashboard/index.html` Code Navigator; VS Code config/integration | `tests/test_dashboard_contract.py`, relevant editor/runner tests | PARTIAL | Actual code editing/debugging/refactoring and safe write workflow |
| DCP-AI-001 | AI-assisted application creation/editing | `tools/project_intelligence.py`, `tools/dcp_project_intelligence.py`, Research OS API view | `tests/test_project_intelligence.py`, Dashboard contracts | PARTIAL | Prompt→proposal→diff→approval→apply→test; preserve Research OS Friend provider authority |
| DCP-DESIGN-001 | Design System Manager | Shared Route Color Manager only | Dashboard contract tests | PLANNED | Tokens, shared components, variants, versioning and design import/export |
| DCP-DATA-001 | Backend & Database Studio | Gateway SQLite stores/API; no app DB visual builder | Gateway and SQLite security tests | PLANNED | App schema/API/auth/data designer, migrations, isolated test DB |
| DCP-EXT-001 | Integration and plugin center | `tools/cloud_gateway/`, `tools/mcp_engine/`, provider adapters | Adapter-specific test suites | PARTIAL | Signed/trusted plugin manifests, scoped permissions, lifecycle and compatibility |
| DCP-FW-001 | Framework/target registry | `tools/project_intelligence.py`, `tools/local_runner_agent/web_build.py` | `tests/test_project_intelligence.py`, `tests/test_local_web_build.py` | PARTIAL | Framework/SDK/target compatibility registry and verified target matrix |
| DCP-DEV-001 | Device/environment registry | `tools/dev_environment.py`, emulator and Runner readiness modules | `tests/test_dev_environment.py`, Runner readiness tests | PARTIAL | Unified device enrollment, capability/health and permission lifecycle |
| DCP-RUN-001 | Runner and execution | `tools/cloud_gateway/runner_registry.py`, `job_control.py`, `tools/local_runner_agent/` | Runner registry, scheduler, pipeline and recovery tests | PARTIAL | Multi-target scheduling, durable workspace binding, host isolation and recovery acceptance |
| DCP-TERM-001 | Terminal & Script Library | Terminal catalog/grants/authorization/executor/isolation | `tests/test_terminal_*.py`, `tests/test_cloud_gateway_terminal_*.py` | BLOCKED | PSEC target-host acceptance (#166), OS isolation, cancellation and cleanup; templates remain disabled |
| DCP-BUILD-001 | Build Center | `tools/local_runner_agent/web_build.py`, `execution.py`, `pipeline.py` | `tests/test_local_web_build.py`, `tests/test_local_runner_pipeline_e2e.py` | PARTIAL | Verified framework matrix, artifact provenance and target-host acceptance |
| DCP-TEST-001 | Automated Testing Studio | Python suites, CI workflows, browser test adapters | Validate, Recovery, browser tests | PARTIAL | Product-level test profiles, visual regression, WCAG, security and performance acceptance |
| DCP-PREVIEW-001 | Preview and live development | `tools/local_runner_agent/runtime.py`, Gateway `preview.py`, Auth Proxy preview routes | `tests/test_local_runtime.py`, `tests/test_authenticated_preview.py` | PARTIAL | Full imported-app preview; dev server/SSR/HMR/WebSocket only where verified |
| DCP-APPCTRL-001 | Application Control Center | PR #180 plan merged 2026-12-05; PR #181 typed contract merged 2026-12-14; schema and tests present on main@501693d | `schemas/application-control.schema.json`; `tests/test_application_control_schema.py`; current-main reconciliation addendum in `DCP-APPLICATION-CONTROL-CENTER-PLAN.md` | PARTIAL | Registry API/store, adoption enforcement, device/agent, app operation handlers, tenant authorization/audit and Windows/E2E evidence remain unimplemented or unverified |
| DCP-OPS-001 | Live app operations | Runtime Manager static process lifecycle | `tests/test_local_runtime.py`, Runner lifecycle suites | PARTIAL | Generic application/service/worker adapters and health/resource controls |
| DCP-REL-001 | Release Center | `.github/workflows/package-release.yml`, artifact/provenance modules | `tests/test_release_packaging.py`, artifact tests | PARTIAL | Release approval, signing, SBOM, provenance and rollback |
| DCP-DEPLOY-001 | Deployment Center | `.github/workflows/deploy-pages.yml`, cloud infrastructure gates | Pages run 46379424153; infrastructure tests | PARTIAL / BLOCKED | Pages is static only; application/backend deployment requires explicit approval and live target acceptance |
| DCP-COLLAB-001 | Concurrent collaboration | Multi-account architecture ADR only | No complete collaboration E2E suite identified | PLANNED / BLOCKED | Real-time presence, concurrent edit, conflict resolution and audit after UB-02 |
| DCP-IAM-001 | Identity and access | `tools/local_auth_proxy.py`, OIDC modules, owner/session/grant APIs | `tests/test_local_auth_proxy.py`, OIDC suites, proxy authorization tests | PARTIAL / BLOCKED | All-account tenant membership, resource ownership and cross-tenant negative matrix (#174) |
| DCP-SEC-001 | Security center | `tools/http_json.py`, `tools/protected_bootstrap_transaction.py`, Windows PSEC modules | HTTP security, WP-06, PSEC test suites | PARTIAL / BLOCKED | Full scanner coverage; PSEC host acceptance; tenant isolation |
| DCP-POL-001 | Policy/governance | `tools/cloud_gateway/policy.py`, infrastructure gates, budget guard, local-first mode | Policy, infrastructure and budget suites | PARTIAL | Unified evaluation and auditable decisions for every privileged action |
| DCP-AUDIT-001 | Audit/evidence | Job events, checkpoints, evidence validator, artifact digests, audit view | Gateway artifact/job, checkpoint, dashboard tests | PARTIAL | One append-only actor/tenant/action/policy/evidence ledger |
| DCP-MON-001 | Monitoring/diagnostics | `/healthz`, preflight, Runner health, bounded logs | Gateway, Runner and environment tests | PARTIAL | Metrics, alerts, application/process monitoring and diagnostic exports |
| DCP-REC-001 | Backup/recovery | Job checkpoints/replay, WP-06 transaction journal | `tests/test_cloud_gateway_job_control.py`, recovery suites, WP-06 tests | PARTIAL | Workspace/project/database/artifact backup and verified restore/DR |
| DCP-OFF-001 | Offline/multi-device continuity | Local-first and durable jobs | Local-first and recovery suites | PLANNED | Offline sync queue, conflict reconciliation and multi-device resume |
| DCP-DOC-001 | Documentation/architecture studio | Document Generator, docs index and source audit tools | `tests/test_document_workflow_*.py`, dashboard document lifecycle tests | PARTIAL | Source-derived API/architecture docs, reports and version history |
| DCP-SDK-001 | Extensibility / platform SDK | Existing provider/Runner/framework adapter patterns | Adapter-specific contract tests | PLANNED / PARTIAL | Versioned SDKs, module manifests, trust and compatibility validation |
| DCP-MODE-001 | DCP Local/Private Cloud/Optional Cloud modes | `docs/local-first-mode.md`, Gateway provider gates | `tests/test_cloud_gateway_local_mode.py`, provider/gate suites | PARTIAL | Private Cloud topology and approved transitions; Optional Cloud remains OFF by default |
| DCP-CP-001 | Control plane and domain architecture | Gateway, Auth Proxy, job control, runner registry, UB architecture ADR | Gateway/Auth Proxy/OIDC tests | PARTIAL | UB-02 tenant runtime and domain service authorization |
| DCP-INT-001 | Research OS/VCC/Calendar integrations | Research OS API view and architecture ADR | `tests/test_dashboard_contract.py`, connector tests where present | PARTIAL | Verify each adapter and keep external domain DB ownership separate |
| DCP-INV-001 | Existing repository module inventory | 371-file Git tree, `dashboard/index.html`, `tools/`, `tests/` | `scripts/audit_test_inventory.py`, `tests/test_audit_test_inventory.py` | PARTIAL | Per-file/function/API/handler/test/workflow mapping |
| DCP-ISS-001 | Issue/PR history | Issues #165/#166/#174; PR #172/#173/#180/#181; merged #175/#179 | GitHub metadata, exact-head workflow runs | PARTIAL | Reconcile issue #165 admin state; update active PR register on each audit |
| DCP-WP-001 | Work-package execution | CEEP, implementation roadmap, remaining work inventory | Required CI and per-WP suites | PARTIAL | Atomic task/dependency/owner/evidence register |
| DCP-TRACE-001 | Requirements traceability | This matrix and WP-00 documents | `tests/test_audit_test_inventory.py`, Dashboard mapping contract | PARTIAL | Complete requirement→handler→test function→workflow job→acceptance evidence |
| DCP-E2E-001 | Full product journey | Existing import/build/test/preview slices | Local Runner pipeline and browser tests | BLOCKED | Complete one authorized Workspace→Project→Design→Build→Deploy→Rollback flow |
| DCP-ADV-001 | Adversarial security acceptance | WP-06 merged; PSEC and UB-02 open | WP-06 37 native tests; PSEC/tenant suites | PARTIAL / BLOCKED | PSEC target-host, tenant cross-access and application-control abuse tests |
| DCP-GATE-001 | Quality/release gates | Active `protect-main-required-ci` ruleset | Main exact-head runs 46440709425, 46440709322, 46440709469 | PARTIAL | Add product acceptance gates for UI/API/tenant/host/deployment/rollback |

## GitHub issue / PR linkage

| Work item | Current state at baseline | Product requirement linkage |
|---|---|---|
| Issue #165 WP-06 path-race | Open issue record; merged PR #179 provides bounded exact-head Windows NTFS acceptance PASS | DCP-SEC-001, DCP-REC-001, DCP-ADV-001 |
| Issue #166 PSEC target-host | Open / BLOCKED; hosted probe is not target-host acceptance | DCP-TERM-001, DCP-RUN-001, DCP-SEC-001 |
| Issue #171 WP-00 inventory | Closed by merged PR #175; that audit baseline predates PR #179 | DCP-INV-001, DCP-TRACE-001 |
| Issue #174 UB-02 tenancy | Open; runtime isolation not accepted | DCP-IAM-001, DCP-COLLAB-001, DCP-APPCTRL-001 |
| PR #172 WP-06 rebase | Draft; based on older main; mergeable=false at audit | WP-06 only; reconcile against merged #179 before further action |
| PR #173 PSEC runtime | Draft; exact-head CI green; target-host issue #166 remains | DCP-TERM-001, DCP-SEC-001 |
| PR #180 Application Control plan | Merged 2026-12-05; design plan only | DCP-APPCTRL-001 |
| PR #181 typed contracts | Merged 2026-12-14; schema/tests are on main, runtime remains separate | DCP-APPCTRL-001 |

## Required next traceability increment

For every source-backed requirement, add:
1. Exact UI view and DOM control ID.
2. Event handler and client state transition.
3. API method/path, request/response schema and auth/CSRF rules.
4. Backend handler/service/store and data ownership.
5. Runner/adapter capability and policy decision.
6. Test module + exact test function + workflow/job.
7. Exact-head run, test output and evidence artifact.
8. Failure/retry/cancel/recovery behavior.
9. Audit event and required permission.
10. Explicit status and dependency.

**No source or test row may be marked VERIFIED until the entire required chain is demonstrated.**
## Atomic Workspace and Project Studio traceability (WSP-01 / PST-01)

This section expands the first-pass module row into 47 atomic functions. Detailed workflow and acceptance criteria are defined in [Workspace Center & Project Studio Work Packages](DCP-WORKSPACE-PROJECT-STUDIO-WORK-PACKAGES.md). A status of PARTIAL means related primitives exist, not that the complete user-facing function is accepted.

| Requirement ID | Atomic function | Current source evidence | Test evidence / required test | Status |
|---|---|---|---|---|
| WSP-001 | List My Workspaces | tools/cloud_gateway/server.py:/api/local-projects; tools/local_runner_agent/local_project.py | tests/test_cloud_gateway_local_projects.py; tests/test_local_project_registry.py | PARTIAL |
| WSP-002 | Create Personal Workspace | No persistent Workspace aggregate/API on audited main | Future WSP-01B store + API tests | PLANNED |
| WSP-003 | Create Organization Workspace | No organization Workspace creation/runtime tenant enforcement; issue #174 | Future tenant isolation and membership tests | PLANNED / BLOCKED |
| WSP-004 | Open Workspace | Local project detail route only; no persistent Workspace route | tests/test_cloud_gateway_local_projects.py; future workspace access tests | PARTIAL |
| WSP-005 | Resume Workspace | JobStore resume/recovery is job-level, not Workspace resume | tests/test_cloud_gateway_job_control.py; tests/test_local_runner_workspace.py | PARTIAL |
| WSP-006 | Rename / Update Workspace | No persistent Workspace update handler/store | Future optimistic concurrency/API tests | PLANNED |
| WSP-007 | Archive Workspace | No Workspace archive lifecycle | Future archive transaction tests | PLANNED |
| WSP-008 | Restore Workspace | Job recovery exists; Workspace restore does not | tests/test_cloud_gateway_job_control.py; future snapshot restore tests | PARTIAL |
| WSP-009 | Manage Members | Architecture only; UB-02 issue #174 remains open | Future membership/revocation negative matrix | PLANNED / BLOCKED |
| WSP-010 | Manage Workspace Permissions | Scoped auth exists for some APIs; no Workspace grants domain | tests/test_cloud_gateway_local_projects.py; future workspace grant tests | PARTIAL |
| WSP-011 | View Workspace Projects | Local Project Registry lists projects; no Workspace-project aggregate | tests/test_local_project_registry.py; tests/test_cloud_gateway_local_projects.py | PARTIAL |
| WSP-012 | View Workspace Files | Snapshot/source inspection only; no full Workspace file manager | tests/test_local_project_snapshot.py; future file API tests | PARTIAL |
| WSP-013 | View Branches and Versions | GitHub App branch/ref catalog and commit resolution | tests/test_cloud_gateway_github_app.py | PARTIAL |
| WSP-014 | Manage Environments | Environment readiness and Runner registries; not Workspace environment management | Existing environment readiness/runner tests; future workspace env tests | PARTIAL |
| WSP-015 | View Workspace Activity | Job events/logs exist; no unified Workspace activity feed | tests/test_cloud_gateway_job_control.py; future activity query tests | PARTIAL |
| WSP-016 | Create Workspace Snapshot | Local project immutable snapshots exist, not Workspace aggregate snapshots | tests/test_local_project_snapshot.py | PARTIAL |
| WSP-017 | Backup Workspace | No complete Workspace backup/restore workflow | Future backup integrity and recovery tests | PLANNED |
| WSP-018 | Recover Workspace | Job recovery and local snapshot primitives only | tests/test_cloud_gateway_job_control.py; tests/test_local_project_snapshot.py | PARTIAL |
| WSP-019 | Workspace Search | No access-scoped Workspace global search | Future tenant-filtered search tests | PLANNED |
| WSP-020 | Workspace Notifications | Job events exist; no Workspace notification/subscription domain | Future revocation/replay/deduplication tests | PLANNED |
| PST-001 | Create Project | Registry registration exists; no unified Project creation lifecycle | tests/test_local_project_registry.py | PARTIAL |
| PST-002 | Browse Templates | No reviewed project template gallery/manifest registry | Future template trust/compatibility tests | PLANNED |
| PST-003 | Scaffold from Template | No safe project scaffolding lifecycle | Future deterministic scaffold/path safety tests | PLANNED |
| PST-004 | Import from GitHub | GitHub App catalog/ref/commit/tree inspection exists; no complete project import lifecycle | tests/test_cloud_gateway_github_app.py; tests/test_cloud_gateway_github_app_runtime.py | PARTIAL |
| PST-005 | Import from Local Folder | Explicit root enrollment and immutable snapshot support | tests/test_local_project_registry.py; tests/test_local_project_snapshot.py | PARTIAL |
| PST-006 | Import Existing Application | No general archive/application import workflow | Future archive traversal and import approval tests | PLANNED |
| PST-007 | Refresh Project Source | Local project fingerprint refresh exists; not unified provider refresh | tests/test_local_project_registry.py; tests/test_local_project_snapshot.py | PARTIAL |
| PST-008 | Project Registry | Local project registry and API exist; not tenant/workspace unified | tests/test_local_project_registry.py; tests/test_cloud_gateway_local_projects.py | PARTIAL |
| PST-009 | Project Explorer | Bounded project metadata/source inventory only; no full file explorer | tests/test_project_intelligence.py; tests/test_local_project_snapshot.py | PARTIAL |
| PST-010 | Project Overview | Project Intelligence provides framework/project discovery | tests/test_project_intelligence.py | PARTIAL |
| PST-011 | Project Settings | No complete versioned project settings domain | Future settings schema/API/concurrency tests | PLANNED |
| PST-012 | Framework Selection | Framework detection exists; explicit selection and persisted adapter incomplete | tests/test_project_intelligence.py | PARTIAL |
| PST-013 | Runtime Selection | Runner/toolchain detection exists; runtime profile selection incomplete | Existing runner capability tests; future runtime registry tests | PARTIAL |
| PST-014 | Target Platform Selection | Target-aware Runner/job routing exists; full target registry incomplete | tests/test_cloud_gateway_job_control.py; runner registry tests | PARTIAL |
| PST-015 | Environment Configuration | Environment readiness/config primitives exist; project-scoped environment manager incomplete | Existing environment readiness tests; future secret-reference tests | PARTIAL |
| PST-016 | Dependency Inspection | Project Intelligence reads manifests and detects requirements without executing | tests/test_project_intelligence.py | PARTIAL |
| PST-017 | Dependency Installation Request | Automatic dependency install intentionally disabled; no approved installer workflow | Future sandbox/network/approval tests | PLANNED / BLOCKED |
| PST-018 | Branch Catalog | GitHub App lists refs/branches and resolves commit | tests/test_cloud_gateway_github_app.py | PARTIAL |
| PST-019 | Branch Switch | No safe project branch switch/worktree lifecycle | Future source-preservation/conflict tests | PLANNED |
| PST-020 | Project Version History | Immutable local snapshots exist; unified version/history view incomplete | tests/test_local_project_snapshot.py | PARTIAL |
| PST-021 | Project Access Control | Project API has role boundaries; project-scoped grants/tenant isolation incomplete | tests/test_cloud_gateway_local_projects.py; issue #174 | PARTIAL / BLOCKED |
| PST-022 | Project Archive / Restore | No complete Project archive/restore lifecycle | Future archive/restore integrity tests | PLANNED |
| PST-023 | Project Build Handoff | Typed Job/Runner build pipeline exists for bounded project adapters | tests/test_cloud_gateway_local_projects.py; tests/test_cloud_gateway_job_control.py | PARTIAL |
| PST-024 | Project Test Handoff | CI and browser test infrastructure exists; no unified user-configurable project test profile | Validate/recovery/browser test suites | PARTIAL |
| PST-025 | Project Preview Handoff | Authenticated static preview exists; not general dev server/SSR/HMR | Preview proxy/browser tests | PARTIAL |
| PST-026 | Project Export | Artifact storage exists; complete source project export is not verified | Artifact tests; future export manifest tests | PARTIAL |
| PST-027 | Project Compare | No complete UI/source snapshot compare workflow | Future diff/path safety tests | PLANNED |

**Coverage boundary:** These 47 rows cover only Workspace Center and Project Studio. The remaining product modules still require atomic function → workflow → acceptance rows. No requirement becomes VERIFIED until its complete UI/API/storage/authorization/audit/failure and exact-head evidence is attached.


## WSP-01B execution traceability overlay — 2026-11-30

This append-only overlay supersedes the earlier “next deliverable is WSP-01A” planning note. It records current PR evidence without changing historical source-audit baselines.

| Requirement ID | Atomic capability | Source / contract / PR evidence | Test / workflow evidence | Status |
|---|---|---|---|---|
| WSP-021 | Define trusted identity context | `schemas/identity-context.schema.json`; PR #183 | `tests/test_workspace_identity_contracts.py`; exact-head CI 3/3 | PARTIAL — contract only |
| WSP-022 | Define Tenant lifecycle contract | `schemas/tenant.schema.json`; PR #183 | `tests/test_workspace_identity_contracts.py`; exact-head CI 3/3 | PARTIAL — no runtime provisioning |
| WSP-023 | Define tenant-bound Workspace contract | `schemas/workspace.schema.json`; PR #183 | `tests/test_workspace_identity_contracts.py`; exact-head CI 3/3 | PARTIAL — no persistence/API/UI |
| WSP-024 | Define Workspace Membership contract | `schemas/workspace-membership.schema.json`; PR #183 | `tests/test_workspace_identity_contracts.py`; exact-head CI 3/3 | PARTIAL — no membership enforcement |
| WSP-025 | Inventory configured persistence paths safely | `tools/dcp_store_inventory.py`; PR #185 | 8 focused tests; full 1,129-test Python suite; exact-head CI 3/3 | CODE COMPLETE — target-host inventory pending |
| WSP-026 | Back up and rehearse restore of one SQLite store | `tools/dcp_store_backup.py`; PR #187 | `tests/test_dcp_store_backup.py`; exact-head CI 3/3; 1,139 tests including 10 backup tests | CODE COMPLETE — target-host run pending; one store only |
| WSP-027 | Establish canonical principal/tenant authority boundary | `docs/ADR-WSP-01B-CANONICAL-IDENTITY-AUTHORITY.md`; PR #186 | Exact-head CI 3/3; source cross-check | PROPOSED — not a migration approval |
| WSP-028 | Bind verified OIDC issuer/audience into Gateway identity assertion | `tools/cloud_gateway/oidc_assertion.py`, `oidc_edge_signer.py`, `server.py`, Nginx ingress; implementation PR #188 (Draft) | `test_cloud_gateway_oidc_edge_signer.py`, `test_cloud_runner_user_api.py`, ingress/preflight/proxy tests; exact-head CI rerun pending after explicit legacy-fixture correction | IN PROGRESS — issuer-bound transport only; no stable principal or tenant authorization |
| WSP-029 | Persist principal/external identity/tenant/membership in Gateway control-plane DB | Candidate `DCP_GATEWAY_DATABASE`; ADR #186 | Future migration/rollback and two-tenant adversarial tests | BLOCKED — target-host backup/restore and independent review required |

**Dependency order:** WSP-021..024 contracts → WSP-025 target-host inventory → WSP-026 verified backup/restore rehearsal → WSP-028 trusted issuer-bound assertion v2 → WSP-029 additive identity migration → Workspace persistence/API/UI. Project Studio runtime remains downstream of accepted Workspace ownership.


## 2026-12-19 current-main reconciliation correction

The earlier APPCTRL rows described PR #180/#181 as Draft candidates. GitHub confirms both were merged: #180 on 2026-12-05 (merge `3e4b325e`) and #181 on 2026-12-14 (merge `9f6d062b`). The typed schema and its contract tests are present on main. This corrects the candidate status only; it does not claim registry/API/agent/runtime delivery. See the current-main evidence addendum in `DCP-APPLICATION-CONTROL-CENTER-PLAN.md` and child Issues #483–#487.


## 2026-12-22 current-main reconciliation correction

Current main is `d3b073cb11d29f917e7912f652ee5684726de9d2`. The prior APPCTRL trace row's `main@501693d` reference is a historical source anchor, not a claim that the row was re-audited at that SHA. Comparing that source anchor to current main found no changes to `schemas/application-control.schema.json` or `tests/test_application_control_schema.py`; PR #501 adds a closed-record regression test on its own branch. APPCTRL remains PARTIAL: schema/design foundation is present, while tenant-owned registry/API, adoption enforcement, device/agent trust and app operation handlers remain unimplemented or unverified. No runtime or Windows/E2E acceptance is claimed; Issues #484–#487 remain open.
