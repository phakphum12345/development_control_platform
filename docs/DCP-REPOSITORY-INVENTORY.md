# DCP Repository Inventory — 2026-11-30 Baseline

> Historical baseline snapshot: this document is pinned to `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051` as inspected on 2026-11-30. Current main subsequently advanced to `249560f1b8a63c1c7f50609149898453afe43eb5` with the RCEP planning merge; this snapshot is not a claim about the latest main state.


**Exact baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Captured:** 2026-11-30 Asia/Bangkok  
**Method:** GitHub Git Trees API, recursive; `truncated=false`.  
**Full audit:** [DCP Repository-wide Audit 2026-11-30](DCP-REPOSITORY-AUDIT-2026-11-30.md).

## 1. Recursive tree counts

| Area | Count |
|---|---:|
| Tree entries | 400 |
| Blob/files | 371 |
| Directory/tree entries | 29 |
| `docs/` files | 91 |
| `tools/` files | 105 |
| `tests/` files | 121 |
| `.github/workflows/` files | 9 |
| `dashboard/` files | 5 |
| `schemas/` files | 3 |
| `scripts/` files | 2 |
| `checkpoints/` files | 2 |
| Root-level files | 23 |

The 121 test paths comprise 117 Python, 3 PowerShell and 1 JavaScript file. File counts are not collected or executed test counts.

## 2. Dashboard inventory

Source: `dashboard/index.html`. 23 navigation views:
`home`, `account`, `project-import`, `terminal-studio`, `code-navigator`, `cloud-runners`, `infrastructure`, `dev-tools`, `ui-routes`, `ui-simulator`, `route-colors`, `github-api`, `repo-selector`, `repo`, `pr`, `user`, `workspace`, `evidence`, `gates`, `checkpoint`, `document-generator`, `audit`, `contact`.

A source scan counted 152 static `<button>` elements. This is markup count only, not proof of 152 complete backend actions. UI Route Manager and UI Simulator are not the production Visual App Studio.

## 3. Source subsystem inventory

- `tools/cloud_gateway/`: 50 files.
- `tools/local_runner_agent/`: 26 files.
- `tools/cloud_runner/`: 3 files.
- `tools/runner_agent/`: 3 files.
- `tools/runner_backend/`: 4 files.
- `tools/document_workflow/`: 3 files.
- `tools/mcp_engine/`: 3 files.
- `tools/local_image_lab/`: 2 files.
- Additional top-level modules: architecture planner, DCP/project intelligence, environment readiness, HTTP JSON hardening, Local Auth Proxy, Local Runner manager, protected bootstrap transaction, reset-owner-password and universal Runner factory.

## 4. Workflow inventory

1. `.github/workflows/validate-control-plane.yml`
2. `.github/workflows/local-first-emulator.yml`
3. `.github/workflows/cross-platform-recovery.yml`
4. `.github/workflows/package-release.yml`
5. `.github/workflows/windows-psec-host-acceptance.yml`
6. `.github/workflows/cloud-gateway-live-smoke.yml`
7. `.github/workflows/macos-cloud-runner.yml`
8. `.github/workflows/static.yml`
9. `.github/workflows/deploy-pages.yml`

## 5. Current issue register

- #165 — WP-06 path/reparse race. Issue remains open, but merged PR #179 provides bounded exact-head Windows NTFS acceptance PASS; issue record requires reconciliation.
- #166 — PSEC target-host acceptance. OPEN / BLOCKED.
- #171 — WP-00 inventory/traceability. CLOSED by merged PR #175; its baseline predates PR #179 and this audit refresh.
- #174 — UB-02 all-account tenancy and cross-tenant isolation. OPEN; runtime acceptance not complete.

## 6. Current pull-request register

- #172 — WP-06 bootstrap rebase, OPEN / DRAFT; based on older main and mergeable=false; reconcile against merged #179.
- #173 — PSEC trusted runtime, OPEN / DRAFT; exact-head hosted CI passed but target-host acceptance #166 remains.
- #180 — Application Control Center plan, OPEN / DRAFT; documentation only.
- #181 — Application Control typed schema/tests, OPEN / DRAFT; no runtime handlers/agent/UI.

Merged recent work:
- #175 merged as `c5e5a8faa3e1a449c83e0be0197d3206a1a7d959`.
- #179 merged as audited main `911ce6147e7c08a6e782bbb85ee8a90e91a99051`.

## 7. Main protection and exact-head evidence

Active ruleset: `protect-main-required-ci`, ID `27894637`, targets `refs/heads/main`, strict required checks, no bypass actors, deletion/non-fast-forward protection.

Required contexts:
- `validate`
- `Linux Minimal Emulator (Gateway + health + safe defaults)`
- `Windows dynamic-port launcher integration`
- `Windows 11 local Auth Proxy + Gateway end-to-end`

Audited main runs:
- Validate: [46440709425](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709425).
- Local-first Emulator: [46440709322](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709322).
- Cross-platform Recovery: [46440709469](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709469).
- PSEC hosted availability probe: [46440709358](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709358), workflow success is not target-host acceptance.

The four required contexts passed on the exact audited main SHA. The optional Windows Runner acceptance job was SKIPPED and is not PASS. The PSEC probe is informational and the underlying capability remains BLOCKED.

## 8. Published surface

GitHub Pages publishes static `dashboard/` assets only. It does not deploy Gateway, Local Auth Proxy, Runner services, cloud control plane or application domain databases.

## 9. Freshness rule

Do not reuse 2026-11-25 counts (388 entries / 359 files) or older historical counts as current. Rebuild the recursive tree and refresh PR/issue/run status from the exact current main SHA before every new audit or merge decision.
