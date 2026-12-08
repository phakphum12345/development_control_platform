# WP00-A — Post-merge reconciliation and current-main execution checkpoint (2026-12-08)

**Repository:** `phakphum12345/development_control_platform`  
**Issue:** #231 (parent #230)  
**Audit baseline:** `main@8800e90e941ef8179cb94274bb2b5fc2a5da0856`  
**Branch:** `docs/wp00a-post-merge-reconciliation-20261208`  
**Status:** IN_PROGRESS — post-merge inventory delta only; not WP00-A acceptance.

## 1. Exact post-merge chain

The five PRs confirmed merged, in order:

| PR | Merge commit | Merged at (UTC) | Scope |
|---:|---|---|---|
| #188 | `f82ca0680a93d50187f671268037319d91be0359` | 2026-12-08 05:13:34 | OIDC issuer/audience assertions and related security fixes |
| #224 | `c54e213aabe7d4002392fba8a9150476643e926b` | 2026-12-08 05:35:56 | WSP-01D resource ownership inventory |
| #282 | `e01480719f9fa4032506168c2c2da4378acae28a` | 2026-12-08 05:44:46 | WP00-A inventory and reconciliation |
| #289 | `15f644350e1ab32064b16c778d19a553e8e0be17` | 2026-12-08 06:19:18 | unittest inherited-method inventory correction |
| #290 | `8800e90e941ef8179cb94274bb2b5fc2a5da0856` | 2026-12-08 06:37:39 | Read-only hourly PR/check monitor |

Current main is the final merge commit above. No PR was re-created.

## 2. Exact main inventory

Recursive Git tree for the exact baseline returned `truncated=false`:

| Measure | Count |
|---|---:|
| Tree entries | 460 |
| Files (blobs) | 431 |
| Directories | 29 |
| `docs/` files | 123 |
| `tests/` files | 134 |
| `tools/` files | 113 |
| `.github/workflows/` files | 11 |
| Open PRs | 24 |
| Open Issues (excluding PRs) | 39 |

Workflow files:
- `.github/workflows/cloud-gateway-live-smoke.yml`
- `.github/workflows/cross-platform-recovery.yml`
- `.github/workflows/dcp-automation-controller.yml`
- `.github/workflows/dcp-ceep-continuous-audit.yml`
- `.github/workflows/deploy-pages.yml`
- `.github/workflows/local-first-emulator.yml`
- `.github/workflows/macos-cloud-runner.yml`
- `.github/workflows/package-release.yml`
- `.github/workflows/static.yml`
- `.github/workflows/validate-control-plane.yml`
- `.github/workflows/windows-psec-host-acceptance.yml`

Counts are exact for this Git tree, not runtime test totals or operational acceptance.

## 3. Post-merge workflow evidence on exact main SHA

All four observed push workflows completed SUCCESS on `8800e90e941ef8179cb94274bb2b5fc2a5da0856`:

