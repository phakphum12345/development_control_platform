# DCP Implementation Status

**Repository:** `phakphum12345/development_control_platform`  
**Protocol:** DCP-CEEP v2.0 — Active (adopted 2026-12-19); v1.0 retained as historical record  
**Audit baseline:** `main` at `62d72bddd028399d0b96cd9c2f6e3b16a704b758`  
**Status:** IN_PROGRESS — source inventory and operational acceptance are not complete

## 1. Repository inventory

| Area | Baseline count | Coverage |
|---|---:|---|
| Git tree entries | 289 | Recursive tree captured |
| Files | 265 | File inventory captured |
| `tools/` | 78 | Subsystem map captured; per-file contracts still being traced |
| `tests/` | 86 | Test file inventory captured; requirement-level coverage still being traced |
| `docs/` | 58 | Document inventory captured; status reconciliation remains |
| GitHub Actions workflows | 7 | Workflow inventory captured |
| Dashboard views | 21 | View IDs enumerated from `dashboard/index.html` |
| API route families | 9+ | Gateway and Local Auth Proxy routes mapped at family level |

Counts are tied to the exact baseline above. New files on an unmerged feature branch are not included in these baseline counts.

## 2. Source subsystem map

| Subsystem | Main implementation | Current implementation boundary |
|---|---|---|
| Gateway HTTP/API | `tools/cloud_gateway/server.py`, `service.py` | HTTP routes, auth, jobs, artifacts, runner, infrastructure and terminal APIs exist; live host acceptance remains separate |
| Durable job control | `job_control.py`, `store.py`, `scheduler.py` | SQLite lifecycle, leases, checkpoints, retries, idempotency and scheduling exist; interruption/host recovery acceptance remains |
| Runner lifecycle/providers | `runner_registry.py`, `runner_bootstrap.py`, `runner_cleanup.py`, `provider_router.py`, `azure_*.py`, `orka*.py` | Azure/Orka adapters, budgets, OIDC, cleanup and opt-in gates exist; live provider acceptance is separately gated |
| Local Auth Proxy | `tools/local_auth_proxy.py` | Owner session, CSRF, signed proxy identity, artifact and preview routes exist; actual Windows host acceptance remains UNKNOWN |
| Local Runner | `tools/local_runner_agent/` | Enrollment, checkout, immutable snapshots, execution, build, browser tests, artifacts, workspaces, checkpoints and Terminal executor exist |
| Terminal Studio | `terminal_catalog.py`, `terminal_grants.py`, `terminal_authorization.py`, `terminal_executor.py`, `terminal_isolation.py` | Fixed typed commands, app grants and fail-closed isolation contract exist; Linux bubblewrap and Windows PSEC launchers are integrated, but target-host acceptance is incomplete; all templates disabled |
| Build/runtime/preview | `web_build.py`, `runtime.py`, `preview.py`, `browser_test.py` | Static/Vite/Next/Angular build paths and authenticated preview exist; broader framework/HMR/WebSocket/visual regression remain |
| Project intelligence | `project_intelligence.py`, `dcp_project_intelligence.py`, `architecture_planner.py` | Framework/project inspection and planning foundations exist; readiness and end-to-end AI workflow need closure |
| Document workflow | `tools/document_workflow/` | Writer/gateway workflow exists; complete Dashboard-to-persistent-writer acceptance and recovery need review |
| MCP engine | `tools/mcp_engine/` | Local STDIO read-only tools exist; browser integration and plugin ecosystem are not implemented |
| Developer environment | `dev_environment.py`, `local_runner_manager.py`, `universal_runner_factory.py` | Environment inspection and runner orchestration foundations exist; full visual workspace and self-upgrade remain |
| Local image lab | `tools/local_image_lab/` | Local image backend exists; complete feature and UI acceptance needs review |

## 3. Dashboard view inventory

The current Dashboard declares 22 views in `dashboard/index.html`:

1. `dev-tools`
2. `account`
3. `contact`
4. `project-import`
5. `infrastructure`
6. `cloud-runners`
7. `github-api`
8. `repo-selector`
9. `repo`
10. `pr`
11. `user`
12. `workspace`
13. `evidence`
14. `gates`
15. `checkpoint`
16. `document-generator`
17. `terminal-studio`
18. `code-navigator`
19. `ui-routes`
20. `ui-simulator`
21. `route-colors`
22. `audit`

The view count is not equivalent to complete feature acceptance. Several views are explicitly local-only, metadata-only, prototype-only or read-only.

## 4. API surface map

