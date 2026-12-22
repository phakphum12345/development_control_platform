# DCP Complete Capability Catalog & Evidence Status

**Audit baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Tree:** 400 entries; 371 files; recursive response complete (`truncated=false`).  
**Status:** evidence-backed first-pass capability classification; detailed atomic handler/test trace remains in progress.

## Status key
- **PARTIAL** — useful implementation exists, but the complete user-facing workflow is not accepted.
- **PLANNED** — product requirement with no verified implementation in the audited baseline.
- **BLOCKED** — implementation or activation is held by a safety/acceptance dependency.
- **VERIFIED (bounded)** — a specific acceptance slice passed; do not generalize beyond its stated scope.
- A module can contain both existing and planned sub-capabilities.

## Product module matrix

| # | Module | Status | Existing evidence / current boundary | Required completion |
|---:|---|---|---|---|
| 1 | Product Vision & Objectives | PARTIAL | CEEP, architecture, roadmap and backlog docs exist | Adopt this master specification, ownership, roadmap and release definition |
| 2 | Global Application Shell | PARTIAL | `dashboard/index.html`; 23 views and interactive controls; README documents prototype/local/read-only boundaries | Unified navigation, live capability states, global search/actions/notifications, responsive accessibility and backend-connected flows |
| 3 | Workspace Center | PARTIAL | GitHub workspace selector, local project registry, job workspaces | Persistent resumable Workspace aggregate, projects/files/environments/members/snapshots/history and restore |
| 4 | Project Studio | PARTIAL | GitHub App catalog/import, Local Folder registry/snapshots, Project Intelligence | Safe new-project scaffolding, templates, unified project lifecycle and complete import-to-build journey |
| 5 | File & Source Management | PARTIAL | Source inspection, scoped local writer/document workflow, Code Navigator | Full project file manager/editor, safe multi-file writes, history/diff, recovery and permission enforcement |
| 6 | Visual App Studio | PLANNED | Existing UI Simulator is an isolated prototype; it is not a drag/drop visual builder | Canvas, component tree, inspector, pages/tabs, logic/data binding, no/low/full-code and round-trip adapters |
| 7 | Code Studio | PARTIAL | Code Navigator and VS Code integration; source inspection tools | Integrated editing/debugging/refactoring/diagnostics and approved write lifecycle |
| 8 | AI Development Center | PARTIAL | Project Intelligence and Research OS API integration; AI provider authority belongs to Research OS Friend | Prompt-to-app, visual/code edits, diff/preview/approval/apply/test, context/usage policy integration |
| 9 | Design System Manager | PLANNED | Shared route color manager is presentation-only | Tokens, themes, components, variants, versioning and project design-system binding |
| 10 | Backend & Database Studio | PLANNED | DCP control-plane SQLite stores and API contracts exist; not a user-app database builder | Schema/API/auth/data designer, migration, environment separation and safe test data |
| 11 | Integration & Plugin Center | PARTIAL | GitHub App, Azure/Orka, MCP and Research OS adapters exist | Trusted plugin registry, permission manifests, lifecycle, compatibility, SDK and audit |
| 12 | Framework & Target Registry | PARTIAL | Project Intelligence detects frameworks; web build docs describe static/Vite/Next/Angular; Flutter executor exists | Versioned SDK/runtime/target capability registry and verified build/run matrix |
| 13 | Environment & Device Registry | PARTIAL | Environment readiness, emulator tooling, runner/provider registries | Unified enrolled PC/mobile/browser/device registry, SDK/runtime health and permissions |
| 14 | Runner & Execution Center | PARTIAL | Local Runner, durable Job Control Plane, runner registry, Azure/Orka adapters | Unified capability-aware scheduler, persistent user workspace binding, interruption recovery and platform acceptance |
| 15 | Terminal & Script Library | BLOCKED | Typed catalog, grants, import/review and executor contracts exist; execution templates remain disabled | Verified OS isolation, target-host acceptance, per-script policy, process-tree/cancel/cleanup acceptance |
| 16 | Build Center | PARTIAL | Static web, Vite, Next and Angular build paths; Flutter executor and artifact upload | Complete target matrix, reproducibility, signed/provenance-bound outputs and user-facing build profiles |
| 17 | Automated Testing Studio | PARTIAL | Python tests, CI, Playwright/browser tests, Windows/Linux recovery suites | User-configurable test profiles, complete UI/API/DB/E2E, visual, accessibility and performance evidence |
| 18 | Preview & Live Development | PARTIAL | Static Runtime Manager and authenticated Preview Proxy | Framework dev servers, SSR/HMR/WebSocket where supported, remote/mobile preview and full imported-app acceptance |
| 19 | Application Control Center | CONTRACT FOUNDATION MERGED / RUNTIME GAP | PR #180 plan and PR #181 typed schema/tests are merged (#180: 2026-12-05; #181: 2026-12-14); schema and contract tests are on main. Current-main source reconciliation in `DCP-APPLICATION-CONTROL-CENTER-PLAN.md` finds no dedicated registry API/store, adoption handler or app operation runtime in the bounded search. | Tenant-owned registry/API, explicit adoption/grants, device/agent trust, typed operation adapters, reconciliation, audit and Windows acceptance remain open (#484–#487). |
| 20 | Live Development & Application Operations | PARTIAL | Static runtime/process lifecycle for preview sessions | General app/service/worker operations, metrics, crash detection and safe recovery adapters |
| 21 | Release Center | PARTIAL | Package workflow, artifacts and provenance foundations | Release candidates, approvals, signatures, SBOM, release history and rollback |
| 22 | Deployment Center | PARTIAL / BLOCKED | GitHub Pages publishes static Dashboard; cloud provider gates/adapters exist | Approved internal/external application deployment, backend deployment, health checks and rollback |
| 23 | Multi-account Collaboration | PLANNED / BLOCKED | Multi-account architecture design; UB-02 issue #174 | Tenant isolation, presence, concurrent editing, conflict handling, comments/reviews and audit |
| 24 | Identity & Access Management | PARTIAL / BLOCKED | Owner login, OIDC/trusted proxy, scoped grants and auth tests | All-account tenancy, personal/org membership, resource ownership, role revocation and cross-tenant negative matrix |
| 25 | Security Center | PARTIAL | HTTP parser hardening, protected bootstrap, PSEC candidate, Azure Key Vault integration | Full dependency/secret/license/SBOM scanner coverage, runtime isolation acceptance and remediation UI |
| 26 | Policy & Governance Center | PARTIAL | Gateway policy, infrastructure gates, budgets and local-first fail-closed defaults | Unified policy evaluation across AI, build, terminal, workspace, app control, cloud and deployment |
| 27 | Audit & Evidence Center | PARTIAL | Audit checklist, checkpoints, artifact digests, evidence validator and job events | Unified append-only audit for every domain/action with actor, tenant, policy, provenance and export |
| 28 | Monitoring & Diagnostics Center | PARTIAL | Health endpoints, preflight, environment readiness and bounded logs | Metrics, CPU/RAM/disk/network/process monitoring, alerting and diagnostic reports |
| 29 | Backup & Recovery Center | PARTIAL | Durable job checkpoints, replay integrity, WP-06 transaction journal | Workspace/project/database/config/artifact backup, restore validation and disaster recovery |
| 30 | Offline & Multi-device Continuity | PLANNED | Local-first operation and resumable job foundations | Offline queue, sync, conflict reconciliation, session continuity and PC/browser/iPhone resume |
| 31 | Documentation & Architecture Studio | PARTIAL | Document Generator and architecture/docs inventory | Source-derived docs, diagrams, API/schema docs, reports, release notes and versioning |
| 32 | Extensibility & Platform SDK | PLANNED / PARTIAL | Provider/Runner/framework adapter patterns | Versioned module manifests, plugin/adapter SDKs, permission boundaries and compatibility tests |
| 33 | DCP Deployment Modes | PARTIAL | Local-first mode, cloud provider abstractions and default-OFF provisioning gates | Validated Local/Private Cloud/Optional Cloud transitions, data residency, cost and health controls |
| 34 | Control Plane & Domain Architecture | PARTIAL | Gateway, Local Auth Proxy, job control, runner registry, policy and domain separation ADR | Close UB-02 runtime tenancy, contract/version governance and service authorization |
| 35 | Research OS & External Integration | PARTIAL | Research OS API connector and architecture boundary | Verify end-to-end adapters; preserve Research OS AI authority, VCC client role and Calendar domain DB ownership |
| 36 | Existing Repository Modules | PARTIAL | 371-file recursive tree and 23-view Dashboard inventory | Complete file/function/handler/API/test/workflow ownership map |
| 37 | GitHub Issues Register | PARTIAL | Open issues #165, #166, #174; #171 closed by #175 | Reconcile stale issue state, map all history and link each requirement to issue/PR/evidence |
| 38 | Engineering Work Packages | PARTIAL | WP-00, WP-06, PSEC, UB-02 and APPCTRL work slices | Dependency graph, atomic tasks, owners, acceptance, blockers and delivery sequence |
| 39 | Requirements Traceability | PARTIAL | Existing WP-00 traceability documents | Extend trace to every product requirement, source handler, test, workflow, evidence and release gate |
| 40 | End-to-end Acceptance | BLOCKED | Existing import/build/preview/test slices | One clean end-to-end project-to-deployment and rollback journey |
| 41 | Security & Adversarial Acceptance | PARTIAL / BLOCKED | WP-06 bounded target-host pass; PSEC and UB-02 still blocked | Complete tenant, PSEC, terminal, app-control, secrets and recovery adversarial matrices |
| 42 | Quality Gates & Release Readiness | PARTIAL | Active main ruleset and CI workflows | Product-level UI/API, tenant, target-host, provenance, deployment and rollback acceptance |

