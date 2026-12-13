# DCP Remaining Work Inventory

**Repository:** `phakphum12345/development_control_platform`  
**Protocol:** DCP-CEEP v1.0 (Adopted)  
**Inventory baseline:** `main` at `62d72bddd028399d0b96cd9c2f6e3b16a704b758`  
**Audit date:** 2026-11-14  
**Status:** IN_PROGRESS — source-driven inventory; not a completion claim

## 1. Baseline and scope

The recursive Git tree at the baseline contains 289 entries: 265 blobs and 24 tree entries. The observed top-level inventory includes 78 files under `tools/`, 86 under `tests/`, 58 under `docs/`, 7 GitHub Actions workflows, 3 schemas, and the Dashboard, launchers, configuration, state and checkpoint assets. First-pass mapping also identified 21 Dashboard views and the Gateway route families; detailed handler-level trace remains open.

This inventory distinguishes implemented code, automated tests, CI evidence, and operational acceptance. A test existing is not proof that it ran on a target host. A passing GitHub-hosted workflow is not proof of the user's Windows host. Workstreams are grouped by acceptance boundary to avoid double-counting overlapping features.

## 2. Work Package register

| WP | Work Package | Current evidence / gap | Status |
|---|---|---|---|
| WP-00A | Repository tree and baseline capture | Exact main SHA and recursive tree captured: 289 entries / 265 blobs | PASS |
| WP-00B | Module/API/Dashboard/Workflow inventory | 78 tool files grouped by subsystem, 21 Dashboard view IDs, Gateway route families and all 7 workflows mapped; per-file entrypoint/handler tracing remains | IN_PROGRESS |
| WP-00C | Test-to-requirement traceability | All 86 baseline test files listed and mapped to 24 requirement groups; function-level and workflow/job-level trace remains | IN_PROGRESS |
| WP-00D | Documentation reconciliation | Added INDEX, IMPLEMENTATION-STATUS and REQUIREMENTS-TRACEABILITY; existing roadmap/backlog/continuity still require full reconciliation | IN_PROGRESS |
| WP-18A | Linux bubblewrap isolation launcher | Integrated into TerminalScriptExecutor; seccomp FD and allowlisted environment wired; real bubblewrap executor and detached-child tests pass on GitHub-hosted Ubuntu; target-host acceptance still UNKNOWN | PARTIAL / IN_PROGRESS |
| WP-18B | Windows native process isolation | PSEC v1.1 capability/spec-creation probe, FlatBuffer policy builder, CreateProcessW launcher and Job Object process-tree facade integrated; adversarial process tests and target-host acceptance remain BLOCKED | IN_PROGRESS / BLOCKED |
| WP-18C | Process-tree containment and cleanup | Linux bubblewrap parent-death containment now has a detached-descendant timeout test; authenticated Gateway cleanup attestation and conservative terminal-workspace reconciliation added. UNKNOWN, lease-expired, active, mismatched and retained workspaces are preserved; user-host/Windows acceptance remains absent | PARTIAL / IN_PROGRESS |
| WP-18D | Adversarial security and host acceptance | Added real bubblewrap adversarial tests and a Linux host acceptance harness; added a Windows PSEC host harness for workspace read-only, scratch write, host-profile canary denial, loopback network denial and Job Object descendant cleanup. Neither target-user host harness has been run; target-host evidence remains UNKNOWN | PARTIAL / IN_PROGRESS |
| WP-18E | Isolation CI, security review and documentation | Cross-platform recovery workflow, per-platform candidate launchers, capability probes and host acceptance harnesses exist; exact-head CI and independent target-host evidence remain required | IN_PROGRESS |
| WP-19 | Windows host and Dashboard → Local Auth Proxy → Gateway acceptance | Unit/integration contracts exist; live supported Windows-host evidence not present in the reviewed ledger | UNKNOWN |
| WP-20 | Artifact provenance and end-to-end SHA-256 verification | Gateway hashes upload and re-verifies downloaded bytes; tamper tests exist; Dashboard-to-download provenance acceptance remains | PARTIAL |
| WP-21 | Local Folder dependency-managed build targets | Immutable snapshots, trust allowlist and static/Vite builds exist; broader dependency-managed targets and install policy remain | PARTIAL |
| WP-22 | Runner interruption recovery and workspace lifecycle | Durable checkpoints, replay and cleanup code/tests exist; independent process and filesystem cleanup after host interruption remains | PARTIAL |
| WP-23 | Framework build/runtime adapters | Static, Vite, Next.js and Angular build paths exist; broader framework/runtime/HMR/WebSocket coverage remains | PARTIAL |
| WP-24 | Full Dashboard Import → Build → Preview → Test journey | Individual import, build, authenticated preview and browser-test capabilities exist; complete imported-project user journey and host evidence remain | PARTIAL |
| WP-25 | Browser traces, visual regression and accessibility | Browser tests and viewport checks exist; trace retention, visual baselines and full WCAG/axe acceptance remain | PARTIAL |
| WP-26 | Security scanners and supply-chain evidence | Existing security controls and workflow checks require complete scanner coverage review; dependency/license/SBOM policy and artifact evidence remain | PARTIAL |
| WP-27 | Developer Workspace and Visual Workflow Builder | Dashboard navigation, code navigator and route manager contracts exist; full editable workspace and visual workflow execution remain | PARTIAL |
| WP-28 | Operations, monitoring, backup/restore and disaster recovery | Gateway/provider lifecycle, budgets and cleanup controls exist; operational observability, backup restore drills and DR acceptance remain | PARTIAL |
| WP-29 | AI Analyze/Propose/Apply/Verify and plugin ecosystem | Project intelligence/planner/MCP foundations exist; bounded approval-gated end-to-end lifecycle and plugin contracts need completion | PARTIAL |
| WP-30 | DCP self-test, upgrade and rollback | Health/preflight/self-check foundations exist; signed/versioned upgrade, rollback and recovery acceptance remain | PARTIAL |
| WP-31 | Final repository-wide regression and release gate | No final source-to-requirement closure report or complete operational acceptance evidence | NOT STARTED |

