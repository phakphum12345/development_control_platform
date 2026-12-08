# WP00-A — Exact Current-Main Inventory Snapshot

**Repository:** `phakphum12345/development_control_platform`  
**Exact main SHA:** `b908f35daec496a6ed40d80fffcce1a35bbcee17`  
**Tree SHA:** `a9659d41a0e4849483faf3ded84a56424a61c406`  
**Captured:** 2026-12-08  
**State:** PARTIAL INVENTORY — this snapshot does not satisfy final Issue #231 acceptance.

## Repository tree

The recursive Git tree response was complete (`truncated=false`).

| Measure | Count |
|---|---:|
| Tree entries | 442 |
| Files / blobs | 413 |
| Directories | 29 |
| `docs/` files | 105 |
| `tests/` files | 134 |
| `tools/` files | 113 |
| `.github/workflows/` files | 11 |
| `dashboard/` files | 6 |
| `schemas/` files | 7 |

These are path counts only. They do not prove test collection, runtime execution, feature completeness, authorization, target-host acceptance, or release readiness.

## Open repository register

At this observation the repository had **39 open Issues** and **29 open PRs**. The PR title register is:

| PR | Title |
|---:|---|
| #290 | feat(automation): monitor open PRs and exact-head workflow checks |
| #289 | fix(audit): reconcile inherited unittest collection counts |
| #224 | docs(identity): add WSP-01D resource ownership inventory and tenant migration plan |
| #282 | docs(wp00a): refresh current-main inventory and PR reconciliation |
| #209 | feat(arps): add bounded experiments and anti-loop safeguards |
| #208 | feat(arps): add evidence-based strategy evaluation |
| #207 | feat(arps): add diagnosis and alternative strategy proposals |
| #206 | feat(arps): add versioned task contract and authority validation |
| #196 | WSP-01B: Bind OIDC sessions to verified issuer |
| #190 | docs(wsp): define identity persistence and safe migration gates |
| #187 | feat(wsp): add verified SQLite backup and restore rehearsal |
| #186 | docs(identity): define canonical tenant authority and trusted issuer context |
| #184 | docs(wsp): inventory Gateway stores and define tenancy migration gates |
| #188 | feat(auth): bind OIDC issuer and audience in trusted identity assertions |
| #185 | feat(wsp): add read-only persistence inventory diagnostic |
| #275 | docs(automation): define autonomous repository worker architecture |
| #214 | docs(architecture): define unified execution coordinator and repository delivery order |
| #195 | feat(wsp): add tenant-scoped authorization policy primitives |
| #192 | feat(wsp): add synthetic identity schema migrations and adversarial tests |
| #229 | docs(identity): define tenant migration, Gateway enforcement and acceptance |
| #228 | docs(ops): add release, recovery, observability and governance policies |
| #227 | docs(platform): specify runner, provider, API, service and artifact contracts |
| #226 | docs(security): define secrets, data lifecycle, worker trust and leases |
| #225 | docs(dcp): add master engineering and security governance baseline |
| #200 | docs(product): reconcile master specification on current main |
| #217 | integration(psec): reconcile trusted runtime with completed WP-06 |
| #181 | feat(application-control): define typed application control contracts |
| #204 | feat(runner): report authenticated read-only host preflight status |
| #199 | feat(runner): add fail-closed RCEP-1 status and mode selector |

Issue #231 remains the active WP00-A gate. #232 remains blocked until #231 acceptance; #233–#236 remain dependency-gated. The open Issue set must be reconciled against the master WBS and parent/child/dependency relationships before the gate can close.

## PR and CI evidence boundary

This file records a consistent main/tree baseline and the open-PR title register only. It does **not** substitute for the required per-PR exact head SHA, base SHA, compare status, draft/mergeability, exact-head workflow run IDs/conclusions, review submissions, review threads, or dependency classification. Those fields must be captured from live GitHub metadata and the hourly DCP monitor artifact after PR #290 is accepted and merged. Missing, skipped, stale, or unknown checks are not PASS.

## Current execution checkpoints

- PR #218 WSP-01A, #219 WSP-01B, #222 WSP-01C, and #223 WSP-01C.5 are merged; their implementation boundary is documented separately. #223 does not wire tenant authorization into Gateway routes.
- PR #224 WSP-01D is an inventory/design artifact only; it is not tenant-store or route enforcement.
- PR #289 provides test-inventory inheritance/duplicate-definition reconciliation, but awaits independent review and has an additional mixin-inheritance review finding.
- PR #290 adds a read-only hourly exact-head PR/Issue monitor; its final head and checks are pending review/CI.
- PR #282 contains useful dated source evidence but had diverged from this baseline and is being refreshed without force-push.

