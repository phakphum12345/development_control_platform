# DCP Implementation Status

**Baseline:** main@249560f1b8a63c1c7f50609149898453afe43eb5  
**Date:** 2026-12-01  
**Method:** Current-main source inventory plus exact-head PR/CI reconciliation. This is not a production acceptance claim.

## Status summary

| Work package / capability | Status | Evidence boundary |
|---|---|---|
| WP-00 repository inventory | PARTIAL | Current tree: 372 files (92 docs, 121 tests, 105 tools, 9 workflows). Counts describe paths only; function-level requirements trace and host acceptance remain incomplete. |
| WP-01 HTTP / Proxy security | PARTIAL | Strict JSON and route hardening exist; full route/method/query/body/role matrix remains incomplete. |
| WP-02 checkpoint integrity | IMPLEMENTED (slice) | Digest/bounds and fail-closed replay tests exist; not whole-database backup/restore or all-filesystem crash durability. |
| WP-06 protected bootstrap | PARTIAL / HOLD | Handle-relative NTFS primitives merged in PR #179. Existing adversarial tests are extended by PR #210; exact target-host evidence is not aligned to the final merged/current-main SHA. Issue #165 remains OPEN. PR #172 is stale/conflicting and must not be merged. |
| WP-PSEC trusted runtime | BLOCKED | PR #173 exact-head standard CI passes, but hosted API probe reports state=BLOCKED because processmodel.dll and required filesystem/network features are unavailable. Target-host acceptance issue #166 remains OPEN. |
| Unified Backend / UB-02 tenancy | NOT IMPLEMENTED / IN PROGRESS | PR #192 schema, #202 identity resolver, and #195 policy primitives are building blocks. PR #203 is Draft and based on superseded #201; no Gateway routes or resource stores are tenant-scoped. Issue #174 remains OPEN. |
| Runner Auto-Connect / RCEP | PARTIAL | Protocol design merged in PR #197. PR #198 source mapping and #199 UI are open for review; #204 authenticated host preflight is Draft. No complete end-to-end runner connection/authority acceptance yet. |
| ARPS adaptive problem solving | PARTIAL / NOT INTEGRATED | PRs #205–#209 define design, Task Contract, diagnosis/strategies, evaluation and bounded experiments. PR #209 exact-head CI passes; none of these PRs is merged or integrated into the complete AI workflow. |
| Application Control Center | DESIGN / CONTRACT SLICES | PR #180 design and #181 typed contracts are open; no end-to-end runtime acceptance. |
| Dependency security | PARTIAL | Validate workflow runs pip-audit over declared requirements. SBOM and license-policy evidence are not present in the inspected workflow. |
| Static Dashboard publication | PUBLISHED (static only) | GitHub Pages publishes Dashboard assets; backend services, Gateway, Runner and production identity are not deployed by Pages. |

## Current PR evidence

- PR #209 ARPS-4 head f95c28dfb8c589b27b1189ccff30ae9284fedd88: Validate Control Plane and Local-first Minimal Emulator PASS; 1,143 tests, 38 skipped. Ready for Review.
- PR #210 WP-06 race-test head 210a0ce2929f881ac33cc4272d90d539807fd2fa: native Windows WP-06 job PASS, including read/write/rename/retained-parent substitution tests; full Validate job was still running at this status snapshot. Draft.
- PR #192 identity schema head 9d1cfc0f1ed74ca34e4057150e96adf66eb32ec4, #202 resolver head 4fe222bfeb1ba0b1c7fd6f5e4babf5f167e09730, and #196 OIDC session head e2f73e4b2838bb1b2b8b8a80ca9930272979d24a: CI re-running after OIDC subject boundary hardening.
- PR #195 policy primitives head c2ecb63616b07e5cc522c259bfff70e6430ac4cf: three standard workflows PASS.
- PR #198/#199 RCEP and #204 preflight: their recorded exact-head CI runs PASS; #204 remains Draft and host acceptance is separate.
- PR #173 PSEC standard CI PASS; hosted API probe result remains BLOCKED.
- PR #172 WP-06 integration branch is 17 commits ahead / 10 behind current main and GitHub reports mergeable_state=dirty; do not merge as-is.
- PR #203 tenant authorization is Draft and depends on closed/superseded #201; rebuild its service slice after #192, #202 and #195 are accepted.

## Open repository blockers

| Issue | Current disposition |
|---|---|
| #165 WP-06 handle-relative NTFS race proof | Implementation merged; current exact target-host evidence and expanded adversarial matrix still required. |
| #166 Windows PSEC target-host acceptance | Hosted probe is BLOCKED; supported target-host API/features and full isolation evidence required. |
| #174 all-account tenancy and cross-tenant isolation | Identity/policy building blocks exist on PR branches; Gateway/resource-store enforcement and full negative matrix are not implemented. |

## Repository snapshot

- Main SHA: 249560f1b8a63c1c7f50609149898453afe43eb5
- Open pull requests: 26
- Open issues: 3
- Tree blobs: 372 (docs 92; tests 121; tools 105; workflows 9)
- Superseded PRs closed during this reconciliation: #182, #193, #201. No PR was merged by this reconciliation.

## Safety gates

- Do not merge without exact-head required checks, independent review, resolved threads, scope/security audit and repository branch protection.
- Do not treat SKIPPED/UNKNOWN/BLOCKED as PASS.
- Do not enable Terminal, production VERIFIED, live OIDC, cloud provisioning, secrets changes, live ACL changes or deployment from these source/CI results.
- Preserve local Owner compatibility and domain database separation; unknown legacy resource ownership remains unassigned.


## 2026-12-02 execution update

**Source baseline remains:** `main@249560f1b8a63c1c7f50609149898453afe43eb5`. This is a PR/CI status refresh, not a production acceptance.

| Workstream | Current evidence | Remaining gate |
|---|---|---|
| WP-06 protected bootstrap | PR #210 exact-head Validate/native Windows/dynamic-port/Auth Proxy/Gateway/Linux emulator checks PASS; it is Ready for Review. PR #212 has the same focused checks PASS; Validate still IN_PROGRESS. PR #213 latest head has native WP-06 PASS while other checks are queued/in progress. | Windows runner acceptance is SKIPPED; issue #165 requires target-host evidence against current code. |
| WP-PSEC trusted runtime | PR #173 standard CI PASS; hosted API probe workflow completed but reports BLOCKED capability state. | Issue #166; supported Windows host must prove every required PSEC capability. Terminal remains disabled. |
| WSP / OIDC / tenancy | #192 identity schema, #202 resolver, #195 policy primitives, #196 issuer-bound sessions, #203 DB authorization remain open PR slices. | Independent review and ordered integration; #203 depends on #202. Gateway routes/resource stores are not yet tenant-scoped. |
| RCEP | #197 protocol merged; #198 source mapping and #199 UI open; #204 host preflight is Draft and based on #199. | Authenticated host lifecycle and explicit authority acceptance; connect remains distinct from write/execute. |
| ARPS | #205–#209 open; #206–#209 provide contract, diagnosis, evaluation and bounded experiment slices. | Dependency-ordered review/merge and ARPS-5 provenance plus ARPS-6 integration; not end-to-end integrated. |
| Application Control | #180 design and #181 typed contract slices open; their standard CI checks pass. | Runtime, persistence, agent and target-host acceptance do not exist in these slices. |

Repository snapshot: 29 open PRs and 3 open issues (#165, #166, #174). No merge occurred in this update. The active ruleset requires one independent approval, last-push approval, resolved review threads and seven required checks. SKIPPED runner acceptance is not PASS.
