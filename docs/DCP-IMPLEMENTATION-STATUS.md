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


## Post-PR #268 current-main refresh — 2026-12-04

- Latest `main` SHA: `a9d5896aadb5650add72238f8befe89aff09c3ad`.
- Recursive tree remains complete: 408 entries = 379 files + 29 directories; 92 docs, 125 test files, 107 tools files and 10 workflows.
- Open register at this checkpoint: 35 issues and 39 PRs (re-fetch before decisions).
- PR #268 merged the Linux Bubblewrap process cleanup fix. The workload is configured as PID 1 in its isolated PID namespace, and the real forked-descendant timeout regression passes. PR checks passed all seven required contexts; Ubuntu host acceptance passed 5/5. This fixes the specific CI regression only; WP-18 #240 remains open for complete Linux/Windows/macOS isolation, crash/lease-loss cleanup and target-host evidence. Terminal templates remain disabled.
- Post-merge main runs on this exact SHA all passed: Validate Control Plane `47315459765`, Local-first Minimal Emulator `47315459691`, and Cross-platform Recovery Acceptance `47315460025`. Optional self-hosted Windows runner acceptance was SKIPPED.
- PR #269 merged main into the audit branch at `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`. PR #247 is now base `main@a9d5896aadb5650add72238f8befe89aff09c3ad`, head `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`; its fresh exact-head checks are running.
- PR #264 remains a stacked WP00-A traceability slice and its branch still requires merge-forward synchronization with the latest audit branch before acceptance.
- WP00-A #231 remains IN_PROGRESS. Do not start #232 until the complete source/API/Dashboard/test/workflow traceability and old-PR reconciliation satisfy #231.


## 2026-12-08 — Current-main status refresh (append-only)

**Current baseline:** main@b908f35daec496a6ed40d80fffcce1a35bbcee17  
**Recursive tree:** 442 entries, 413 files, 29 directories, complete (not truncated).  
**Area counts:** 105 docs, 134 test files, 113 tools files, 11 workflows, 6 Dashboard files, 7 schemas.  
**Live register:** 38 open Issues, 29 open PRs at observation time.

### Verified implementation boundaries