**Register count:** 22 Work Packages (WP-00A–D and WP-18A–E and WP-19–WP-31). This is the current work-package grouping, not a claim that every atomic subtask has been discovered. WP-00A–D remain open until the full source/test/workflow/API/dashboard/docs mapping is complete.

## 3. Evidence reviewed

### Terminal isolation and process lifecycle
- `tools/local_runner_agent/terminal_isolation.py` — platform assessment only; Linux bwrap presence cannot become VERIFIED.
- `tools/local_runner_agent/terminal_executor.py` — calls `require_verified_isolation()` before workspace resolution and process launch; Linux uses bubblewrap; Windows routes through PSEC/CreateProcessW and a Job Object facade; timeout/cancel/error cleanup paths exist.
- `tools/local_runner_agent/workspace.py` — owner-bound workspace marker, quotas, symlink rejection, preview retention and cleanup.
- `tests/test_terminal_isolation.py`, `tests/test_windows_psec.py`, `tests/test_windows_psec_spec.py`, `tests/test_windows_psec_launcher.py`, and `tests/test_windows_psec_host_acceptance.py` — API, policy serialization, readiness gate, Job Object facade and host-harness contract tests. `tools/local_runner_agent/windows_psec_host_acceptance.py` is the target-Windows harness; it has not yet been run on the user's host.
- `tests/test_terminal_executor.py` — process timeout, cancellation, output limits and policy tests; not OS sandbox acceptance.
- `docs/DCP-TERMINAL-OS-ISOLATION.md` — correctly states all platforms BLOCKED and all templates disabled.

### Artifact integrity
- `tools/cloud_gateway/artifacts.py` — hashes upload stream with SHA-256, stores digest, verifies digest when opening download.
- `tests/test_cloud_gateway_artifacts.py` — includes tamper rejection.
- `tests/test_cloud_gateway_artifact_download.py` — includes exact bytes/ETag and tamper rejection.
- Remaining issue is end-to-end provenance acceptance through the Dashboard/user journey, not missing basic hash code.

### Runner and Dashboard integration
- `tools/local_runner_agent/pipeline.py` — Local Folder snapshot/trust checks, build dispatch, artifact upload, preview retention, checkpoints and cleanup.
- `tests/test_local_runner_pipeline_e2e.py` — covers static build, browser test evidence, artifact upload, terminal grant/workspace path, replay and Windows command path.
- `tests/test_dashboard_contract.py` — broad Dashboard route, import, job, preview, Terminal and safety contracts.
- These are code-level/integration tests; live Windows host acceptance remains separate.