Gateway route families observed in `tools/cloud_gateway/server.py` include:

- Health: `/healthz`
- Owner session and GitHub App catalog/refs/project inspection: `/api/auth/*`, `/api/github/*`
- Local project registry: `/api/local-projects/*`
- Jobs, checkpoints, logs, events and artifacts: `/api/jobs/*`, `/api/artifacts/*`
- Runner registry and controls: `/api/runners/*`, `/v1/runner/*`
- Infrastructure lifecycle and gates: `/api/infrastructure/*`
- Cloud Runner user API: `/api/cloud-runners/*`
- Terminal authorization, templates, preview and job submission: `/api/terminal/*`
- Document workflow: `/api/document-workflow/*`

Local Auth Proxy routes are implemented separately in `tools/local_auth_proxy.py`. This is a route-family map; full method/path/body/role/CSRF matrix remains an inventory task.

## 5. Workflow inventory

| Workflow | Responsibility | Evidence boundary |
|---|---|---|
| `cloud-gateway-live-smoke.yml` | Explicit live Gateway smoke | Live provider/deployment checks only when deliberately configured |
| `cross-platform-recovery.yml` | Ubuntu/Windows recovery, Runner and auth-proxy suites | GitHub-hosted CI, not user-host acceptance |
| `deploy-pages.yml` | GitHub Pages deployment | Deployment workflow; deployment not authorized by this inventory |
| `local-first-emulator.yml` | Local-first Gateway and safe-default validation | CI simulation/contract evidence |
| `macos-cloud-runner.yml` | macOS Cloud Runner path | Provider-specific acceptance; not equivalent to Windows/Linux isolation |
| `static.yml` | Static checks and site validation | Static/CI evidence |
| `validate-control-plane.yml` | Control-plane contracts and Windows dynamic-port integration | CI and contract evidence; optional self-hosted host evidence remains separate |

## 6. Main-branch baseline evidence

At the recorded baseline SHA, the following three workflows were verified successful:
- Local-first Minimal Emulator
- Validate Control Plane
- Cross-platform Recovery Acceptance

These are historical exact-SHA CI results for the baseline, not current feature-branch results and not actual user-host acceptance.

## 7. Open implementation and acceptance work

- WP-00 source-to-test/API/Dashboard/requirements mapping: IN_PROGRESS.
- WP-18A Linux bubblewrap: integrated into TerminalScriptExecutor; exact-head GitHub-hosted Ubuntu runtime tests pass, including seccomp FD inheritance and detached-child termination. Target-host acceptance remains UNKNOWN.
- WP-18B Windows native process isolation: PSEC v1.1 capability/spec-creation probe, FlatBuffer policy builder, CreateProcessW launcher and Job Object process-tree facade are integrated into TerminalScriptExecutor. API readiness is at most READY_FOR_ACCEPTANCE; workspace/network enforcement, descendant cleanup and target-host adversarial acceptance remain BLOCKED. PSEC is not LPAC.
- WP-18B.1 filesystem authorization: architecture decision plus bounded projection primitives are committed on the WP-18B.1 branch. `windows_psec_projection.py` validates path components, rejects links/reparse points and unsupported objects, applies file/path/time ceilings, copies regular files, verifies a SHA-256 manifest, creates a separate scratch root, and exposes strict cleanup. Unit tests cover core cases. This is NOT an authorization boundary: native Windows handle-based traversal, exact Package-SID ACL application/verification, launcher integration before `ResumeThread`, cross-job tests, and target-host acceptance remain BLOCKED/PENDING. Do not enable Terminal or mutate source/shared ACLs.
- WP-18C process-tree and scratch cleanup: PARTIAL. Linux bubblewrap uses parent-death/PID-namespace containment and has a detached-child timeout test on the GitHub-hosted Ubuntu runner. A runner-authenticated Gateway status endpoint permits delayed cleanup only for the same worker's terminal_script workspace when the Gateway explicitly attests cleanup_safe. UNKNOWN, LEASE_EXPIRED, active, recent, mismatched, unavailable and preview-retained workspaces are preserved. User-host and Windows process-tree acceptance remain UNKNOWN.
- WP-18D adversarial security and host acceptance: PARTIAL. Real bubblewrap CI tests cover IPv4/IPv6/Unix socket creation, socketpair, io_uring_setup, zero effective capabilities, host-secret symlink isolation, and forked-child termination. Linux and Windows target-host acceptance harnesses now exist; neither has been run on the target user host, so operational evidence remains UNKNOWN.
- WP-18E CI/security/docs: PARTIAL. Cross-platform CI, PSEC capability/spec probe, and per-platform host harnesses are present; exact-head checks and target-host evidence remain open.
- WP-19 Windows host + Dashboard → Local Auth Proxy → Gateway: UNKNOWN.
- WP-20 artifact provenance through user workflow: PARTIAL; upload/download SHA-256 and tamper rejection exist.
- WP-21 Local Folder dependency-managed targets: PARTIAL.
- WP-22 Runner interruption recovery: PARTIAL.
- WP-23 additional framework/runtime adapters: PARTIAL.
- WP-24 full Import → Build → Preview → Test: PARTIAL.
- WP-25 browser traces/visual regression/WCAG: PARTIAL.
- WP-26 dependency/license/SBOM scanner coverage: PARTIAL.
- WP-27 Developer Workspace/Visual Workflow Builder: PARTIAL.
- WP-28 operations/monitoring/backup/restore/DR: PARTIAL.
- WP-29 AI Analyze/Propose/Apply/Verify and plugins: PARTIAL.
- WP-30 self-test/upgrade/rollback: PARTIAL.
- WP-31 final repository-wide regression and release gate: NOT STARTED.