## Repository-backed implementation map

### Dashboard
- File: `dashboard/index.html`
- 23 declared navigation views: `home`, `account`, `project-import`, `terminal-studio`, `code-navigator`, `cloud-runners`, `infrastructure`, `dev-tools`, `ui-routes`, `ui-simulator`, `route-colors`, `github-api`, `repo-selector`, `repo`, `pr`, `user`, `workspace`, `evidence`, `gates`, `checkpoint`, `document-generator`, `audit`, `contact`.
- Source scan counted 152 static `<button>` elements. This is a markup count only, not 152 verified working product actions.
- UI Route Manager and UI Simulator include browser-local/prototype behavior. Do not represent them as production app-building or deployment.

### Backend and execution
- Gateway/API: `tools/cloud_gateway/server.py`, `service.py`.
- Durable jobs: `job_control.py`, `store.py`, `scheduler.py`.
- Runner/provider: `runner_registry.py`, `runner_bootstrap.py`, `runner_cleanup.py`, `provider_router.py`, Azure and Orka adapters.
- Local Auth Proxy: `tools/local_auth_proxy.py`.
- Local Runner: `tools/local_runner_agent/`.
- Build/runtime/preview: `web_build.py`, `execution.py`, `pipeline.py`, `runtime.py`, `preview.py`, `browser_test.py`.
- Terminal: `terminal_catalog.py`, `terminal_grants.py`, `terminal_authorization.py`, `terminal_executor.py`, `terminal_isolation.py`.
- Security: `tools/protected_bootstrap_transaction.py`, `windows_handle_relative_file_ops.py`, PSEC helpers.
- Document workflow: `tools/document_workflow/`.
- MCP: `tools/mcp_engine/`.
- Image lab: `tools/local_image_lab/`.

