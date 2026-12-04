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


## 2026-12-04 exact-main reconciliation

The preceding status snapshot is historical and was based on `0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`. Current audited main is `b805b4acad967116d124ed0b8b4ef49e451c4d6a` (recursive tree complete; 376 files, 92 docs, 124 tests, 106 tools, 9 workflows).

- Main CI on this SHA: Validate run 47020447591 PASS; Local-first Emulator run 47020447845 PASS; Cross-platform Recovery run 47020447715 PASS.
- All-account tenancy remains NOT ACCEPTED on main. Identity/migration/resolver/authorization candidates #218/#219/#222/#223 and ownership inventory #224 are open PRs, not merged runtime proof.
- PR #222–#224 are stacked and must be refreshed after predecessors; #218/#219 latest exact-head checks were still pending/in progress at audit snapshot.
- Governance/design docs #225–#229 are Draft and not on main. They do not prove implementation or operational acceptance.
- Program WBS is #230; atomic tasks #231–#246. See [current audit](DCP-CURRENT-MAIN-AUDIT-2026-12-04.md) and [dependency graph](DCP-MASTER-WBS-DEPENDENCY-GRAPH.md).
- WP-06 target-host issue #165 has been reopened because its prior closed state conflicted with its own outstanding acceptance requirements. PSEC target-host issue #166 remains open.
- Keep Terminal execution disabled, cloud provisioning OFF and production database/credential changes unauthorized until their specific gates pass.


## Current-main checkpoint — 2026-12-04

Current main is `a2213b3d6bb4ee23abe19040c7b00fddd3447127`; recursive tree is complete (379 files, 92 docs, 125 tests, 107 tools, 10 workflows). PR #267's read-only DCP Automation Controller is merged. It reports 35 open issues, zero explicitly automation-ready candidates and 35 untriaged issues; it does not execute code or mutate repository state. WP00-A #231 remains IN_PROGRESS; #232 is next only after #231 acceptance. See the current-main audit and WBS for exact evidence and order.