## Acceptance status

**WP00-A: IN_PROGRESS.** Remaining work includes complete route → handler → service → store → schema → test → workflow mapping; Dashboard view/DOM action → API → authorization → evidence mapping; test fixtures/skips/runtime reconciliation; stale-document classification and index reconciliation; all-open-PR exact-SHA/review/dependency classification; and atomic WBS completion for #249–#252. No production mutation, secrets, cloud provisioning, Runner enrollment, Terminal enablement, deployment, or target-host acceptance is implied by this snapshot.


## Complete open Issue register — 2026-12-08 observation

This register is an observation of the GitHub open-Issue search at the capture time (38 open Issues). It preserves duplicate/reopened work items as separate records; issue numbers and relationships must be reconciled against parent/dependency bodies before closing or superseding anything.

| Issue | Title | Workstream / disposition |
|---:|---|---|
| #231 | WP00-A — Refresh current-main inventory and source-to-test traceability | Active first acceptance gate; IN_PROGRESS |
| #266 | API contract parity: add runtime coverage for implemented GET /v1/runners/{id} | Test-only gap; handler already exists; blocked by #231/#234 |
| #174 | UB-02: implement all-account tenancy and cross-tenant isolation | Tenancy umbrella; reconcile with WSP-02 #233–#236 |
| #232 | WSP-01 — Identity and tenant contract integration gate | Blocked until #231 acceptance |
| #230 | DCP Master Delivery Program: current-main reconciliation, complete WBS and dependency graph | Master parent |
| #288 | PLAY-READY — Server-verified readiness and durable Play acceptance | Product/security acceptance; do not infer from local UI |
| #284 | E2E-DELIVERY — End-to-end DCP user journeys, dependency orchestration and acceptance | Product integration acceptance |
| #274 | DCP Autonomous Repository Worker — event-driven, fenced and human-gated execution | Architecture/safety; no autonomous mutation without approval gates |
| #242 | Dashboard — Complete route, handler, permission and evidence mapping | Depends on WP00-A evidence |
| #246 | WP31 — Final integration audit, release readiness and post-merge verification | Final downstream gate |
| #233 | WSP-02 — Tenant-scoped store migrations and ownership enforcement | Blocked by identity/ownership prerequisites |
| #234 | WSP-03 — Gateway and Local Auth Proxy authorization coverage | Depends on #232/#233 |
| #276 | WP-TRACE — Governed Work Item to Code/PR Traceability Engine | Governance/traceability |
| #240 | WP-18 — Cross-platform Terminal OS isolation and process cleanup | Safety prerequisite; Terminal remains disabled |
| #235 | WSP-04 — Adversarial HTTP and cross-tenant negative test suite | Depends on #233/#234 |
| #261 | SCALE — Multi-runner scheduling and provider adapter readiness (cloud remains disabled) | Capacity/runner design; cloud remains disabled |
| #260 | COLLAB — Collaboration, bug tracking and release coordination scope | Product capability |
| #259 | QA-API-PERF — API contract, performance and bounded load testing | Quality/performance |
| #258 | TERM-AUTHORING — Inert Command Pack Import and Visual Command Builder | Terminal authoring; inert-only until #240 |
| #257 | EXT — Signed, permission-scoped Plugin and Adapter System | Extension security |
| #256 | OPS-UPGRADE — DCP self-test, safe upgrade, rollback and recovery point | Operations/recovery |
| #255 | DATA — Isolated Test Database and Environment Studio | Data/environment isolation |
| #254 | FLOW — Typed Visual Workflow Builder and governed execution graph | Product workflow capability |
| #253 | DEVX — File Explorer, Code Editor and visual Git workspace | Developer experience |
| #251 | RCEP-UI — Runner discovery, host preflight and explicit connection-mode acceptance | Runner UI/preflight; depends on host/Runner prerequisites |
| #239 | RCEP — Runner enrollment, connection, collaboration and execution authority | Runner trust/authority; enrollment remains gated |
| #245 | DCP Integration — Research OS, Virtual Cloud Control Center and Calendar adapters | Integration boundaries |
| #244 | SEC/REL — Supply-chain, SBOM, signing, release and rollback pipeline | Supply-chain/release security |
| #243 | OPS — Backup, restore, disaster recovery, observability, SLO and capacity | Operations and resilience |
| #241 | IMP/BUILD/TEST — End-to-end project import, build, preview and test acceptance | End-to-end project lifecycle |
| #236 | WSP-05 — Membership revocation, lease fencing and concurrency races | Depends on identity/store/Gateway work |
| #252 | UXQA — Browser, accessibility, responsive and visual-regression acceptance | Dashboard/browser quality |
| #250 | ARPS — Adaptive reasoning and problem-solving workflow integration | Reasoning workflow; authority-bounded |
| #249 | APPCTRL — Application Control Center lifecycle and end-to-end acceptance | Application Control Center |
| #248 | WSP-01L — OIDC issuer/audience-bound identity and session integration | Identity/session trust |
| #165 | WP-06: prove handle-relative Windows protection against reparse/path races | Legacy acceptance record; reconcile with reopened #237 |
| #166 | WP-PSEC: obtain supported Windows target-host acceptance evidence | Legacy acceptance record; reconcile with #238 |
| #238 | WP-PSEC — Windows trusted runtime and target-host acceptance | Current target-host gate; no local substitute for supported host evidence |
| #237 | WP-06 — Windows protected bootstrap target-host acceptance (reopen) | Reopened target-host gate; preserve #165 history |