### Build and preview limits
- Existing web build adapters include static HTML/CSS/JS, Vite, Next.js and Angular, with local dependencies/toolchain requirements.
- Dependency installation and package lifecycle scripts are not automatically run.
- Next.js build output is not, by itself, a Next server/SSR/HMR runtime.
- Authenticated Preview Proxy is static-output focused; general dev-server, SSR, HMR and WebSocket support must be verified separately.

## Safety and status corrections

1. PR #179 merged WP-06 handle-relative Windows primitives. Its exact-head evidence includes 37 native tests and bounded Windows 11 ProfessionalEducation/NTFS target-host acceptance PASS. The same PR explicitly says AppContainer effective access was NOT_TESTED, Windows Runner acceptance was SKIPPED, and its evidence does not prove every attacker schedule or power-loss scenario. Issue #165 remains administratively open at this audit; do not describe it as unresolved without acknowledging PR #179's bounded pass.
2. Issue #166 remains BLOCKED. A GitHub-hosted PSEC API availability workflow may conclude success while its evidence payload says the required API/features are unavailable. Target-host acceptance is still required. Terminal execution remains disabled.
3. Issue #174 remains open. Multi-account architecture is design guidance; tenant/principal enforcement and cross-tenant adversarial tests are not implemented/accepted.
4. PR #172 remains Draft and mergeable=false against an older base. PR #173 remains Draft and requires current-head/target-host evidence; rebase/merge readiness must be refreshed.
5. PRs #180 and #181 remain Draft. Their current exact-head Validate, Local-first and Recovery workflows passed, but the plan/schema do not implement Application Control runtime behavior.
6. GitHub Pages is static Dashboard publication only; it does not deploy Gateway, Local Auth Proxy, Runner or application domain databases.


