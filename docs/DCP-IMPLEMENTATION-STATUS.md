# DCP Implementation Status

**Baseline:** `main@0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`  
**Date:** 2026-11-30

## Status summary

| Work package / capability | Status | Evidence boundary |
|---|---|---|
| WP-00B Dashboard Code Navigator | Implemented mapping slice | 23/23 navigation views mapped; broader event/service trace remains separate. |
| WP-00C source test inventory | Implemented source-inventory slice | AST inventory tool and artifact exist; not proof of runtime collection or full requirements mapping. |
| WP-01 strict HTTP JSON | Implemented parser-hardening slice | Duplicate keys, non-finite values, invalid UTF-8, framing ambiguity, truncation and login key-set tests merged. Full route/method/query/body/role authorization matrix remains separate. |
| WP-02 checkpoint integrity | Implemented replay-integrity slice | Digest and bounds verified before decoding/replay; corrupt or modified checkpoints fail closed. Not whole-database backup/restore or filesystem crash durability. |
| WP-06 protected bootstrap | Candidate / HOLD | Journaled pair transaction and regression suite in PR #172; Windows handle-relative reparse/path-race proof remains open (#165). |
| WP-PSEC trusted runtime | Candidate / BLOCKED | PR #173; hosted API probe lacks `processmodel.dll` and required capabilities. Target-host acceptance remains open (#166). |
| Unified Backend architecture | Design record merged | PR #170 documents all-account/least-privilege and domain separation; it does not implement tenancy. |
| UB-02 multi-account tenancy | Not implemented / tracked | Runtime ownership, membership, isolation and negative acceptance tracked by #174. |
| Static Dashboard publication | Published | GitHub Pages deploy succeeded for `dashboard/` only; backend services are not deployed. |

## Verified merged baseline

PR #167 merged at `148c8311c57532f4338a9371fc6105f70c4e063f` and post-merge checks passed:
- Validate Control Plane: 1,078 tests, 0 failures.
- Local-first Minimal Emulator: Linux and Windows hosted jobs passed.
- Cross-platform Recovery: Ubuntu and Windows hosted jobs passed.
- Windows dynamic-port launcher integration passed.
- Pages deployment succeeded for the static dashboard.

PR #170 merged documentation-only at `0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`; its exact-head Validate, Local-first and Recovery workflows passed.

## Safety gates

- Do not merge WP-06 as security-complete until issue #165 is closed with adversarial Windows NTFS evidence.
- Do not enable Terminal or production VERIFIED until issue #166 has genuine PSEC target-host PASS evidence.
- Do not claim multi-account readiness until issue #174's tenant/principal negative matrix passes.
- Do not claim the backend is deployed based on GitHub Pages publication.