## 4. First-pass API and Dashboard map

- Gateway route families: health, owner session, GitHub App repository/refs/project inspection, Local Project registry, Jobs/checkpoints/logs/events, artifacts/download, runners, infrastructure, Cloud Runner, Terminal, document workflow, and Runner v1 registration/ping/claim.
- Local Auth Proxy exposes a separate authenticated same-origin route surface; method/role/CSRF detail remains to be traced.
- Dashboard contains 21 views: `dev-tools`, `account`, `project-import`, `infrastructure`, `cloud-runners`, `github-api`, `repo-selector`, `repo`, `pr`, `user`, `workspace`, `evidence`, `gates`, `checkpoint`, `document-generator`, `terminal-studio`, `code-navigator`, `ui-routes`, `ui-simulator`, `route-colors`, `audit`.
- Detailed view → DOM handler → API call → service → test mapping remains IN_PROGRESS.

## 5. CI baseline

At the inventory baseline, the three main-branch workflows previously checked completed successfully:
- Local-first Minimal Emulator
- Validate Control Plane
- Cross-platform Recovery Acceptance

These runs are tied to the exact baseline SHA recorded above. They are CI evidence only, not real-host acceptance. Re-run and record exact head SHA evidence for each PR.

The repository contains seven workflow files:
- `.github/workflows/cloud-gateway-live-smoke.yml`
- `.github/workflows/cross-platform-recovery.yml`
- `.github/workflows/deploy-pages.yml`
- `.github/workflows/local-first-emulator.yml`
- `.github/workflows/macos-cloud-runner.yml`
- `.github/workflows/static.yml`
- `.github/workflows/validate-control-plane.yml`

## 6. Critical safety gates

1. All seven built-in Terminal templates remain disabled.
2. Do not set any platform to VERIFIED from executable presence or unit tests.
3. Windows PSEC v1.1 launcher is integrated but not VERIFIED; PSEC is not LPAC, and actual-host filesystem/network/process-tree acceptance is mandatory. Job Objects alone are insufficient.
4. Linux requires an explicit mount namespace, user/PID/IPC/UTS/network namespaces, reviewed seccomp policy, assigned workspace and per-job scratch, plus actual-host adversarial acceptance.
5. Process-tree termination and scratch cleanup must be independently verified after normal exit, timeout, cancellation, lease loss, Runner shutdown and crash.
6. CI results must be tied to exact head SHA and must not be described as user-host acceptance.
7. No PR merge without required gates and explicit user authorization.

## 7. Documentation gaps

Added on the inventory branch (not yet merged):
- `docs/INDEX.md`
- `docs/IMPLEMENTATION-STATUS.md`
- `docs/REQUIREMENTS-TRACEABILITY.md`

These additions provide the first-pass catalog and traceability structure. They do not close all per-file or per-test mapping.

Existing roadmap, backlog and continuity documents require reconciliation with merged PR #115 and current source. Do not overwrite historical audit records; append dated, SHA-scoped checkpoints.

## 8. Next execution sequence

1. Complete WP-00B/00C by mapping every source module, API route, Dashboard view, workflow, test and requirement.
2. Complete WP-00D by reconciling roadmap/backlog/continuity and adding status/traceability docs.
3. WP-18A executor integration is implemented; run WP-18D adversarial tests and the documented Linux target-host acceptance harness before any production enablement.
4. Implement WP-18C process-tree and cleanup verification in parallel only where dependencies allow.
5. WP-18B Windows PSEC launcher integration is present; run the policy-creation probe and target-host adversarial acceptance before any VERIFIED status or Terminal enablement.
6. Run exact-head CI, security review and host acceptance before considering any template enablement.
7. Continue WP-19–WP-31 in dependency order and close with WP-31 final audit.

## 9. Current limitations

This inventory is source-driven but still IN_PROGRESS. It does not yet enumerate every atomic acceptance criterion for all 78 tool files and 86 test files. No total atomic task count is claimed until WP-00B/00C produce a traceable one-to-one register. No implementation completion, host acceptance or merge is claimed by this document.


## 2026-11-23 current-main inventory reconciliation