## Current Workspace / IAM / Backup evidence overlay — 2026-11-30

| Capability | Current evidence | Current status | Remaining acceptance |
|---|---|---|---|
| Workspace Center | PR #183 contracts (CI 3/3), #184 source inventory (CI 3/3), #185 read-only diagnostic (CI 3/3), #187 SQLite backup rehearsal (CI 3/3) | PARTIAL / FOUNDATION IN PROGRESS | Target-host inventory, backup/restore, identity migration, tenant-owned Workspace persistence/API/UI |
| Identity & Access Management | PR #183 identity/tenant contracts, PR #186 authority ADR and PR #188 issuer-bound assertion v2 implementation (Draft; exact-head CI rerun pending) | PARTIAL / BLOCKED | Stable principal mapping, durable tenant membership, revocation, Workspace ownership and issue #174 two-tenant adversarial acceptance |
| Backup & Recovery Center | Durable Job checkpoints plus PR #187 one-database backup/restore rehearsal utility | PARTIAL / IN PROGRESS | Target-host run, coordinated multi-store recovery point and full restore drill |

These are current execution overlays. They do not retroactively change the baseline audit or imply that the full Workspace, IAM or Backup & Recovery capabilities are accepted.


## Current-main status correction — 2026-12-19

The prior capability table above was audited against the older baseline `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`. Current observed `main@f519deb4fe1b80b9a80f540fe7a672520f208963` includes merged PR #180 (plan) and #181 (typed contract/schema/tests). The former Draft wording is superseded: these are merged contract/design foundations, not runtime delivery. The row for Application Control Center is updated to distinguish those merged foundations from still-missing registry/adoption/agent/operation runtime acceptance. The repository-wide module statuses elsewhere in this historical first-pass catalog are not re-certified by this focused correction.


## Current-main status correction — 2026-12-22

The current repository baseline is `main@d3b073cb11d29f917e7912f652ee5684726de9d2`. The previous focused APPCTRL correction was observed at `main@f519deb4fe1b80b9a80f540fe7a672520f208963`; a comparison through current main shows no intervening change to `schemas/application-control.schema.json` or `tests/test_application_control_schema.py`. This does not re-certify the entire capability catalog. Application Control remains **CONTRACT FOUNDATION MERGED / RUNTIME GAP**: no new registry/adoption/operation runtime acceptance is established by the intervening Work Playlist, Gateway, ARPS, COMPAT, RCEP, workflow or VRAM changes. Issues #484–#487 remain open.