## 8. Completion rule

Do not mark a Work Package PASS based only on source presence, test-file presence, skipped CI, stale SHA evidence, or GitHub-hosted CI where real-host acceptance is required. Keep missing or unverified evidence UNKNOWN. The Repository is not E2E Complete until the full WP register, requirement traceability, critical CI and required operational acceptance are closed.


## 2026-11-23 live-main reconciliation — exact SHA eaa9ceb91088c39b90d9b11b3817dc793e40005a

This is an append-only reconciliation. Sections above retain their original 2026-11-14 baseline (62d72bddd028399d0b96cd9c2f6e3b16a704b758) and historical counts; those values are not relabelled as current.

### Current recursive inventory

- Exact main SHA inspected: eaa9ceb91088c39b90d9b11b3817dc793e40005a.
- GitHub recursive tree response: complete, truncated=false; 340 blob/file paths.
- 111 Python/PowerShell implementation files under the audit's explicit source-extension rule, excluding test paths and workflow definitions.
- 117 test-path files under the audit's explicit path/name rule. This is not a collected-test count and not a count of tests passed.
- 9 GitHub Actions workflow files.
- 73 documentation/checkpoint/root README files under the audit's explicit scope.
- Dashboard Code Navigator mapping registry: 21 IDs, with exact-set contract assertion. The Dashboard itself has 22 declared views in this baseline's implementation-status inventory; these are different measures and must not be conflated.

### Current WP state (2026-11-23 audit)

- WP-00A: PASS for recursive path enumeration only.
- WP-00B: PARTIAL — primary Gateway/Proxy source boundaries, route families and Code Navigator mapping inspected; exhaustive API method/path/schema/role/CSRF/idempotency mapping remains open.
- WP-00C: PARTIAL — 117 test-path files counted and ten high-risk suites sampled for skip/fixture patterns; complete test collection/function/fixture/workflow trace remains open.
- WP-00D: PARTIAL / IN_PROGRESS — Master Command crosswalk recorded; historical baseline docs require full exact-SHA reconciliation.
- WP-18A–18E: retain PARTIAL/BLOCKED distinctions above; no target-host certification inferred.
- WP-19: UNKNOWN.
- WP-20–WP-30: PARTIAL as previously recorded; revalidate each exact source/test/host boundary before changing status.
- WP-31: NOT STARTED.

The current inventory and exact-head evidence are maintained in docs/DCP-LIVE-REPOSITORY-AUDIT-2026-11-23.md. Do not infer full repository acceptance from this append-only status note.


## 2026-11-25 current-main reconciliation — exact SHA 57589873583c706d4af9756709596fdba7c22de9

This dated section supersedes no historical baseline above. It records the current exact-main inventory only.

- Recursive tree: 371 entries = 343 blobs/files + 28 tree entries; response complete (`truncated=false`).
- 343 blobs; 212 Python files repository-wide; 101 files under `tools/`; 116 paths under `tests/` (112 Python, 3 PowerShell, 1 JavaScript); 73 files under `docs/`; 9 workflow files.
- Current main required checks on this SHA: `validate`, Linux Minimal Emulator, Windows dynamic-port launcher integration, and Windows 11 Auth Proxy + Gateway E2E all PASS. Optional Windows runner acceptance is SKIPPED and is not target-host PSEC acceptance.
- Current open PR snapshot: #138, #149, #150, #151, #152 and #155. Exact heads and CI states are recorded in [Live Repository Audit 2026-11-25](DCP-LIVE-REPOSITORY-AUDIT-2026-11-25.md).
- WP-00A is PASS for recursive path enumeration only. WP-00B, WP-00C and WP-00D remain PARTIAL; WP-00E remains IN_PROGRESS.
- This is not a semantic completion or release-readiness claim. Full source/API/Dashboard/test-function/workflow/acceptance trace and target-host validation remain open.