This is an append-only update. The 2026-11-14 baseline SHA 62d72bddd028399d0b96cd9c2f6e3b16a704b758 and its 289-tree-entry/265-blob counts remain historical and are not rewritten.

### Current baseline

- Canonical main SHA audited: eaa9ceb91088c39b90d9b11b3817dc793e40005a.
- Recursive tree response complete (truncated=false): 340 blob/file paths.
- 111 Python/PowerShell implementation paths under the audit's source-extension rule.
- 117 test-path files under the audit's path/name rule; not a test-case or collected-test count.
- 9 workflow files.
- 73 docs/checkpoints/root README files under the audit's counting rule.
- 21 current Code Navigator mappings; separate from the 22 declared Dashboard views listed in the older implementation status inventory.

### Refreshed WP register

| WP | 2026-11-23 state | Evidence boundary / next acceptance |
|---|---|---|
| WP-00A | PASS (path enumeration only) | Exact main recursive tree, 340 blobs, response not truncated |
| WP-00B | PARTIAL | Gateway/Proxy families, primary source boundaries and 21 Code Navigator mappings inspected; full API/handler/schema parity open |
| WP-00C | PARTIAL | 117 test-path inventory and ten high-risk suites sampled; full test collection/function/fixture/skip crosswalk open |
| WP-00D | PARTIAL / IN_PROGRESS | Master Command RQ-to-WP crosswalk and append-only document reconciliation started; atomic WP-01–17 acceptance breakdown remains |
| WP-18A | PARTIAL / IN PROGRESS | Linux bubblewrap implementation/host acceptance evidence remains separated; target-host acceptance required |
| WP-18B | IN PROGRESS / BLOCKED | PSEC capability probe and launcher work do not establish filesystem/network enforcement or LPAC; target Windows acceptance remains required |
| WP-18C | PARTIAL / IN PROGRESS | Cleanup/recovery code and hosted tests exist; independent Windows/user-host descendant and workspace cleanup evidence remains |
| WP-18D | PARTIAL / IN PROGRESS | Adversarial suites and host harnesses exist; target-user host runs remain UNKNOWN |
| WP-18E | IN PROGRESS | Exact-head CI and platform host evidence remain |
| WP-19 | UNKNOWN | Supported Windows host Dashboard → Proxy → Gateway → Runner E2E |
| WP-20–WP-30 | PARTIAL | Preserve each existing subsystem gap; revalidate against current source and exact-head tests |
| WP-31 | NOT STARTED | Full final repository audit/release gate not complete |

### Live PR handling notes

- PR #138 remains OPEN and mergeable=false; it is a 140-file fork PR targeting a WP-18B.1 feature branch and must not be merged wholesale.
- PR #144 is CLOSED/MERGED into the WP-18B.1 feature branch, not main.
- PRs #149, #150, #151 and #152 remain OPEN/DRAFT at the observed audit refresh; #152 has four unresolved protected-file persistence review findings.
- PR #153 is the current WP-00 audit delivery branch and remains Draft/HOLD pending exact-head CI and review.

The detailed PR head SHAs, workflow run/job IDs and the 24-RQ crosswalk are maintained in docs/DCP-LIVE-REPOSITORY-AUDIT-2026-11-23.md. Re-fetch all live state before changing any status; these append-only notes are scoped to the stated observation.


## 2026-11-25 current-main reconciliation — SHA 57589873583c706d4af9756709596fdba7c22de9

The historical 2026-11-14 inventory above remains tied to its original SHA and counts. The 2026-11-23 audit remains tied to `eaa9ceb91088c39b90d9b11b3817dc793e40005a`. Neither is relabelled as current.

Current recursive tree: 371 entries / 343 blobs. Current path counts: 101 `tools/`, 116 `tests/`, 73 `docs/`, 9 GitHub workflows. Exact main CI and open-PR head evidence are recorded in [DCP Live Repository Audit 2026-11-25](DCP-LIVE-REPOSITORY-AUDIT-2026-11-25.md).

WP-00A is PASS for path enumeration only. WP-00B/00C/00D remain PARTIAL; WP-00E is IN_PROGRESS. PR #150 contains useful unique audit artifacts but is based on a historical SHA and must be reconciled rather than merged wholesale. WP-06/#152, Dashboard/#151, PSEC/#149 and UB-00/#155 remain subject to their independently recorded gates.