## Issue register caveats

- This list contains all 38 open Issues returned by the search at observation time. It is not proof of native GitHub dependency edges; #230 states dependencies are textual issue references unless independently verified.
- #165/#237 and #166/#238 are related legacy/reopened records, not duplicates to close automatically. Preserve history and determine authoritative acceptance records.
- #174 is an older all-account tenancy umbrella. Reconcile its scope with the newer WSP-01/WSP-02 decomposition; do not silently supersede it.
- #231 remains IN_PROGRESS; #232 remains blocked. All downstream work must respect the explicit issue prerequisites.


## Open PR exact head/base, review and CI register — 2026-12-08

All rows are open PRs returned by the live REST pull request list. Ahead/behind is a compare against current main b908f35 (not necessarily the PR's own base). Run IDs refer to the PR head SHA shown in the table. Old branch-head success does not mean the branch is current with main or mergeable. A review marked APPROVED is still stale if the branch later changes; dismissed approvals are not approval.

| PR | Head SHA | PR base SHA | Compare main ahead/behind | Draft | Review state | Unresolved threads | Exact-head CI observation |
|---:|---|---|---:|---|---|---:|---|
| #290 | 051f04764184 | b908f35daec4 | 10 / 0 | No | None | 0 | 5/5 SUCCESS: 47982365195, 47982365227, 47982365148, 47982365151, 47982365167 |
| #289 | a8dac28ed598 | b908f35daec4 | 23 / 0 | No | None | 0 | 4/4 SUCCESS: 47986395361, 47986395450, 47986395310, 47986395340 |
| #282 | cef4fc0a8cfd | b908f35daec4 | 45 / 0 | No | None | 0 | No runs visible yet on latest head; previous head 6be2376 had no runs |
| #275 | 0d974a68bd1f | c47564aea53f | 3 / 120 | Yes | None | 0 | 4/4 SUCCESS: 47520981068, 47520981037, 47520981061, 47520981036 |
| #229 | 7554c8f10a3b | b805b4acad96 | 7 / 127 | Yes | None | 0 | 3/3 SUCCESS: 47176046008, 47176045949, 47176046050 |
| #228 | 1d1b0c67b214 | b805b4acad96 | 10 / 127 | Yes | None | 0 | 3/3 SUCCESS: 47175565875, 47175565932, 47175565871 |
| #227 | 20ef90338169 | b805b4acad96 | 8 / 127 | Yes | None | 0 | 3/3 SUCCESS: 47175553719, 47175553588, 47175553533 |
| #226 | 2ed2031cd6a9 | b805b4acad96 | 6 / 127 | Yes | None | 0 | 3/3 SUCCESS: 47175546838, 47175546758, 47175546552 |
| #225 | 0ab770e87196 | b805b4acad96 | 9 / 127 | Yes | None | 0 | 3/3 SUCCESS: 47179598028, 47179597951, 47179597943 |
| #224 | 387d8fdbacad | b908f35daec4 | 10 / 0 | No (ready) | None | 0 | 4/4 SUCCESS: 47887169265, 47887169427, 47887169337, 47887169312 |
| #217 | ee62976a3866 | b805b4acad96 | 6 / 127 | Yes | DISMISSED | 0 | 4/4 SUCCESS: 47071643341, 47071643156, 47071643565, 47071643184 |
| #214 | c30a14e87484 | c47564aea53f | 5 / 120 | No | DISMISSED | 0 | 4/4 SUCCESS: 47521167841, 47521167839, 47521167863, 47521167837 |
| #209 | 8ccc452c7b5c | 030f3a716f8f | 60 / 50 | No | APPROVED | 0 | 4/4 SUCCESS: 47880771346, 47880771459, 47880771431, 47880771349 |
| #208 | 030f3a716f8f | 4a01c16d7680 | 38 / 50 | No | APPROVED | 0 | 4/4 SUCCESS: 47880717697, 47880717661, 47880717286, 47880717159 |
| #207 | 4a01c16d7680 | 4491b7c49f5d | 29 / 50 | No | APPROVED | 0 | 4/4 SUCCESS: 47880659224, 47880659223, 47880659181, 47880659184 |
| #206 | 4491b7c49f5d | 88458f9fa826 | 20 / 50 | No | DISMISSED | 0 | 4/4 SUCCESS: 47880589025, 47880588782, 47880588941, 47880588775 |
| #196 | 599919f5e634 | 88458f9fa826 | 21 / 50 | No | DISMISSED | 0 | 4/4 SUCCESS: 47882136355, 47882136530, 47882136240, 47882136211 |
| #190 | 6709e0e8626f | 88458f9fa826 | 10 / 50 | No | DISMISSED + COMMENTED | 3 | 4/4 SUCCESS: 47882073284, 47882073313, 47882073452, 47882073330; 3 unresolved current review threads |
| #187 | 0bae093ffa13 | ceabeb70886a | 48 / 50 | No | APPROVED | 0 | 4/4 SUCCESS: 47880427477, 47880427514, 47880427709, 47880427461 |
| #186 | 66efbb77b9ba | b9d4456e8616 | 20 / 50 | No | APPROVED | 0 | 4/4 SUCCESS: 47880372994, 47880372850, 47880372855, 47880372824 |
| #184 | b9d4456e8616 | 88458f9fa826 | 15 / 50 | No | DISMISSED | 0 | 4/4 SUCCESS: 47880266633, 47880266340, 47880266442, 47880266241 |
| #188 | 9900304f20c6 | b908f35daec4 | 47 / 0 | No | DISMISSED + COMMENTED; fresh review requested | 0 | 5/5 SUCCESS: 47985380913, 47985380665, 47985380740, 47985380697, 47985380677; both review threads resolved |
| #185 | ceabeb70886a | b9d4456e8616 | 33 / 50 | No | APPROVED | 0 | 4/4 SUCCESS: 47880346529, 47880346571, 47880346621, 47880346550 |
| #195 | 68d312c82168 | e12f00716f1d | 10 / 123 | No | APPROVED | 0 | 3/3 SUCCESS: 47473447055, 47473447126, 47473447089 |
| #192 | dfc4d4ec5c58 | e12f00716f1d | 22 / 123 | No | APPROVED | 0 | 3/3 SUCCESS: 47473438243, 47473438232, 47473438340 |
| #200 | f93b7abe31ce | e12f00716f1d | 14 / 123 | No | DISMISSED | 0 | 3/3 SUCCESS: 47473637127, 47473637192, 47473637186 |
| #199 | 4b99b62b713f | e12f00716f1d | 10 / 123 | No | APPROVED | 0 | 4/4 SUCCESS: 47473458956, 47473458954, 47473459015, 47473458946 |
| #204 | 3606a3953811 | dddc5add5869 | 30 / 138 | Yes | APPROVED | 0 | 4/4 SUCCESS: 46807407317, 46807407340, 46807407293, 46807407309 |
| #181 | af92d59c20d8 | e12f00716f1d | 9 / 123 | No | DISMISSED | 0 | 3/3 SUCCESS: 47473419335, 47473419301, 47473419307 |

### PR register disposition

- **Current-main candidates, review still required:** #224, #282, #289, #290. All have base main@b908f35; #224/#290 exact-head CI is green, #282/#289 are waiting for fresh exact-head CI. None has review approval or inline review threads.
- **Stacked ARPS chain:** #206 → #207 → #208 → #209. #207–#209 have approvals and exact-head CI, but all are 50 commits behind current main and branch ancestry is stacked. #206 has a dismissed review. Reconcile in dependency order; do not merge child PRs first.
- **WSP-01B/OIDC chain:** #184 → (#185, #186) → #187, plus #188/#190/#192/#195/#196. #188 is now reconciled to current main (47 ahead / 0 behind); the Owner/Operator Cloud Runner read gate and IPv6 bind rejection are implemented with regression tests, and a legacy-mode test fixture was corrected. Its two review threads remain unresolved until fresh CI and reviewer confirmation. #190 has three unresolved security/schema review threads. #192/#195 are approved but 123 commits behind and have only three old workflow runs. Other chain branches remain 50 commits behind. Do not merge until current-main integration, review threads and missing checks are resolved.
- **RCEP chain:** #199 → #204. #204 is stacked on #199 and 138 commits behind main; both have old approvals/checks. Preserve dependency order and refresh after upstream acceptance.
- **Historical product/architecture docs:** #200, #214, #217, #275 and #225–#229 are 120–127 commits behind current main; #214/#200/#217 reviews are dismissed, #275 and #225–#229 have no reviews. Treat as historical/proposal sources until reconciled with current WBS; do not merge based on old CI.
- **Review blockers:** #190 has 3 unresolved review threads: SQLite FK enforcement on every connection; quarantined-principal denial test; uniqueness/atomic creation for one personal tenant per principal. #188 has 1 active unresolved role-gate finding (Cloud Runner status/inventory must be Owner/Operator) and 1 outdated unresolved IPv6 bind finding. The PRs remain open; no threads were resolved by this inventory.
- **Global observation:** all 29 PRs were individually enumerated; all have 0 or more exact-head runs recorded above. Branches behind main are stale/stacked even when their old head workflows are green. No PR was merged, force-pushed, closed or blindly retargeted during this register refresh.


### Post-capture PR-head deltas

The 29-PR table above is a time-bounded snapshot captured before the final documentation and test fixes in this PR. Subsequent observed deltas:
- PR #282 itself advanced from the table's captured head as this inventory was expanded; its current head must be read from live GitHub metadata because this document is delivered by PR #282.
- PR #188 advanced to 9900304f20c6ad46cf5f78038f93e58526487a21, base main@b908f35, ahead 47 / behind 0; five exact-head workflows were queued/in progress at the latest checkpoint. The Owner/Operator Cloud Runner read gate, IPv6 bind rejection and explicit legacy test fixture are included; two review threads remain unresolved pending CI/reviewer confirmation.
- PR #289 advanced to a8dac28ed5984a50cd1d57cde6e9b239ae13ceab, base main@b908f35, ahead 23 / behind 0; exact-head CI was queued/in progress. It includes local C3-MRO mixin discovery, unresolved-base sample output and the fix excluding recognized unittest.TestCase from unresolved classification.
- PR #290 remains at 051f04764184af5505c7c6b0d91f6550752bfe47 with 5/5 exact-head workflows SUCCESS and no review approval.
- PR #224 remains at 387d8fdbacad7ef4427d55f8fb06656e414d4e1f, ready for review, 4/4 exact-head workflows SUCCESS and no review approval.

This appendix does not replace the live GitHub API. Always refresh the exact head/base, checks and review state before any merge decision.


### Latest exact-head PR evidence — 2026-12-08

- #289 latest head a8dac28ed5984a50cd1d57cde6e9b239ae13ceab is 23 ahead / 0 behind main and has all four required workflows SUCCESS. CEEP #47986395340 reports static discovery 1,258 (1,235 definitions + 23 inherited), zero unresolved TestCase-like bases, nine ordinary external bases, and runtime 1,258 tests / 43 skipped / 0 failures. Artifact #16135501602, SHA-256 979d0c2dd28d8c19a49d470a841532d8f0d53c834600dbae2d60a55dd7fb80d2.
- #188 latest head 9900304f20c6ad46cf5f78038f93e58526487a21 is 47 ahead / 0 behind main and has all five workflows SUCCESS. Cloud Runner Owner/Operator role-gate and IPv6 bind review threads are resolved; previous review is DISMISSED and fresh review is requested. No new approval is recorded.
- #282's own head continues to advance as this inventory is updated; always use live PR metadata for its current exact SHA and checks.
