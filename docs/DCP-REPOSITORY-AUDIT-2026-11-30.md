# DCP Repository-wide Audit — 2026-11-30

**Repository:** `phakphum12345/development_control_platform`  
**Default branch:** `main`  
**Exact baseline:** `911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Audit branch:** `docs/dcp-master-product-spec-20261130`  
**Protocol:** DCP-CEEP v1.0  
**Audit scope:** Git tree, Dashboard views/controls, source subsystem paths, current docs, issues, pull requests, active ruleset and exact-head Actions runs.  
**Conclusion:** BASELINE REFRESHED / PRODUCT ACCEPTANCE INCOMPLETE.

## 1. Exact baseline and tree

GitHub `refs/heads/main` resolves to `911ce6147e7c08a6e782bbb85ee8a90e91a99051`. Recursive Git tree returned `truncated=false`.

| Measure | Count |
|---|---:|
| Git tree entries | 400 |
| Blobs/files | 371 |
| Tree/directory entries | 29 |
| `docs/` files | 91 |
| `tools/` files | 105 |
| `tests/` files | 121 |
| `.github/workflows/` files | 9 |
| `dashboard/` files | 5 |
| `schemas/` files | 3 |
| `scripts/` files | 2 |
| `checkpoints/` files | 2 |
| Root-level files | 23 |

The 121 test paths comprise 117 Python files, 3 PowerShell files and 1 JavaScript module. These are file counts, not test-runner collection or execution counts.

### Workflow files
- `.github/workflows/validate-control-plane.yml`
- `.github/workflows/local-first-emulator.yml`
- `.github/workflows/cross-platform-recovery.yml`
- `.github/workflows/package-release.yml`
- `.github/workflows/windows-psec-host-acceptance.yml`
- `.github/workflows/cloud-gateway-live-smoke.yml`
- `.github/workflows/macos-cloud-runner.yml`
- `.github/workflows/static.yml`
- `.github/workflows/deploy-pages.yml`

### Source subsystem paths
- Gateway/control plane: `tools/cloud_gateway/` (50 files).
- Local Runner: `tools/local_runner_agent/` (26 files).
- Cloud Runner client: `tools/cloud_runner/` (3 files).
- Runner Agent: `tools/runner_agent/` (3 files).
- Runner Backend: `tools/runner_backend/` (4 files).
- Document Workflow: `tools/document_workflow/` (3 files).
- MCP Engine: `tools/mcp_engine/` (3 files).
- Local Image Lab: `tools/local_image_lab/` (2 files).
- Additional top-level modules include Auth Proxy, project intelligence, environment readiness, architecture planner, protected bootstrap, Windows protected state and Runner manager.

## 2. Dashboard inventory

Source: `dashboard/index.html`.

23 declared navigation views:
`home`, `account`, `project-import`, `terminal-studio`, `code-navigator`, `cloud-runners`, `infrastructure`, `dev-tools`, `ui-routes`, `ui-simulator`, `route-colors`, `github-api`, `repo-selector`, `repo`, `pr`, `user`, `workspace`, `evidence`, `gates`, `checkpoint`, `document-generator`, `audit`, `contact`.

A source scan counted 152 static `<button>` elements. This is a markup count only. It does not prove that 152 buttons invoke complete backend workflows. README and source inspection identify prototype, browser-local, read-only, metadata-only and approval-gated controls. UI Route Manager and UI Simulator are not the requested production Visual App Studio.

## 3. Current main exact-head workflow evidence

Main commit: `911ce6147e7c08a6e782bbb85ee8a90e91a99051`.

| Workflow / run | Job result | Evidence boundary |
|---|---|---|
| Validate Control Plane — [46440709425](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709425) | `validate` PASS; WP-06 native Windows handle-relative file operations PASS; Windows dynamic-port launcher integration PASS; optional Windows Runner acceptance SKIPPED | The skipped optional Runner job is not PASS |
| Local-first Minimal Emulator — [46440709322](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709322) | Linux Minimal Emulator PASS; Windows 11 local Auth Proxy + Gateway E2E PASS | Hosted CI acceptance |
| Cross-platform Recovery — [46440709469](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709469) | Ubuntu recovery PASS; Windows recovery PASS | Hosted CI acceptance |
| Windows PSEC API Availability Probe — [46440709358](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709358) | Workflow/job conclusion success | Job explicitly says hosted probe, not target acceptance; underlying capability remains BLOCKED |

The four required ruleset contexts are:
1. `validate`
2. `Linux Minimal Emulator (Gateway + health + safe defaults)`
3. `Windows dynamic-port launcher integration`
4. `Windows 11 local Auth Proxy + Gateway end-to-end`

All four are green on the audited main SHA. Cross-platform Recovery is an additional project acceptance gate.

## 4. Active repository ruleset

Ruleset `protect-main-required-ci` (ID `27894637`) is ACTIVE and targets `refs/heads/main`. It requires strict up-to-date status checks, prevents branch deletion and non-fast-forward updates, has no bypass actors, and permits merge/squash/rebase subject to the configured checks. Required approving review count is configured as zero; this does not waive the DCP-CEEP review, authority, provenance or safety gates. Do not bypass the ruleset.

## 5. Current issues

| Issue | State at audit | Correct interpretation |
|---|---|---|
| #165 WP-06 handle-relative Windows path/reparse race | OPEN issue record | Merged PR #179 provides bounded exact-head Windows NTFS acceptance PASS; issue body/comments are stale and should be reconciled. Do not overstate beyond the bounded evidence. |
| #166 PSEC target-host acceptance | OPEN / BLOCKED | GitHub-hosted probe success is not target-host acceptance; required native features remain unavailable on hosted probe. Terminal execution stays disabled. |
| #171 WP-00 inventory/traceability | CLOSED by PR #175 | PR #175's audit was based on 0cf72f1 and predates PR #179; current tree counts/status must be refreshed again. |
| #174 UB-02 all-account tenancy | OPEN | Architecture only; runtime tenant/principal isolation and negative acceptance are not complete. |

## 6. Current pull requests

| PR | Branch / head | State | Audit disposition |
|---|---|---|---|
| #172 WP-06 protected bootstrap rebase | `integration/wp06-protected-bootstrap-20261130-main0cf72` / `0fb45f8bca7f8d25057a5019d6695e40fe120cc3` | OPEN / DRAFT; base SHA 0cf72f1; mergeable=false | Stale integration candidate; reconcile against merged #179; do not merge as-is |
| #173 PSEC trusted runtime | `integration/wp-psec-trusted-runtime-20261130-main0cf72` / `6aad49d04f6d5ddc734687a34dce356cf16384bd` | OPEN / DRAFT | Exact-head hosted CI green; issue #166 target-host acceptance still blocks activation |
| #180 Application Control Center plan | `feature/application-control-foundation-20261130` / `4dba10de27e1062ae7a08bec658ec7b6953da245` | OPEN / DRAFT | Documentation-only plan; not runtime implementation |
| #181 Application Control typed contracts | `feature/appctrl-domain-contract-20261130` / `3665a75598f3e6626bb36aee14b58f481993ee94` | OPEN / DRAFT | JSON Schema + tests only; no API, persistence, agent or UI |

PRs #180 and #181 each have successful exact-head Validate, Local-first Emulator and Cross-platform Recovery workflow runs. Those green runs prove their checked documentation/schema/test changes pass CI; they do not prove Application Control runtime capability.

Recent merged work:
- PR #175 merged as `c5e5a8faa3e1a449c83e0be0197d3206a1a7d959` and closed Issue #171. Its audit snapshot at 0cf72f1 is now behind main.
- PR #179 merged as `911ce6147e7c08a6e782bbb85ee8a90e91a99051`; WP-06 native handle-relative operations and bounded Windows target-host acceptance evidence are included.

## 7. WP-06 bounded acceptance detail

PR #179 exact head `514dbf88c90beaa366d2e93bfb4d23e23d322a64` reports:
- Four required contexts PASS.
- 37 native Windows handle-relative tests PASS.
- Windows 11 ProfessionalEducation build 10.0.26300, Python 3.12.10, NTFS target-host harness exit 0.
- Functional synthetic transaction/readback, reparse-point negative, hardlink negative and cleanup checks PASS.
- Private evidence SHA-256: `A7129663ECB86CCF3210F7B9203D0B229DDD7BA953993548D6F97B224561D1CF`.

Boundaries explicitly recorded by PR #179:
- Windows Runner acceptance job was SKIPPED.
- AppContainer effective access was NOT_TESTED.
- This is a bounded test fixture, not proof of every attacker schedule or every power-loss scenario.
- No real credentials, production state, Terminal execution or cloud provisioning were enabled.

## 8. Product capability findings

- Existing Dashboard has 23 navigation views, but is not a complete Workspace/Project/Visual App Studio product.
- Project import, project intelligence, Runner, build, artifact, static preview, browser testing, Terminal catalog/review, infrastructure gates and documentation workflow foundations exist.
- Web build adapters cover bounded static/Vite/Next/Angular paths; dependency installation and package lifecycle scripts are not automatically run.
- Static Runtime Manager/Preview Proxy is not generic app runtime, SSR, HMR or WebSocket support.
- UI Simulator is a prototype and must not be counted as Visual App Studio.
- Application Control is currently a plan/schema candidate in PRs #180/#181; no runtime API/agent/app adoption/lifecycle UI is on main.
- Multi-account tenant enforcement is not complete (#174).
- Terminal remains blocked by PSEC target-host acceptance (#166).
- GitHub Pages deploys static Dashboard assets only, not the Gateway, Local Auth Proxy, Runner or application databases.

## 9. Documentation freshness gaps

The WP-00 document set merged in PR #175 records main `0cf72f116fe7deb23561ff6fd6b95e0be94a30b2` and counts 388 entries / 359 files. PR #179 subsequently advanced main to `911ce6147e7c08a6e782bbb85ee8a90e91a99051` and added files. Those inventory counts and open-PR registers must not be reused as current. This audit refreshes them from the exact main tree.

## 10. Safety and non-actions

This audit is read-only with respect to runtime behavior. It does not change credentials, secrets, account roles, tenant memberships, cloud resources, deployments, production settings, Runner/Terminal execution flags or branch protection. It does not merge or close any existing PR or issue. Product documents on this branch remain subject to review and exact-head CI.
