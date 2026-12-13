# DCP Test and Acceptance Matrix — Current Baseline

**Baseline:** `main@0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`  
**Date:** 2026-11-30

## Merged WP-00B/C + WP-01 + WP-02

PR #167 head: `9969e5e631b1c90e6c10504bb79295ac9be1edd2`
- Validate Control Plane run `46378710089`: PASS, 1,078 tests, 0 failures.
- Windows dynamic-port launcher integration: PASS.
- Local-first Minimal Emulator run `46378710000`: Linux PASS, Windows Auth Proxy/Gateway PASS.
- Cross-platform Recovery run `46378710267`: Ubuntu PASS, Windows PASS.
- Package run `46378710505`: PASS.
- Inventory artifact `dcp-test-inventory-9969e5e631b1c90e6c10504bb79295ac9be1edd2`, artifact ID `15357841421`.

## Post-merge main verification

Merge commit: `148c8311c57532f4338a9371fc6105f70c4e063f`
- Validate run `46379424313`: PASS, 1,078 tests, 0 failures.
- Local-first run `46379424180`: Linux and Windows PASS.
- Cross-platform Recovery run `46379424540`: Ubuntu and Windows PASS.
- Windows dynamic-port launcher integration: PASS.
- Inventory artifact `dcp-test-inventory-148c8311c57532f4338a9371fc6105f70c4e063f`, artifact ID `15357478340`.
- Pages deploy run `46379424153`: PASS; published `dashboard/` to GitHub Pages.

## Documentation reconciliation

PR #170 head: `060b7bccfe020c52a4d6ccb94922a0cdccb5a99f`
- Validate run `46380132717`: PASS.
- Local-first run `46380132653`: PASS on Linux and Windows.
- Cross-platform Recovery run `46380132574`: PASS on Ubuntu and Windows.
- Merge commit: `0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`.
- Documentation-only change; no additional push workflow was triggered by path filters.

## Current candidate work

| PR | Exact head | Current gate |
|---|---|---|
| #172 WP-06 | `0fb45f8bca7f8d25057a5019d6695e40fe120cc3` | Exact-head checks queued at snapshot time; issue #165 remains a merge blocker. |
| #173 PSEC | `fa7d7aa7443a9f801774235d3589ca25cd1ab5e6` | Exact-head checks queued at snapshot time; hosted probe previously BLOCKED; issue #166 remains open. |

## Skip and blocker policy

- Optional self-hosted Windows runner acceptance is SKIPPED in hosted workflows; it is not evidence of target-host acceptance.
- GitHub-hosted PSEC probe can complete as an informational workflow while the underlying evidence state is BLOCKED. Record the internal state, not just the job conclusion.
- WP-06 handle-relative Windows reparse/path-race proof is not yet complete.
- No production Terminal enablement, cloud provisioning or production VERIFIED transition is claimed.


## 2026-12-04 exact-main and PR acceptance snapshot

Main SHA: `b805b4acad967116d124ed0b8b4ef49e451c4d6a`.

- Main Validate run 47020447591: PASS.
- Main Local-first Minimal Emulator run 47020447845: PASS.
- Main Cross-platform Recovery run 47020447715: PASS.
- Active ruleset #27894637 requires seven contexts: validate; Linux Minimal Emulator; Windows 11 Local Auth Proxy + Gateway E2E; Ubuntu Recovery; Windows Recovery; WP-06 native Windows handle-relative operations; Windows dynamic-port launcher integration. Strict checks are active; no bypass actors.
- PR #222 (951cf438...) and #223 (606ec881...) and #224 (fe065d8...) had all seven required contexts observed successful on their respective heads, but their stacked bases are stale relative to the latest predecessor integration. Rebase/update and rerun before acceptance.
- PR #218 (147a602...) and #219 (b6f1628...) checks were queued/in progress at snapshot time. PR #225–#229 also had pending/in-progress required contexts. No review approvals or inline review comments were returned for #218–#229 at snapshot time.
- Optional self-hosted Windows runner acceptance was SKIPPED in hosted workflows and is not target-host evidence.

The detailed per-PR SHA, context and dependency snapshot is in [DCP Current-Main Audit 2026-12-04](DCP-CURRENT-MAIN-AUDIT-2026-12-04.md). Re-fetch every PR before merge.


## Latest CI and automation checkpoint — 2026-12-04

At main SHA `a2213b3d6bb4ee23abe19040c7b00fddd3447127`, post-merge runs Validate `47312744140`, Local-first Emulator `47312744080`, and Cross-platform Recovery `47312744453` all completed SUCCESS. Optional self-hosted Windows runner acceptance was SKIPPED and is not host acceptance. Automation Controller PR run `47312754110` passed and produced artifact `15828194693`: 35 open issues, 0 ready, 0 blocked-ready, 35 untriaged. These results validate the read-only planner only; no issue implementation was executed.


## Post-PR #268 current-main refresh — 2026-12-04