## 2026-12-04 current-main WBS reconciliation

The earlier 22-WP grouping is not a complete atomic task count and is retained as historical grouping only. The active, issue-backed WBS is #230–#246:
- #231 source/API/Dashboard/test/workflow inventory;
- #232 identity contract integration; #233 tenant-scoped stores; #234 Gateway/Proxy authorization; #235 adversarial HTTP; #236 revocation/lease races;
- #237 Windows protected bootstrap host acceptance; #238 Windows PSEC host acceptance; #239 Runner authority; #240 OS isolation;
- #241 import/build/preview/test; #242 Dashboard mapping; #243 operations/DR/observability/capacity; #244 supply chain/release/signing; #245 cross-repository integration; #246 final audit.

See [DCP Master WBS and Dependency Graph](DCP-MASTER-WBS-DEPENDENCY-GRAPH.md). Task dependency references are recorded in each GitHub issue. No total atomic task count is claimed until #231 completes full source/API/test mapping.


## 2026-12-04 expanded issue register reconciliation

The earlier WP-19–WP-31 grouping is historical planning and is not the complete current atomic task register. The current parent is #230; the active issue-backed WBS includes #231–#246 and additional capability workstreams #248–#261.

Additional issue-backed scope:
- #248 OIDC issuer/audience-bound sessions.
- #249 Application Control Center lifecycle.
- #250 Adaptive reasoning/problem-solving workflow.
- #251 Runner discovery and authenticated host preflight UI.
- #252 Browser/accessibility/responsive/visual regression.
- #253 File Explorer, Code Editor and visual Git workspace.
- #254 Typed visual workflow builder.
- #255 Isolated test database/environment studio.
- #256 DCP self-test, safe upgrade and rollback.
- #257 Signed permission-scoped plugins/adapters.
- #258 Inert command-pack authoring.
- #259 API contract/performance/bounded load testing.
- #260 Collaboration scope decision (GO/DEFER required before implementation).
- #261 Multi-runner scheduling/provider readiness using local/mock paths only; cloud stays OFF.

Every item remains OPEN until its own source, tests, security audit, integration and acceptance evidence are recorded. Do not treat issue creation or roadmap text as implementation. Use the WBS dependency graph and each issue's body as the authoritative dependency/exit criteria.


## Current-main and automation checkpoint — 2026-12-04

Current main SHA: `a2213b3d6bb4ee23abe19040c7b00fddd3447127`; tree is complete with 379 files, 92 docs, 125 tests, 107 tools and 10 workflows. PR #267 merged a read-only dependency-aware issue queue. Its current artifact has 0 ready-labelled candidates and 35 untriaged open issues; this does not automate code changes. WP00-A #231 remains first in the execution sequence.


## Post-PR #268 current-main refresh — 2026-12-04

- Latest `main` SHA: `a9d5896aadb5650add72238f8befe89aff09c3ad`.
- Recursive tree remains complete: 408 entries = 379 files + 29 directories; 92 docs, 125 test files, 107 tools files and 10 workflows.
- Open register at this checkpoint: 35 issues and 39 PRs (re-fetch before decisions).
- PR #268 merged the Linux Bubblewrap process cleanup fix. The workload is configured as PID 1 in its isolated PID namespace, and the real forked-descendant timeout regression passes. PR checks passed all seven required contexts; Ubuntu host acceptance passed 5/5. This fixes the specific CI regression only; WP-18 #240 remains open for complete Linux/Windows/macOS isolation, crash/lease-loss cleanup and target-host evidence. Terminal templates remain disabled.
- Post-merge main runs on this exact SHA all passed: Validate Control Plane `47315459765`, Local-first Minimal Emulator `47315459691`, and Cross-platform Recovery Acceptance `47315460025`. Optional self-hosted Windows runner acceptance was SKIPPED.
- PR #269 merged main into the audit branch at `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`. PR #247 is now base `main@a9d5896aadb5650add72238f8befe89aff09c3ad`, head `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`; its fresh exact-head checks are running.
- PR #264 remains a stacked WP00-A traceability slice and its branch still requires merge-forward synchronization with the latest audit branch before acceptance.
- WP00-A #231 remains IN_PROGRESS. Do not start #232 until the complete source/API/Dashboard/test/workflow traceability and old-PR reconciliation satisfy #231.


