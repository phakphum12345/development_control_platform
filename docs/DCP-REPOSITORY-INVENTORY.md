# DCP Repository Inventory

**Snapshot:** `main@0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`  
**Date:** 2026-11-30  
**Method:** Git tree API recursive snapshot; `truncated=false`.

## Source tree counts

| Area | Count |
|---|---:|
| Tree entries (files + directories) | 388 |
| Files | 359 |
| `docs/` files | 85 |
| `tests/` files | 118 |
| `tools/` files | 102 |
| `.github/workflows/` files | 9 |
| `dashboard/` files | 5 |
| Root-level files | 23 |
| `tests/test_*` paths | 115 |

The test path count is a filename inventory, not a runtime collection count. The WP-00C AST inventory artifact for the merged WP-00B/C + WP-01 + WP-02 candidate reported 112 Python modules, 1,057 source test definitions, 106 lifecycle hooks, 27 skip decorators and 26 runtime skip call sites. Those source declarations must not be conflated with executed tests.

## Workflow inventory

- `.github/workflows/validate-control-plane.yml`
- `.github/workflows/local-first-emulator.yml`
- `.github/workflows/cross-platform-recovery.yml`
- `.github/workflows/package-release.yml`
- `.github/workflows/windows-psec-host-acceptance.yml`
- `.github/workflows/cloud-gateway-live-smoke.yml`
- `.github/workflows/macos-cloud-runner.yml`
- `.github/workflows/static.yml`
- `.github/workflows/deploy-pages.yml`

The first four are part of the core PR acceptance path; PSEC host acceptance is an additional capability probe and is not interchangeable with target-host acceptance.

## Current pull request register

- **Merged:** PR #167 — WP-00B/C, WP-01 and WP-02.
- **Merged:** PR #170 — Unified Backend architecture record and UB-00 audit reconciliation.
- **Open / Draft:** PR #172 — WP-06 protected Runner/Gateway bootstrap, blocked by issue #165.
- **Open / Draft:** PR #173 — PSEC trusted Windows runtime, target-host acceptance tracked by issue #166.
- **Open / Draft:** PR #175 — this current-main repository inventory and traceability refresh.
- Historical source PRs were closed after their work was consolidated or replaced; do not merge those stale branches.

## Current issue register

- #165 — prove handle-relative Windows protection against reparse/path races.
- #166 — obtain supported Windows target-host PSEC acceptance evidence.
- #171 — refresh repository inventory, implementation status and traceability (this document set).
- #174 — implement all-account tenancy and cross-tenant isolation.

## Main protection

The active repository ruleset is `protect-main-required-ci`, targeting `main`, with bypass disabled. It requires these exact status contexts:

1. `validate`
2. `Linux Minimal Emulator (Gateway + health + safe defaults)`
3. `Windows dynamic-port launcher integration`
4. `Windows 11 local Auth Proxy + Gateway end-to-end`

Cross-platform Recovery Acceptance is also a project acceptance gate even though it is not one of the four listed required contexts. Never infer that protection is disabled solely from the legacy branch-protection endpoint's `enabled` field; inspect the active ruleset.

## Published surface

GitHub Pages deployment succeeded for the static `dashboard/` directory at:

`https://phakphum12345.github.io/development_control_platform/`

This is a static Dashboard publication only. It does not deploy the Gateway, Runner, cloud control plane or domain databases.


## 2026-12-04 exact-main inventory refresh

The earlier inventory snapshot at `0cf72f...` is historical. Current audited main is `b805b4acad967116d124ed0b8b4ef49e451c4d6a`; recursive tree API returned `truncated=false`: 376 files and 29 directories, including 92 docs, 124 test files, 106 tool files and 9 workflows. These are path counts, not runtime test counts.

Current open PRs include #218–#229, plus older candidates #211, #214 and #217. Current work-tracking parent is #230 with tasks #231–#246. Existing issues #174 and #166 remain open; #165 was reopened because its target-host acceptance text was unresolved. See the [2026-12-04 current-main audit](DCP-CURRENT-MAIN-AUDIT-2026-12-04.md) for exact PR heads, checks, base relationships and WBS mapping.