## 2026-12-04 current-main reconciliation — main SHA e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4

This append-only checkpoint supersedes none of the historical counts above. Earlier sections remain tied to their explicitly named baselines and must not be presented as current.

- Exact current-main recursive inventory: 410 tree entries = 381 files + 29 directories; 94 docs, 125 tests, 107 tools and 10 workflows; response complete (truncated=false). Counts are path inventory only.
- Exact-main required workflows at this baseline: Validate Control Plane run 47317755522 PASS; Local-first Minimal Emulator run 47317755502 PASS; Cross-platform Recovery Acceptance run 47317755552 PASS. The optional self-hosted Windows acceptance is not inferred from these hosted workflow results.
- WP00-A #231 remains IN_PROGRESS. Current source/API/Dashboard/test trace is the first mapping slice in [WP00-A Source/API/Dashboard/Test Traceability](DCP-WP00A-SOURCE-API-DASHBOARD-TRACEABILITY.md); exact-main metadata is in [WP00-A Live Inventory](DCP-WP00A-LIVE-INVENTORY-2026-12-04.md).
- The trace is currently route-family level, not a complete per-route auth/tenant/resource/store/audit/negative-test matrix. Dashboard mapping covers 23 declared views, not every DOM action. Production-module/test/workflow mapping and PR-by-PR exact-head/review/thread reconciliation remain incomplete.
- PR #272 is the current-main WP00-A documentation candidate. Its three repository workflows completed successfully on exact head 0773ca3a58eff40ca326f2aaea6c76edcfa020c4; optional self-hosted Windows runner acceptance was SKIPPED. It remains Draft and is not final WP00-A acceptance.
- WP-18 remains PARTIAL/BLOCKED where target-host evidence is absent. Terminal templates remain disabled. Do not infer Windows PSEC, macOS isolation, live cloud, production identity or Runner execution acceptance from hosted CI.
- Next: finish exhaustive route/method and Dashboard action mappings, production module/test/workflow trace, stale-doc classification and current exact-head PR reconciliation before closing #231.


## Current-main checkpoint — 2026-12-05

- Main: `7fce61318e62593371de888e08b5b676e17ee12a`; tree: `fad68aed38861796b1217e6d752b737c8e7e9c17`; 389 files / 29 directories.
- Dashboard Code Navigator has 24 mapped views after Work Playlist PR #280.
- Work Playlist is a public-read-only Issue/PR planner with browser-local checkpoint; it does not execute code or mutate GitHub.
- WP00-A remains IN_PROGRESS; see [current inventory](DCP-WP00A-LIVE-INVENTORY-2026-12-05.md).


## Current-main delivery checkpoint — 2026-12-07

- Exact main: df375e593d64e089fb2f1c585841ca54ff58d230. Recursive tree: 395 files / 29 directories. Open register: 39 Issues / 32 PRs.
- Post-merge main CI: Validate, Recovery, CEEP and Local-first all SUCCESS. CEEP: 1,184 tests, 43 skipped, 0 failures.
- WP00-A #231 remains IN_PROGRESS; #232 remains gated. PR #282 is synchronized and exact-head CI green. PR #289 is the active code/test inventory correction and is not merged.
- Tenant/resource authorization remains UNKNOWN at documented routes; do not promote role checks or focused test names to tenant-isolation PASS.


## Historical baseline notice — 2026-12-08

This file retains its original 2026-11-14 baseline at main@62d72bddd028399d0b96cd9c2f6e3b16a704b758 and must not be read as the current implementation status. The current append-only status register is docs/DCP-IMPLEMENTATION-STATUS.md at main@b908f35daec496a6ed40d80fffcce1a35bbcee17. The current requirements, test/acceptance and remaining-work registers are docs/DCP-REQUIREMENTS-TRACEABILITY.md, docs/DCP-TEST-AND-ACCEPTANCE-MATRIX.md and docs/DCP-REMAINING-WORK-INVENTORY.md. Historical evidence above is preserved; refresh live SHA/check/review data before any acceptance or merge decision.