| Workflow | Run | Result |
|---|---:|---|
| Validate Control Plane | [48003786708](https://github.com/phakphum12345/development_control_platform/actions/runs/48003786708) | SUCCESS |
| DCP CEEP Continuous Audit | [48003786209](https://github.com/phakphum12345/development_control_platform/actions/runs/48003786209) | SUCCESS |
| Local-first Minimal Emulator | [48003786293](https://github.com/phakphum12345/development_control_platform/actions/runs/48003786293) | SUCCESS |
| Cross-platform Recovery Acceptance | [48003786246](https://github.com/phakphum12345/development_control_platform/actions/runs/48003786246) | SUCCESS |

The Validate run also reports the optional self-hosted Windows runner acceptance job as SKIPPED. This does not invalidate the required hosted CI result, but it is not target-host acceptance and must remain UNKNOWN for the target-host gate.

## 4. Active main protection contract

Ruleset `protect-main-required-ci` (ID `27894637`) is active on `refs/heads/main`. It prohibits deletion and non-fast-forward updates, requires strict status checks, requires review-thread resolution, allows merge/squash/rebase, and has no bypass actors. The seven required status contexts are:

1. `validate`
2. `Linux Minimal Emulator (Gateway + health + safe defaults)`
3. `Windows 11 local Auth Proxy + Gateway end-to-end`
4. `Recovery tests (ubuntu-latest)`
5. `Recovery tests (windows-latest)`
6. `WP-06 native Windows handle-relative file operations`
7. `Windows dynamic-port launcher integration`

The ruleset requires zero approving reviews; this does not waive required review-thread resolution or the seven required status checks. Never bypass these controls.

## 5. Live open PR register and ancestry classification

The following records are from the live open-PR API at the audit checkpoint. Every comparison below is `main@8800e90...` versus the exact PR head SHA. “Ahead/behind” is commit ancestry, not a mergeability or content-equivalence judgment.

| PR | Base branch | Base SHA | Head SHA | Main vs head | Preliminary disposition |
|---:|---|---|---|---:|---|
| #275 | main | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `0d974a68bd1fe8f6b32c3b60b1e470aa9a504356` | 3 ahead / 287 behind | Stale draft architecture; inspect for unique value before superseding |
| #229 | main | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `7554c8f10a3bbbe6b0640baab0c820aa145fa4a6` | 7 / 294 | Stale draft identity migration/enforcement plan |
| #228 | main | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `1d1b0c67b21433ed4d3c2675f38f11a5d457f299` | 10 / 294 | Stale draft operations/governance docs |
| #227 | main | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `20ef90338169a58ea04a8e863cb8e7ec75ac1580` | 8 / 294 | Stale draft platform integration contracts |
| #226 | main | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12` | 6 / 294 | Stale draft execution security policies |
| #225 | main | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `0ab770e87196825a4c3a938ba88d0e89fd3a7ac3` | 9 / 294 | Stale draft governance baseline |
| #217 | main | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `ee62976a3866ecb3c586ab18ff33709d84e0fc8e` | 6 / 294 | Stale draft PSEC integration; reconcile against later WP-06/PSEC evidence |
| #214 | main | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `c30a14e87484f4959b580fc0d7653a54924db8df` | 5 / 287 | Stale execution coordinator architecture |
| #209 | #208 | `030f3a716f8f3fecc97f8a864b6aec27362436f4` | `8ccc452c7b5cdee2a12f2a38310d141061381e31` | 60 / 217 | ARPS-4 stacked on #208; keep chain intact pending merge-forward |
| #208 | #207 | `4a01c16d768091dab9feecc2776f856d3cc33ea0` | `030f3a716f8f3fecc97f8a864b6aec27362436f4` | 38 / 217 | ARPS-3 stacked on #207; keep chain intact pending merge-forward |
| #207 | #206 | `4491b7c49f5d725a5694faa84146001ed6d56d21` | `4a01c16d768091dab9feecc2776f856d3cc33ea0` | 29 / 217 | ARPS-2 stacked on #206; keep chain intact pending merge-forward |
| #206 | main | `88458f9fa8267cd8dd8b221a6875aa2708b0487d` | `4491b7c49f5d725a5694faa84146001ed6d56d21` | 20 / 217 | ARPS-1 based on old main; refresh after checking unique diff and current tests |
| #204 | #199 | `dddc5add5869556822071b4b5f880fa71868fed9` | `3606a395381123512455dfda17ad9d394ffd643f` | 30 / 305 | Stacked on stale RCEP-1; hold until #199 disposition |
| #200 | main | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `f93b7abe31ceccf5339b6c468c443e49c6cdf5a8` | 14 / 290 | Stale master product spec; reconcile unique requirements against current docs |
| #199 | main | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `4b99b62b713fa2eecc8dd3b05d00911f3747896a` | 10 / 290 | Stale RCEP-1 candidate; compare with current RCEP issues before action |
| #196 | main | `88458f9fa8267cd8dd8b221a6875aa2708b0487d` | `599919f5e634a79c6fb979650382ffcb18cfefb5` | 21 / 217 | OIDC session candidate; compare against merged #188 and Issue #248 before refresh |
| #195 | main | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `68d312c8216817a3642a1d959b396c199fada0e5` | 10 / 290 | Older tenant policy duplicate candidate; compare with merged #223 and #233–#236 |
| #192 | main | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `dfc4d4ec5c58c131bcad8af89ed746982c829fec` | 22 / 290 | Older identity migration candidate; compare with merged #219 and #232 |
| #190 | main | `88458f9fa8267cd8dd8b221a6875aa2708b0487d` | `6709e0e8626f09a27fe3c453adffabb2bee0dce2` | 10 / 217 | Identity persistence guidance; reconcile with merged migration foundation and #232 |
| #187 | #185 | `ceabeb70886adc2dc2222b3af0941a7db95fe014` | `0bae093ffa13b64bb5ee5762877bd39e2a7f07f5` | 48 / 217 | SQLite backup rehearsal stacked on #185; keep chain intact for ordered review |
| #186 | #184 | `b9d4456e861687a79272ae341c83454d01b76998` | `66efbb77b9ba3981bfc08f0fb012889e4db40858` | 20 / 217 | Identity authority ADR stacked on #184; dependency order required |
| #185 | #184 | `b9d4456e861687a79272ae341c83454d01b76998` | `ceabeb70886adc2dc2222b3af0941a7db95fe014` | 33 / 217 | Read-only store diagnostic stacked on #184; dependency order required |
| #184 | main | `88458f9fa8267cd8dd8b221a6875aa2708b0487d` | `b9d4456e861687a79272ae341c83454d01b76998` | 15 / 217 | Store inventory candidate based on old main; refresh after unique-diff review |
| #181 | main | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `af92d59c20d852f11d89f479972eb741761970fd` | 9 / 290 | Application-control contract candidate; reconcile with Issue #249 |

All base and head SHAs in this table are full exact values from the live GitHub PR API; re-fetch them before any branch update, review, or merge.

### Required PR handling

- Do not merge any of these 24 PRs based only on their open state or the ancestry table.
- First fetch exact PR metadata, patch/file list, reviews, unresolved review threads, required status contexts and current head/base SHA.
- Refresh only after the content delta is understood; use normal merge-forward commits or a new branch/PR. Never force-push or overwrite user work.
- Preserve stacked dependency order: ARPS #206 → #207 → #208 → #209; store chain #184 → (#185, #186) → #187; RCEP #199 → #204.
- For #195/#192/#196/#190/#181 and stale doc PRs #225–#229/#200/#214/#217/#275, identify unique requirements and content first. Close as superseded only after the replacement is merged and evidence confirms no unique work is lost.


## 5A. Exact-head CI, review and thread audit for all 24 open PRs

The GitHub check-runs API was queried against each exact head SHA in the PR register. At this checkpoint all seven required main ruleset contexts are completed SUCCESS on all 24 PR heads. The optional self-hosted Windows runner acceptance check is SKIPPED on all 24 heads; this is not target-host acceptance. A few PRs have an additional CEEP/inventory/PSEC check, also SUCCESS where present.

| PR | Check runs | Required contexts | Optional Windows runner | Review state on recorded commit | Inline threads |
|---:|---:|---|---|---|---:|
| #275 | 9 | 7/7 SUCCESS | SKIPPED | No review | 0 |
| #229 | 8 | 7/7 SUCCESS | SKIPPED | No review | 0 |
| #228 | 8 | 7/7 SUCCESS | SKIPPED | No review | 0 |
| #227 | 8 | 7/7 SUCCESS | SKIPPED | No review | 0 |
| #226 | 8 | 7/7 SUCCESS | SKIPPED | No review | 0 |
| #225 | 8 | 7/7 SUCCESS | SKIPPED | No review | 0 |
| #217 | 9 | 7/7 SUCCESS | SKIPPED | DISMISSED (2026-12-03) | 0 |
| #214 | 9 | 7/7 SUCCESS | SKIPPED | DISMISSED (2026-12-02) | 0 |
| #209 | 9 | 7/7 SUCCESS | SKIPPED | APPROVED, but review commit does not match current head | 0 |
| #208 | 9 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #207 | 9 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #206 | 9 | 7/7 SUCCESS | SKIPPED | DISMISSED (2026-12-02) | 0 |
| #204 | 9 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #200 | 8 | 7/7 SUCCESS | SKIPPED | DISMISSED (2026-12-02) | 0 |
| #199 | 9 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #196 | 9 | 7/7 SUCCESS | SKIPPED | DISMISSED (2026-12-02) | 0 |
| #195 | 8 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #192 | 8 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #190 | 9 | 7/7 SUCCESS | SKIPPED | DISMISSED; additional bot COMMENTED review is on an old commit | 3 unresolved |
| #187 | 9 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #186 | 9 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #185 | 9 | 7/7 SUCCESS | SKIPPED | APPROVED on exact head | 0 |
| #184 | 9 | 7/7 SUCCESS | SKIPPED | DISMISSED (2026-12-02) | 0 |
| #181 | 8 | 7/7 SUCCESS | SKIPPED | DISMISSED (2026-12-02) | 0 |

**Review quality caveat:** several APPROVED review bodies are aggregate review checklists spanning multiple PR numbers (for example ARPS #205–#209 and identity/store #183–#187), not a clean single-PR review narrative. Record the GitHub review state and commit anchor, but do not infer detailed scope approval without validating the relevant section of the review body. Exact-head approval records exist for #207, #208, #204, #199, #195, #192, #187, #186 and #185. #209's approval is anchored to a different commit than its current head.

**PR #190 unresolved review threads (all P2):**
1. Enable SQLite foreign-key enforcement on identity connections.
2. Add a negative test proving quarantined principals are denied.
3. Define/enforce one personal tenant per principal uniqueness.
These threads remain unresolved and the review evidence is not current-head approval.

**Interpretation:** exact-head CI is green for the seven required contexts, but CI alone does not make a PR merge-ready. Most open PRs are hundreds of commits behind current main or are stacked on an old predecessor. Review state, unresolved threads, content overlap, current dependency and safe merge-forward still govern disposition. Do not mass-merge.

## 6. Current open Issue register

The live API returned 39 open Issues (PR records excluded):

- Program and WP00-A: #230, #231.
- Earlier all-account tenancy parent: #174.
- Identity/tenant sequence: #232–#236, #248; #174 remains an open parent-level tenancy requirement.
- Host/runtime gates: #165, #166, #237–#240.
- Product and delivery: #241–#246.
- Product capabilities: #249–#261.
- API parity: #266.
- Automation and traceability: #274, #276, #284, #288.

This grouping is a navigation index, not a replacement for reading each issue's full acceptance criteria and dependency links. Re-fetch full issue bodies/comments before changing status or generating work.

## 7. Remaining WP00-A acceptance work

This reconciliation tranche does **not** close #231. Still required:

1. Continue and validate the partial current-main route/method matrix in [Gateway and Local Auth Proxy Route/Method Trace](DCP-WP00A-GATEWAY-ROUTE-METHOD-TRACE-2026-12-08.md): every endpoint still needs identity source, role, tenant/principal scope, resource owner predicate, store/schema, side effects, audit event, positive/negative test and workflow evidence.
2. Continue the partial Dashboard census in [Dashboard DOM and API Action Census](DCP-WP00A-DASHBOARD-ACTION-CENSUS-2026-12-08.md), including dynamically generated/template controls: DOM action → handler → state → API → route → authorization → store → audit → tests. Static event counts alone are insufficient.
3. Production module/import/dependency graph → test modules and test methods → workflow/job/runner graph. Separate static discovery, test collection, runtime executed, skipped, and failed counts.
4. Resolve static/runtime test-count deltas and fixture/subprocess/skip semantics on exact SHA; retain artifacts and hashes.
5. Classify every project document as current, historical, proposal, superseded or acceptance evidence; reconcile INDEX and authoritative status documents without rewriting historical evidence.
6. Complete per-PR exact-head checks, approvals/comments, review threads, patch overlap, dependency, stale/duplicate/superseded disposition.
7. Ensure every requirement and capability in #230 and #248–#252 maps to implementation, tests, CI and acceptance evidence or explicit UNKNOWN.
8. Produce atomic WBS/dependency graph for any uncovered requirement; do not silently drop or duplicate work.

## 8. Dependency gate and safety boundary

- #232 remains blocked until #231 is fully accepted.
- After #231: #232 identity contract integration → #233 tenant-scoped stores → #234 Gateway/Proxy authorization → #235 two-tenant adversarial HTTP tests → #236 membership revocation, lease fencing and concurrency races.
- Keep #237/#238 target-host acceptance, #239 Runner authority, #240 OS isolation and #241 import/build/preview/test behind their stated acceptance dependencies.
- Terminal templates remain disabled until #240 has genuine cross-platform isolation/process-cleanup acceptance.
- Cloud provisioning, production deployment, live Runner enrollment, production DB/credential changes and external provider spend remain disabled absent their explicit approval and acceptance gates.
- Hosted SKIPPED, absent check, queued check, stale-head green check or source-only evidence is not PASS.

## 9. Audit limitations

This file records the exact main tree, merge chain, workflow results, open-PR ancestry and open-Issue count. It is not a full patch/review/thread audit for all 24 PRs, not an exhaustive route/Dashboard/test crosswalk, and not an operational acceptance certificate. All mutable GitHub state must be re-fetched before the next decision.

## 10. Post-audit duplicate disposition (append-only)

After the 24-PR snapshot above, two duplicate candidates were safely closed after exact file-content reconciliation:

- **PR #195 — CLOSED / superseded by merged #223.** Its entire three-file change set was compared with current main; all three blobs are identical to files already merged through #223. No unique file/content was lost. This does not claim tenant authorization is wired into Gateway routes.
- **PR #192 — CLOSED / superseded by merged #219.** Its only two changed files are present on main with the later #219 versions. Current-main blobs exactly match the merged #219 blobs; the later versions preserve the migration API and add stricter validation/adversarial cases. This does not imply live/automatic identity migration.

Therefore the live open-PR count after these closures is expected to be 22 (re-fetch before the next decision). The 24-row register above is intentionally retained as the exact initial audit snapshot; do not rewrite its historical count. Open Issues remain a separate register and were not closed by these PR dispositions.

## 11. Exact-main CEEP test-source and runtime evidence

The post-merge CEEP run was inspected beyond the workflow conclusion:

- Workflow run: [48003786209](https://github.com/phakphum12345/development_control_platform/actions/runs/48003786209)
- Job: DCP repository inventory and evidence; job ID `147264983525`; SUCCESS.
- Checkout/audit revision printed by the job: `8800e90e941ef8179cb94274bb2b5fc2a5da0856`.
- Evidence artifact: [dcp-ceep-audit-evidence-8800e90e941ef8179cb94274bb2b5fc2a5da0856](https://github.com/phakphum12345/development_control_platform/actions/runs/48003786209/artifacts/16143005371), artifact ID `16143005371`, 53,717 bytes, ZIP SHA-256 `09c25e2871e7766708f820292de2952e61f815ca1ec40569a6e198afc7cac72b`.

### Project Intelligence
- Status PASS; schema 1.
- Framework/language: Python/Python; package manager pip.
- Root manifests: requirements-cloud-gateway.txt, requirements-mcp.txt, requirements-windows-psec.txt.
- Reported gaps: 0 (bounded Project Intelligence result; not a complete project acceptance claim).

### Static test-source inventory
| Metric | Value |
|---|---:|
| Test modules | 126 |
| Parse errors | 0 |
| Test definitions | 1,251 |
| unittest TestCase classes | 161 |
| unittest method definitions | 1,251 |
| Duplicate unittest definitions collapsed | 0 |
| Inherited unittest methods | 23 |
| Static unittest discovery estimate | 1,274 |
| Unresolved TestCase-like bases | 0 |
| Unresolved external bases | 9 |
| Lifecycle hooks | 124 |
| Skip decorators | 30 |
| Runtime skip calls | 29 |
| pytest fixtures / parametrize decorators | 0 / 0 |
| Subprocess calls in test methods | 19 |

The inventory arithmetic reconciles: 1,251 definitions + 23 inherited methods = 1,274 static unittest discoveries. The nine unresolved external bases are ordinary external/helper bases (for example io.BytesIO, HTMLParser, BaseHTTPRequestHandler and ctypes.Structure), not unresolved TestCase-like bases.

### Runtime regression
The same exact CEEP job ran `python -m unittest discover -s tests -v`:
- 1,274 tests ran in 120.818 seconds.
- Result: OK; 43 skipped; 0 failures/errors.
- This is GitHub-hosted Ubuntu CI evidence for the exact main SHA. It is not a Windows user-host, macOS host, target-runner, Terminal OS-isolation or production acceptance result.

**Reconciliation with PR #289:** the prior PR #289 inventory reported 1,258 discoveries (1,235 definitions + 23 inherited). The current-main CEEP result is 1,274 (1,251 definitions + 23 inherited), a +16 definition/discovery increase on the later merged main baseline. The current-main static and runtime counts agree exactly. Preserve both as separate exact-SHA snapshots; do not rewrite the historical PR #289 result.

## 12. CEEP evidence artifact integrity finding

The CEEP run and runtime tests passed on the exact main SHA, but a separate artifact-integrity defect was found by downloading and parsing the ZIP:

- Run #48003786209; artifact #16143005371; ZIP SHA-256 `09c25e2871e7766708f820292de2952e61f815ca1ec40569a6e198afc7cac72b`.
- `dcp-project-intelligence.json` and `dcp-test-inventory.json` parse successfully.
- `dcp-audit-metadata.json` is malformed: the file ends in the literal two-character backslash+n suffix after the JSON closing brace. A normal JSON parse fails with Extra data (line 6, column 2). Removing only the two-character suffix allows the metadata object to parse, proving the defect is the writer's line-terminator encoding.
- Finding tracked as Issue #292; corrective Draft PR #293 adds a strict writer/reader, full-SHA and event/PR-pair validation, round-trip parsing and regression tests for the literal suffix.

This does not invalidate the runtime unittest result or Project Intelligence JSON, but it means the original CEEP artifact as a whole is not fully valid evidence until #293 passes exact-head CI and the new artifact is downloaded and all three JSON files parse. Keep the original artifact immutable; preserve its hash and link as the defect reproduction.

### Live register after the CEEP fix work was opened

After Issue #292 and Draft PR #293 were created, the live repository register re-fetched from GitHub reports 24 open PRs and 40 open Issues. This is 22 original workstream PRs (after verified closures #192/#195) plus new evidence PR #291 and corrective PR #293. Earlier counts in Sections 2 and 10 are historical snapshots and remain intentionally unchanged.


## 12. Live PR/Issue delta after opening this reconciliation PR — 2026-12-08

**Refresh baseline:** `main@8800e90e941ef8179cb94274bb2b5fc2a5da0856`. The main branch did not move during this refresh.

The live GitHub API now returns **24 open PRs and 40 open Issues**. This is reconciled as 22 carry-over PRs after the verified closures of #192 and #195, plus this WP00-A evidence PR #291 and the CEEP correction PR #293. The 40 open Issues include the newly filed #292 evidence-integrity defect. The historical 24-row register and its 39-issue snapshot above are retained unchanged.

### New PRs in the live register

| PR | Base SHA | Exact head SHA | Current exact-head checks | Review |
|---:|---|---|---|---|
| #291 | `8800e90e941ef8179cb94274bb2b5fc2a5da0856` | `6d7562db7f82ba6f81be43cfbceb7a0f5c376777` | Seven required contexts SUCCESS; optional self-hosted Windows runner SKIPPED | No review submissions; 0 inline threads; remains Draft |
| #293 | `8800e90e941ef8179cb94274bb2b5fc2a5da0856` | `dcb27cf107468f39b59feec1ac4dbbd48bd2654b` | Fresh exact-head workflows are running; no prior-head result transfers | Reviewer requested; no review submissions; 0 inline threads; remains Draft |

PR #293 addresses Issue #292. On its preceding head `1692b490abeb1786359966ee0a2d4e2a650e4d72`, CEEP run [48006759232](https://github.com/phakphum12345/development_control_platform/actions/runs/48006759232) passed and artifact [16143941192](https://github.com/phakphum12345/development_control_platform/actions/runs/48006759232/artifacts/16143941192) was downloaded and inspected: all three JSON files parsed successfully. Artifact size was 54,010 bytes and ZIP SHA-256 was `aea31733403c92b56ab6f8ceb5586834093efd28467854a97e7f93517c4aa286`. The metadata recorded event `pull_request`, checkout SHA `7abaa2620b90048c401dedbd19b3deca94b394c1`, PR head SHA `1692b490abeb1786359966ee0a2d4e2a650e4d72`, and base SHA `8800e90e941ef8179cb94274bb2b5fc2a5da0856`.

A review finding identified that the workflow compared the checkout SHA to itself rather than to the trusted Actions event SHA. Commit `dcb27cf107468f39b59feec1ac4dbbd48bd2654b` now requires `git rev-parse HEAD == GITHUB_SHA` and passes `GITHUB_SHA` as the expected checkout SHA to the metadata reader. This creates a new head; the artifact verification above is evidence for the previous head only. Re-inspect the new exact-head artifact after its CEEP run completes.

### Issue register delta

- Issue #292 is OPEN: CEEP metadata artifact JSON was malformed on main run #48003786209 despite a successful workflow. The previous PR #293 head fixed the serialization defect and its artifact was inspected; the GITHUB_SHA provenance assertion was then strengthened on the new PR head.
- Issue #231 remains IN_PROGRESS. PR #291 is a partial documentation/evidence tranche, not final acceptance.
- Issue #232 remains BLOCKED until all #231 acceptance criteria are satisfied.

### Current decision

Do not merge #291 or #293 yet. #291 has green required checks but no independent review and remains a partial inventory tranche. #293's previous-head artifact is valid, but its updated exact head requires fresh complete checks and a new artifact inspection; the GITHUB_SHA comparison finding must be verified on that exact head. Optional self-hosted/target-host SKIPPED results remain UNKNOWN for target-host acceptance. The 22 carry-over PRs retain their earlier exact-head evidence only while their head SHAs remain unchanged; re-fetch before any update, review, or merge.


## 13. Live PR/Issue delta after test-coverage PR #294 — 2026-12-08

**Refresh baseline:** `main@8800e90e941ef8179cb94274bb2b5fc2a5da0856` (unchanged). Live API now reports **25 open PRs and 40 open Issues**: 22 carry-over PRs after #192/#195 were closed as verified superseded duplicates, plus #291, #293 and #294. The 40 Issues include #292; #231 remains open and #232 remains blocked.

### Current evidence PRs

| PR | Exact base SHA | Exact head SHA | Required CI at this checkpoint | Review / disposition |
|---:|---|---|---|---|
| #291 | `8800e90e941ef8179cb94274bb2b5fc2a5da0856` | `b388dbc9cf38a32ce46391615df84015db6947ff` | 7/7 SUCCESS; optional Windows runner SKIPPED | Draft; reviewer requested; no review submissions or inline threads; partial WP00-A evidence |
| #293 | `8800e90e941ef8179cb94274bb2b5fc2a5da0856` | `dcb27cf107468f39b59feec1ac4dbbd48bd2654b` | 7/7 SUCCESS; optional Windows runner SKIPPED | Draft; reviewer requested; no review submissions or inline threads; fixes #292 artifact/provenance defect |
| #294 | `8800e90e941ef8179cb94274bb2b5fc2a5da0856` | `b89e600f8656a7b50c24915d45ce4e8ce607dcfe` | Six required contexts SUCCESS; `validate` still IN_PROGRESS at this checkpoint; optional Windows runner SKIPPED | Draft; reviewer requested; no review submissions or inline threads; partial #266 HTTP test slice |

### #293 exact-head artifact confirmation

The CEEP artifact on #293 head `dcb27cf107468f39b59feec1ac4dbbd48bd2654b` was downloaded and inspected:
- CEEP run [48007612381](https://github.com/phakphum12345/development_control_platform/actions/runs/48007612381), job `147277503497`, SUCCESS.
- Artifact [16142749233](https://github.com/phakphum12345/development_control_platform/actions/runs/48007612381/artifacts/16142749233), 54,010 bytes.
- ZIP SHA-256: `2aa22871d710aa434c0d326659dfe100d067d0f2b93b4d515b782b2014db1c15`.
- All three JSON files parse successfully.
- Metadata checkout SHA `5157e791bcf8c065125972837fdd439434d57a11` matches the checkout ref / Actions `GITHUB_SHA`; PR head `dcb27cf107468f39b59feec1ac4dbbd48bd2654b`; PR base `8800e90e941ef8179cb94274bb2b5fc2a5da0856`.
- This resolves the prior self-comparison gap for the exact recorded head. Review and merge remain separate gates.

### #294 dependency boundary

PR #294 adds five HTTP tests to `tests/test_cloud_gateway.py` for Gateway Bearer denial, existing-runner public projection/redaction, unknown runner, extra path segment and no persisted lifecycle/audit mutation during an online status read. It deliberately does not auto-close #266: #231 must record the source trace and #234 must confirm the canonical authorization contract before #266 is accepted.

### Current action

No PR is merge-ready solely from this table. Wait for #294's exact-head `validate` result, then review all current-head diffs and reviewer submissions/threads. Do not transfer checks from previous heads. Keep #231 IN_PROGRESS and #232 BLOCKED until the full WP00-A acceptance list in §7 is satisfied.