- WSP-01A identity contract (#218), WSP-01B SQLite migration foundation (#219), WSP-01C Identity Resolver (#222) and WSP-01C.5 Tenant Authorization primitives (#223) are merged.
- #223 adds tenant authorization primitives but does not integrate them into Gateway routes or prove cross-tenant runtime isolation.
- #224 WSP-01D resource ownership inventory is ready for review, 4/4 exact-head required workflows SUCCESS; no review approval.
- #282 WP00-A live inventory, route/method and Dashboard action inventory is a documentation evidence PR; current head changes during its own updates and exact-head CI must be refreshed before acceptance.
- #289 test inventory now resolves local C3 MRO and inherited mixin methods. On prior head e5fd508e2f04eddd1ca088f0c31e20250d043ab7, static discovery 1,258 matched 1,258 runtime tests (43 skipped, 0 failures); a false-positive unittest.TestCase base classification was corrected on later head a8dac28ed5984a50cd1d57cde6e9b239ae13ceab, whose CI is pending.
- #290 hourly read-only repository monitor is configured at 0 * * * * and all five workflows passed on head 051f04764184af5505c7c6b0d91f6550752bfe47. It does not implement, commit, approve or merge tasks; hourly schedule is not active on main until review and merge.
- #188 OIDC v2 assertion candidate is reconciled to main; Owner/Operator Cloud Runner read checks, IPv6 bind rejection and test-only legacy mode are included. Four workflows passed and Validate remained in progress at last observation; two review threads remain unresolved.

### Current open implementation gaps

- WP00-A #231 remains IN_PROGRESS; #232 is blocked until #231 acceptance.
- JobStore, ArtifactStore and Infrastructure resources still expose global ID/list paths without canonical tenant ownership in inspected schema/calls. #233–#236 remain blocked/dependency-gated.
- GET/DELETE /v1/runners/{id} handlers exist; runtime HTTP GET/DELETE test coverage is incomplete (#266).
- Dashboard static inventory records 24 views and 173 event bindings across surfaces, but complete dynamic DOM action → handler → API → authorization → owner predicate → store → audit → test coverage and browser evidence remain open (#231/#242/#252).
- Windows protected bootstrap and PSEC target-host acceptance remain open (#237/#238); hosted SKIPPED is not target-host PASS.
- Terminal OS isolation and process cleanup remain open (#240); Terminal execution stays disabled.
- Cloud provisioning, production deployment, secret rotation and live Runner enrollment remain disabled absent explicit approvals and acceptance.

### Current-main verification boundary

Post-merge push workflows on main SHA b908f35daec496a6ed40d80fffcce1a35bbcee17 all completed SUCCESS: #47886825066, #47886825110, #47886825109 and #47886825189. No target-host acceptance is implied.

This status is a current-main snapshot, not a release-readiness or full-project completion claim.


## 2026-12-08 latest PR evidence delta

- #224 head 387d8fdbacad7ef4427d55f8fb06656e414d4e1f: 4/4 required workflows SUCCESS; ready for review; no review approval.
- #282 inventory branch: latest head is time-varying because this PR carries the snapshot; latest observed head a142d0a0d1747f51033948df2da2fc7c93328dcb, 60 ahead / 0 behind main, mergeable true; exact-head Recovery #47987391389 pending, Local-first #47987391380 queued, Validate #47987391395 in progress, CEEP #47987391407 in progress.
- #289 head a8dac28ed5984a50cd1d57cde6e9b239ae13ceab: 4/4 SUCCESS (Validate #47986395361, Local-first #47986395450, Recovery #47986395310, CEEP #47986395340); 1,258 static discoveries = 1,235 definitions + 23 inherited; 0 unresolved TestCase-like bases; 9 standard external bases; runtime 1,258 tests, 43 skipped, 0 failures; artifact #16135501602. No review approval.
- #290 head 051f04764184af5505c7c6b0d91f6550752bfe47: 5/5 SUCCESS (Recovery #47982365195, Local-first #47982365227, Validate #47982365148, CEEP #47982365151, Controller #47982365167); hourly monitor candidate; no review approval.
- #188 head 9900304f20c6ad46cf5f78038f93e58526487a21: 5/5 SUCCESS (CEEP #47985380913, Local-first #47985380665, Validate #47985380740, Recovery #47985380697, Controller #47985380677); both review threads resolved; prior review dismissed, fresh review requested, no approval.
- Main remains b908f35daec496a6ed40d80fffcce1a35bbcee17; its four post-merge push workflows #47886825066, #47886825110, #47886825109, #47886825189 SUCCESS.
- No PR is merged solely on CI; all candidates without current independent approval remain open.


---

## Current-main delivery checkpoint — 2026-12-19

This append-only checkpoint supersedes older time-bounded register counts above for the date of this observation. Historical audit records are retained unchanged.

### Repository baseline

- Repository: `phakphum12345/development_control_platform`.
- Current main at checkpoint start: `cfda97f413deab9309460e801d462f8403fa078e`.
- Recursive Git tree: 600 entries, not truncated.
- Live GitHub issue search: 42 open Issues.
- Live GitHub PR search at checkpoint: #217, #364 and #365 open. Superseded stacked candidates #346, #361 and #363 are closed; #360 was previously closed as superseded. Closed does not mean merged.

### Merged and verified slices

- PR #359 — Infrastructure lifecycle actor/capability audit — merged at `7de0fdd1b7bc102202d195c066bd0ba6cfc0fef2`. The merge was followed by current-main verification; all four workflows on that main checkpoint completed SUCCESS.
- PR #362 — Infrastructure gate and Terminal Template write audit — exact head `789044472d9d01a939e2b473d6fe03b296101500`; all five exact-head workflows completed SUCCESS; no review submissions or unresolved review threads were returned. Merged at `cfda97f413deab9309460e801d462f8403fa078e`.
- Post-merge workflows on `cfda97f413deab9309460e801d462f8403fa078e` were started as runs #50372596932 (Cross-platform Recovery), #50372597096 (Validate Control Plane), #50372596836 (DCP CEEP Continuous Audit) and #50372596846 (Local-first Minimal Emulator). At the time of this checkpoint these runs were IN_PROGRESS; do not record post-merge PASS until each completes successfully.

### Open implementation candidates

- PR #365 — Runner registry and Cloud Runner write audit — clean branch based directly on `cfda97f413deab9309460e801d462f8403fa078e`, two files changed, two commits ahead and zero behind main at creation. Exact head: `11ecacb7dece90268693c506465f4b7680b5a3d4`. Exact-head workflows were queued/in progress at this checkpoint; no CI pass or merge is claimed. Cloud provisioning remains disabled; tests use fake service/provider calls only.
- PR #364 — Worker Phase 1 bounded lifecycle — clean nine-file current-main branch created from `7de0fdd1b7bc102202d195c066bd0ba6cfc0fef2`, replacing stale-base PR #346. Exact head: `ea90f425698be404237759e29ea6e7260e122112`. Its five exact-head workflows were still running at this checkpoint. After PR #362 advanced main to `cfda97f...`, this branch became one commit behind and must be reconciled to current main before merge. The Issue #327-specific independent security review remains required; reviewer `phakphumwiri-boop` was requested on PR #364. No approval has been received yet.
- PR #217 — Windows PSEC trusted runtime — remains Draft/HOLD. Its head `94a185abae3cb67f7205c4da56a566c82d6f6d69` is 13 commits ahead and 13 behind current main at the time of comparison. Hosted workflow success, including the Windows PSEC API availability probe, is not supported Windows target-host acceptance. Do not merge or enable Terminal execution until the PSEC-specific target-host artifact passes.

### Workstream boundaries and next dependencies

- Issue #234 remains WSP-03 Gateway/Local Auth Proxy authorization coverage; Issue #239 is the separate RCEP Runner enrollment/execution-authority workstream. Keep the GitHub issue numbers and titles authoritative; do not conflate the two.
- #359 and #362 are bounded WSP-03 audit slices, not completion of all protected Gateway routes, tenant ownership, or #234. PR #365 continues the Runner/Cloud Runner audit slice.
- #232/#233/#248 identity and tenant-scoped storage prerequisites, #235 adversarial cross-tenant HTTP tests, and #236 revocation/lease-fencing concurrency acceptance remain separate gates. Audit-event coverage alone does not prove resource ownership or cross-tenant isolation.
- #327 remains open until its bounded lifecycle PR has exact-head CI, independent security review, resolved actionable threads, and disabled-ingress/no-authority evidence.
- #330/#332 collector trust lifecycle remains gated by canonical identity, protected route authorization, operations/recovery and external-client dependencies; the in-memory trust anchor and process-local replay cache are foundation-only.
- WP-PSEC #166/#238 and WP-06 #165/#237 still require their own target-host evidence. Hosted or skipped jobs are not substitutes.

### Safety and status semantics

- No direct main edits, force-push, branch-protection bypass, production database migration, production secret provisioning, paid cloud provisioning/deployment, live Runner enrollment, host memory changes, or Terminal execution were performed in this checkpoint.
- Cloud provisioning remains OFF and Terminal templates/execution remain disabled until their dedicated platform isolation and host acceptance gates pass.
- PASS, FAIL, SKIPPED, UNKNOWN and IN_PROGRESS remain distinct. A green hosted CI workflow is not target-host acceptance.



### Follow-up correction — 2026-12-19, subsequent PR reconciliation

- PR #364 was also superseded after main advanced to the #362 merge commit. Its full nine-file content was carried into clean PR #367, based directly on `cfda97f413deab9309460e801d462f8403fa078e`, one commit ahead and zero behind main. New exact-head CI is queued/running; the Issue #327-specific independent reviewer was requested on #367.
- PR #365 remains the clean main-based continuation for Runner/Cloud Runner authorization audit; exact-head CI is still running.
- The open documentation checkpoint is PR #366 itself. No PR #364 or #363 should be treated as active candidates.


### Final delivery-note consolidation — 2026-12-19

- The docs-only PR #366 had no workflow runs because its changed path did not trigger the repository's required CI; GitHub rejected merge because 7 of 7 required status checks were expected. No rule was bypassed.
- To preserve the status update while allowing normal required CI, this checkpoint is being consolidated into the current-main WSP-03 implementation PR #365. PR #366 will be closed as superseded only after the document blob is present in #365.
- Worker Phase 1 stale-base PR #364 is superseded by clean current-main PR #367. PR #367 contains all nine intended files, is one commit ahead/zero behind main, and has a fresh exact-head CI run queued. The Issue #327 security reviewer remains requested; no approval has been received yet.


### Acceptance closure — Issue #266 — 2026-12-19

- Issue #266's originally missing GET runtime tests are present in `tests/test_cloud_gateway.py::HTTPTests` on main: unauthenticated denial, existing-runner success, exact response allowlist/redaction, unknown ID, malformed extra path segment, and no lifecycle mutation on GET.
- Current-main validation evidence: post-merge `Validate Control Plane` run `50372597096` completed SUCCESS on `cfda97f413deab9309460e801d462f8403fa078e`; all four post-merge workflows for that commit completed SUCCESS.
- The historical 2026-12-04 source finding and 2026-12-08 route inventory snapshot are preserved; the route inventory now carries an append-only current-main correction.
- Issue #266 is ready to close as its stated runtime test acceptance is met. This is not acceptance of all Runner lifecycle methods or tenant-scoped RCEP authority.


### WSP-03 follow-up — tenant job-submission audit and remaining grant blocker (2026-12-19)

**Historical checkpoint only — superseded by PR #369 (grant foundation) and PR #371 (Gateway/job-submission integration), both merged to main on 2026-12-18.** The following paragraphs record the state before those merges; use the later `Current-main reconciliation` section below for current status.

- PR #365 now adds durable OIDC `jobs.submit` allow/deny decisions for `POST /api/jobs`, with the decision appended before `JobStore.create`. Denials include insufficient tenant capability, unsupported source, repository-authorizer failure/denial and immutable-commit verification failure. If audit persistence fails, the route returns 503 before the JobStore write.
- Tests added for audit-before-create allow, repository-scope denial/no-write, and audit-outage/no-write.
- This closes the missing audit-event slice, not the tenant repository authorization implementation. A fresh current-main code search shows `tenant_repository_authorizer` exists only at the fail-closed route injection point and in test fixtures; `server.main` does not assign a production callback. Thus OIDC `POST /api/jobs` currently remains fail-closed with 503 when no authoritative tenant repository resolver is injected.
- Next #234 implementation must deliver an explicit canonical tenant→repository grant store and grant/revoke lifecycle, re-resolve membership and grant at request time, serialize revocation with submission, and preserve the separate GitHub App installation/platform allowlist. Do not infer tenant grants from installation visibility.
- The production callback must remain absent/fail-closed until that authority and migration path pass their dedicated tests. No identity DB migration or production data change is part of this PR.


### Current-main reconciliation — 2026-12-19, main@77019b058d27f44cc849a9e7573b5190f451c675

- PR #362 and PR #365 are merged WSP-03 authorization-audit slices. PR #369 merged the canonical tenant repository grant store, explicit schema extension migration, tenant-admin-only `repositories.manage`, audited grant/revoke lifecycle and bounded submission reservations.
- PR #371 merged production Gateway composition, tenant-admin grant/list/revoke routes and OIDC `POST /api/jobs` binding to current GitHub App repository identity plus the tenant `jobs.submit` grant. Startup remains fail-closed when the explicit grant migration is absent; no startup migration, production DB mutation, live grant creation or secret change was performed.
- PR #371 post-merge `Cross-platform Recovery Acceptance`, `Local-first Minimal Emulator` and `DCP CEEP Continuous Audit` are SUCCESS; `Validate Control Plane` is IN_PROGRESS at the latest observation. Final post-merge status is therefore IN_PROGRESS, not yet PASS.
- PR #372 (VRAM capability-evidence mutation detection) is merged; all four post-merge workflows completed SUCCESS. Issue #330 remains open for the broader trusted-evidence provenance/anti-forgery work and downstream collector acceptance.
- PR #373 adds tenant-scoped OIDC `GET /api/jobs/{job_id}/events`; exact-head required CI is still running. Its acceptance is limited to this route and does not close #234, #235 or #236.
- Worker Phase 1 bounded lifecycle work is on clean PR #374, based directly on this main SHA, with all nine intended files preserved. Exact-head CI is running. The independent security review required specifically by #327 has been requested from `phakphumwiri-boop` and remains outstanding; Phase 1 stays dry-run and disabled by default.
- PR #217 remains Draft/HOLD. Hosted API probe success does not replace PSEC-specific Windows target-host evidence; no Terminal templates or execution are enabled.
- Open gates remain #234–#236, #239–#241, #243–#246, #250–#252, #298–#304, #315, #327, #330–#343 and the additional product backlog. The dependency graph, not PR count, defines completion.


### Post-merge verification correction — PR #371 — 2026-12-19

The earlier observation above recorded Validate Control Plane as IN_PROGRESS while the main push workflows were still running. The final post-merge result for main commit `77019b058d27f44cc849a9e7573b5190f451c675` is now:

- Validate Control Plane — SUCCESS (run `50387632996`).
- Cross-platform Recovery Acceptance — SUCCESS (run `50387633012`).
- Local-first Minimal Emulator — SUCCESS (run `50387633059`).
- DCP CEEP Continuous Audit — SUCCESS (run `50387633273`).

Thus PR #371 post-merge verification is PASS for the four main push workflows. This does not close #234/#235/#236/#239; broader route, adversarial and Runner execution acceptance remains outstanding.