## 2026-12-04 current-main reconciliation — exact SHA e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4

This checkpoint supersedes neither the 2026-11-14 nor 2026-12-04 earlier baselines recorded above. The preceding 2026-12-04 section at a9d5896 is now historical because main advanced.

- Recursive tree: 410 entries = 381 files + 29 directories; 94 docs, 125 tests, 107 tools and 10 workflow files; complete response (truncated=false).
- Open register at this observation: 35 Issues and 38 PRs before PR #272 was included in the open-PR snapshot; refresh counts before any subsequent action.
- Current WP00-A evidence: [live inventory](DCP-WP00A-LIVE-INVENTORY-2026-12-04.md) and [source/API/Dashboard/test traceability](DCP-WP00A-SOURCE-API-DASHBOARD-TRACEABILITY.md). Both are first-tranche evidence, not final acceptance.
- Current-main required workflows: Validate 47317755522, Local-first Emulator 47317755502, Recovery 47317755552 — all SUCCESS on the exact main SHA. Hosted CI does not substitute for target-host acceptance.
- PR #272 is Draft, based on this exact main SHA, and its three repository workflows passed on exact head 0773ca3a58eff40ca326f2aaea6c76edcfa020c4. Optional self-hosted Windows acceptance was SKIPPED. Do not merge this partial inventory as though #231 were complete.
- Work order remains dependency-driven: #231 before #232; #232 + #248 and #233 before #234; #235/#236 after authorization/store prerequisites; #237/#238/#239 before #240; #241–#245 and #248–#261 before final gate #246. Issue bodies and #230's graph are authoritative; this summary is navigational.
- #266 is a focused runtime test gap for the existing GET /v1/runners/{id} handler, not a missing handler. Its acceptance depends on #231 and #234.
- #231 still requires exact route/method authorization and ownership mapping, every Dashboard DOM action/API mapping, complete production-module/test/workflow trace, runtime collection/skip evidence, stale-doc reconciliation and all open PR exact-head/review/thread classification.


## 2026-12-05 current-main reconciliation

- 37 open Issues and 31 open PRs at main `7fce61318e62593371de888e08b5b676e17ee12a`.
- All 31 open PR heads show 7/7 required contexts passing, but 19 target stale main bases and 12 are stacked; no open PR targets the current main SHA. Do not merge until rebase, fresh exact-head CI and review gates pass.
- Five unresolved review threads remain on #188/#190. Seven PRs have dismissed reviews; twelve have no review submission.
- WP00-A remains a prerequisite for Worker Phase 1. See `DCP-WP00A-LIVE-INVENTORY-2026-12-05.md`.


## Current-main remaining-work checkpoint — 2026-12-07

- #231 WP00-A remains the active inventory gate; #232 is not started until #231 acceptance is complete.
- #233–#235 remain the owning work for tenant schema/store ownership, Gateway/Proxy enforcement and adversarial two-principal HTTP tests.
- #242 owns Dashboard route/handler/permission/evidence mapping. #288 owns live Play durable-plan acceptance. PR #289 owns the test-inventory inheritance/duplicate-definition correction.
- Do not duplicate or merge stale/stacked PRs; preserve all unrelated backlog.


## 2026-12-08 — Current-main remaining-work reconciliation (append-only)

**Baseline:** main@b908f35daec496a6ed40d80fffcce1a35bbcee17  
**Tree:** 442 entries / 413 files / 29 directories; 105 docs, 134 tests, 113 tools, 11 workflows, 6 Dashboard files, 7 schemas.  
**Open register:** 38 Issues / 29 PRs.

### Current dependency-first queue