- Latest `main` SHA: `a9d5896aadb5650add72238f8befe89aff09c3ad`.
- Recursive tree remains complete: 408 entries = 379 files + 29 directories; 92 docs, 125 test files, 107 tools files and 10 workflows.
- Open register at this checkpoint: 35 issues and 39 PRs (re-fetch before decisions).
- PR #268 merged the Linux Bubblewrap process cleanup fix. The workload is configured as PID 1 in its isolated PID namespace, and the real forked-descendant timeout regression passes. PR checks passed all seven required contexts; Ubuntu host acceptance passed 5/5. This fixes the specific CI regression only; WP-18 #240 remains open for complete Linux/Windows/macOS isolation, crash/lease-loss cleanup and target-host evidence. Terminal templates remain disabled.
- Post-merge main runs on this exact SHA all passed: Validate Control Plane `47315459765`, Local-first Minimal Emulator `47315459691`, and Cross-platform Recovery Acceptance `47315460025`. Optional self-hosted Windows runner acceptance was SKIPPED.
- PR #269 merged main into the audit branch at `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`. PR #247 is now base `main@a9d5896aadb5650add72238f8befe89aff09c3ad`, head `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`; its fresh exact-head checks are running.
- PR #264 remains a stacked WP00-A traceability slice and its branch still requires merge-forward synchronization with the latest audit branch before acceptance.
- WP00-A #231 remains IN_PROGRESS. Do not start #232 until the complete source/API/Dashboard/test/workflow traceability and old-PR reconciliation satisfy #231.


## 2026-12-08 — Current-main and candidate evidence refresh (append-only)

**Current main:** b908f35daec496a6ed40d80fffcce1a35bbcee17  
**Main post-merge push workflows:** #47886825066, #47886825110, #47886825109, #47886825189 — SUCCESS at the recorded exact main SHA.

### Current candidate evidence

| PR | Exact head | Evidence | Acceptance status |
|---:|---|---|---|
| #224 | 387d8fdbacad7ef4427d55f8fb06656e414d4e1f | Four required workflows #47887169265, #47887169427, #47887169337, #47887169312 SUCCESS | Ready for review; no approval. |
| #282 | Dynamic current head; last observed c66ad3d9bdc3c90b2ed3757e891ff3fd2c030681 | Exact-head CI queued/in progress at last observation | Documentation inventory only; not accepted until latest head checks and review. |
| #289 | a8dac28ed5984a50cd1d57cde6e9b239ae13ceab | Prior head e5fd508 had four workflows SUCCESS; CEEP run #47984448518, artifact #16133524236 | Later classifier fix is unverified until exact-head CI completes. |
| #290 | 051f04764184af5505c7c6b0d91f6550752bfe47 | Five workflows #47982365195, #47982365227, #47982365148, #47982365151, #47982365167 SUCCESS | Hourly monitor candidate; no approval. |
| #188 | 9900304f20c6ad46cf5f78038f93e58526487a21 | Recovery #47985380697, Local-first #47985380665, CEEP #47985380913, Controller #47985380677 SUCCESS; Validate #47985380740 IN_PROGRESS at last observation | OIDC candidate; two review threads remain unresolved; no approval. |

### Test inventory runtime/static reconciliation

On PR #289 head e5fd508e2f04eddd1ca088f0c31e20250d043ab7:
- 126 test modules; 0 parse errors; 1,235 AST test definitions.
- 159 unittest TestCase classes; 1,235 TestCase method definitions; 0 duplicate definitions.
- Static discovery 1,258 = 1,235 definitions + 23 inherited mixin/base methods.
- Runtime suite 1,258 tests in 118.516 seconds; 43 skipped; no failures.
- 9 unresolved external bases are non-TestCase standard/library types (io.BytesIO, HTMLParser, BaseHTTPRequestHandler, ctypes.Structure).
- A false-positive unresolved-TestCase classifier was corrected on later head a8dac28; exact-head CI is pending and prior green evidence does not transfer.

### Skip policy

- 43 runtime skipped tests are recorded as SKIPPED, not PASS.
- Optional self-hosted Windows Runner acceptance and Windows PSEC target-host acceptance remain distinct gates; hosted CI does not substitute for the user's target host.
- No production deployment, cloud provisioning, secret changes, Runner enrollment or Terminal execution is implied by these results.


## 2026-12-08 latest PR evidence delta

- #224 head 387d8fdbacad7ef4427d55f8fb06656e414d4e1f: 4/4 required workflows SUCCESS; ready for review; no review approval.
- #282 inventory branch: latest head is time-varying because this PR carries the snapshot; latest observed head a142d0a0d1747f51033948df2da2fc7c93328dcb, 60 ahead / 0 behind main, mergeable true; exact-head Recovery #47987391389 pending, Local-first #47987391380 queued, Validate #47987391395 in progress, CEEP #47987391407 in progress.
- #289 head a8dac28ed5984a50cd1d57cde6e9b239ae13ceab: 4/4 SUCCESS (Validate #47986395361, Local-first #47986395450, Recovery #47986395310, CEEP #47986395340); 1,258 static discoveries = 1,235 definitions + 23 inherited; 0 unresolved TestCase-like bases; 9 standard external bases; runtime 1,258 tests, 43 skipped, 0 failures; artifact #16135501602. No review approval.
- #290 head 051f04764184af5505c7c6b0d91f6550752bfe47: 5/5 SUCCESS (Recovery #47982365195, Local-first #47982365227, Validate #47982365148, CEEP #47982365151, Controller #47982365167); hourly monitor candidate; no review approval.
- #188 head 9900304f20c6ad46cf5f78038f93e58526487a21: 5/5 SUCCESS (CEEP #47985380913, Local-first #47985380665, Validate #47985380740, Recovery #47985380697, Controller #47985380677); both review threads resolved; prior review dismissed, fresh review requested, no approval.
- Main remains b908f35daec496a6ed40d80fffcce1a35bbcee17; its four post-merge push workflows #47886825066, #47886825110, #47886825109, #47886825189 SUCCESS.
- No PR is merged solely on CI; all candidates without current independent approval remain open.