1. #231 WP00-A — complete recursive tree, document ingestion, route/method and DOM/action traceability, test/workflow/skip reconciliation, stale docs and all-PR review/check classification. IN_PROGRESS.
2. #232 WSP-01 — identity/tenant contract integration. BLOCKED by #231.
3. #233 WSP-02 — tenant-scoped JobStore/ArtifactStore/InfrastructureStore and ownership migration. BLOCKED by #232.
4. #234 WSP-03 — Gateway/Local Auth Proxy owner predicate and audit integration. BLOCKED by #232/#233.
5. #235 WSP-04 — two-tenant adversarial HTTP denial/non-disclosure/no-side-effect tests. BLOCKED by #233/#234.
6. #236 WSP-05 — membership revocation, stream serialization, lease-generation fencing and concurrency races. BLOCKED by identity/store/Gateway prerequisites.
7. #237/#238 — Windows protected bootstrap and PSEC target-host acceptance; hosted SKIPPED is not target-host PASS.
8. #239/#251 — Runner enrollment, host preflight and explicit connection-mode acceptance; no live enrollment until approved.
9. #240 — cross-platform Terminal OS isolation/process cleanup; templates remain inert and execution disabled.
10. #241/#242/#252 — project import/build/preview/test, Dashboard route/action mapping, browser/accessibility/responsive evidence.
11. #243/#244/#245 — backup/restore/DR/SLO/capacity, supply-chain/SBOM/signing/release, Research OS/VCCC/Calendar integration boundaries.
12. #249/#250 and #253–#261 — application control, adaptive reasoning, developer experience, workflow, data, QA/performance, collaboration, extension and scaling capabilities; each retains its own prerequisites.
13. #246 — final integration/release audit only after applicable predecessor acceptance.

### Open PR disposition

- Current-main candidate PRs: #224 (4/4 green, no review), #282 (documentation inventory, exact-head CI pending), #289 (test inventory, later classifier fix pending exact-head CI), #290 (5/5 green, no review).
- #188 is now current-main based with OIDC v2/role/IPv6 fixes; 4/5 checks completed at last observation and two review threads remain open.
- ARPS #206–#209 is a stacked chain and 50 commits behind main; merge in dependency order only after reconciliation.
- WSP/OIDC #184–#196 and RCEP #199/#204 are stale/stacked; #190 has three unresolved security/schema review threads; #188 has two OIDC review threads.
- Historical docs/design packs #200/#214/#217/#225–#229/#275 are 120–127 commits behind; preserve as source material, ingest and classify before deciding superseded vs reusable.
- Full exact head/base, ahead/behind, review and workflow register is in DCP-WP00A-LIVE-INVENTORY-2026-12-08-MAIN-b908f35.md.

### Explicit non-acceptance

No issue is complete because it exists, has a document, has a green stale-head workflow or has a passing unit test alone. No native GitHub dependency edges are claimed unless verified. No direct main edits, force-push, branch protection bypass, production migration, secret change, cloud provisioning, deployment, Runner enrollment or Terminal execution.


## 2026-12-08 latest PR evidence delta

- #224 head 387d8fdbacad7ef4427d55f8fb06656e414d4e1f: 4/4 required workflows SUCCESS; ready for review; no review approval.
- #282 inventory branch: latest head is time-varying because this PR carries the snapshot; latest observed head a142d0a0d1747f51033948df2da2fc7c93328dcb, 60 ahead / 0 behind main, mergeable true; exact-head Recovery #47987391389 pending, Local-first #47987391380 queued, Validate #47987391395 in progress, CEEP #47987391407 in progress.
- #289 head a8dac28ed5984a50cd1d57cde6e9b239ae13ceab: 4/4 SUCCESS (Validate #47986395361, Local-first #47986395450, Recovery #47986395310, CEEP #47986395340); 1,258 static discoveries = 1,235 definitions + 23 inherited; 0 unresolved TestCase-like bases; 9 standard external bases; runtime 1,258 tests, 43 skipped, 0 failures; artifact #16135501602. No review approval.
- #290 head 051f04764184af5505c7c6b0d91f6550752bfe47: 5/5 SUCCESS (Recovery #47982365195, Local-first #47982365227, Validate #47982365148, CEEP #47982365151, Controller #47982365167); hourly monitor candidate; no review approval.
- #188 head 9900304f20c6ad46cf5f78038f93e58526487a21: 5/5 SUCCESS (CEEP #47985380913, Local-first #47985380665, Validate #47985380740, Recovery #47985380697, Controller #47985380677); both review threads resolved; prior review dismissed, fresh review requested, no approval.
- Main remains b908f35daec496a6ed40d80fffcce1a35bbcee17; its four post-merge push workflows #47886825066, #47886825110, #47886825109, #47886825189 SUCCESS.
- No PR is merged solely on CI; all candidates without current independent approval remain open.
