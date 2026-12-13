# WP00-A — Current-main inventory and PR reconciliation (2026-12-08)

**Audit baseline:** `main@88458f9fa8267cd8dd8b221a6875aa2708b0487d`  
**Previous baseline:** `df375e593d64e089fb2f1c585841ca54ff58d230`  
**Merged since previous baseline:** PR #218 (WSP-01A contracts), merge commit `88458f9fa8267cd8dd8b221a6875aa2708b0487d`.  
**Recursive tree:** 430 entries / 401 blobs; `truncated=false`.  
**Open register:** 39 Issues / 31 PRs.

## 1. Exact open PR register

Classification is based on each PR's current base branch, head SHA, ancestry comparison and current mergeability snapshot. “Current-main” means the PR head descends from current main with zero commits behind; “stacked-current” means it descends from its declared predecessor with zero commits behind. A green workflow on a previous head is not transferred to a newer head.

| PR | Work | Base | Head SHA | Classification / status |
|---:|---|---|---|---|
| #282 | WP00-A inventory | main | `2052f0b77ed928eb745bd75c8c635c756e037e7b` | Current-main; exact-head CI pending; no review yet |
| #289 | unittest inventory reconciliation | main | `a03c3e16bab3632a0db6bcd7893c0e6660e50f32` | Current-main; exact-head CI pending; no review yet |
| #275 | worker architecture | main (old base c47564) | `0d974a68bd1fe8f6b32c3b60b1e470aa9a504356` | Stale; mergeable=false; Draft |
| #214 | execution coordinator architecture | main (old base c47564) | `c30a14e87484f4959b580fc0d7653a54924db8df` | Stale; mergeable=false |
| #223 | DB-backed tenant authorization | #222 | `b2fac959b6dcf27efda1510b465c78c7063bd037` | Stacked-current; exact-head CI partially complete |
| #222 | verified identity resolver | #219 | `406fc54a152b4c46b8a1db45985c241c0e66fd50` | Stacked-current; exact-head CI partially complete |
| #224 | WSP-01D ownership inventory | #223 | `67adca15c792dcc67bd1be2b3ae4f5ce9b6ca6aa` | Stacked-current; Draft; exact-head CI pending/in progress |
| #219 | identity migration | main | `510a17ab602af14fdbb2b38c0bb96d73343b20a2` | Current-main; Local-first and CEEP passed; Validate/Recovery in progress |
| #209 | ARPS-4 bounded experiments | #208 | `8ccc452c7b5cdee2a12f2a38310d141061381e31` | Stacked-current; exact-head CI queued |
| #208 | ARPS-3 strategy evaluation | #207 | `030f3a716f8f3fecc97f8a864b6aec27362436f4` | Stacked-current; Recovery and CEEP passed; Validate in progress; Local-first queued |
| #207 | ARPS-2 strategy proposals | #206 | `4a01c16d768091dab9feecc2776f856d3cc33ea0` | Stacked-current; exact-head CI pending/in progress |
| #218 | WSP-01A contracts | main | `830ed0c71d464c072062379a7841ab1f1a2b11b8` | MERGED; merge SHA `88458f9fa8267cd8dd8b221a6875aa2708b0487d` |
| #206 | ARPS-1 task contract | main | `4491b7c49f5d725a5694faa84146001ed6d56d21` | Current-main; Recovery, Local-first and CEEP passed; Validate in progress |
| #196 | OIDC session issuer binding | main | `599919f5e634a79c6fb979650382ffcb18cfefb5` | Current-main; exact-head CI queued/in progress |
| #195 | tenant policy primitive | main (old base e12f007) | `68d312c8216817a3642a1d959b396c199fada0e5` | Stale duplicate candidate; mergeable=false |
| #192 | identity migration candidate | main (old base e12f007) | `dfc4d4ec5c58c131bcad8af89ed746982c829fec` | Stale older migration candidate; mergeable=false |
| #229 | tenant migration/enforcement plan | main (old base b805b4) | `7554c8f10a3bbbe6b0640baab0c820aa145fa4a6` | Stale; mergeable=false; Draft |
| #228 | operations/governance policies | main (old base b805b4) | `1d1b0c67b21433ed4d3c2675f38f11a5d457f299` | Stale; mergeable=false; Draft |
| #227 | platform integration contracts | main (old base b805b4) | `20ef90338169a58ea04a8e863cb8e7ec75ac1580` | Stale; mergeable=false; Draft |
| #226 | execution security policies | main (old base b805b4) | `2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12` | Stale; mergeable=false; Draft |
| #225 | master governance baseline | main (old base b805b4) | `0ab770e87196825a4c3a938ba88d0e89fd3a7ac3` | Stale; mergeable=false; Draft |
| #200 | master product specification | main (old base e12f007) | `f93b7abe31ceccf5339b6c468c443e49c6cdf5a8` | Stale; mergeable=false |
| #217 | PSEC trusted runtime integration | main (old base b805b4) | `ee62976a3866ecb3c586ab18ff33709d84e0fc8e` | Stale/conflicting; mergeable=false; Draft |
| #181 | application-control contracts | main (old base e12f007) | `af92d59c20d852f11d89f479972eb741761970fd` | Stale/conflicting; mergeable=false |
| #204 | RCEP-2 host preflight | #199 | `3606a395381123512455dfda17ad9d394ffd643f` | Stacked on stale/conflicting #199; hold |
| #199 | RCEP-1 mode selector | main (old base e12f007) | `4b99b62b713fa2eecc8dd3b05d00911f3747896a` | Stale/conflicting; mergeable=false |
| #190 | identity persistence/migration guidance | main | `6709e0e8626f09a27fe3c453adffabb2bee0dce2` | Current-main; exact-head CI queued |
| #188 | OIDC issuer/audience assertions | main | `89cf48b191a6ab8adcb8bf15473aad25e845ffd6` | Current-main; P2/P3 review fixes added; exact-head CI queued |
| #184 | Gateway store inventory | main | `b9d4456e861687a79272ae341c83454d01b76998` | Current-main; exact-head CI queued |
| #187 | SQLite backup/restore rehearsal | #185 | `0bae093ffa13b64bb5ee5762877bd39e2a7f07f5` | Stacked-current; exact-head CI queued |
| #186 | canonical identity authority ADR | #184 | `66efbb77b9ba3981bfc08f0fb012889e4db40858` | Stacked-current; exact-head CI queued |
| #185 | read-only store diagnostic | #184 | `ceabeb70886adc2dc2222b3af0941a7db95fe014` | Stacked-current; exact-head CI queued |

## 2. Reconciliation performed

- PR #218 was merged normally; post-merge main workflows on its exact merge SHA: Local-first and Recovery SUCCESS; Validate and CEEP were queued at last check.
- Refreshed the identity chain #219 → #222 → #223 → #224 onto the merged #218/current-main ancestry. All now compare AHEAD / BEHIND 0 against their declared base. No force pushes.
- Refreshed the store-safety chain #184 → (#185, #186) → #187 onto current main and current predecessor ancestry. No force pushes.
- Refreshed the ARPS chain #206 → #207 → #208 → #209 onto current main and current predecessor ancestry. No force pushes.
- Refreshed OIDC session PR #196, identity persistence guidance #190, and OIDC assertion PR #188 onto current main. No force pushes.
- Refreshed #282 and #289 onto current main. #282's current-main diff is the 19 inventory/evidence files listed above; historical test/source files already present in main were not copied back over newer code.
- PR #188 review findings were addressed in source/tests: OIDC members are denied cloud-runner status/list/detail reads; IPv6 bind literals are rejected before startup. New exact-head CI is pending; review threads remain open until validation passes.

## 3. Duplicate and superseded work

- PR #223 contains the exact same three policy files as PR #195 (verified identical Git blob SHAs), plus the DB-backed authorization service and tests. Do not merge both. Keep #195 open until #223 CI/review completes; then close #195 as superseded if #223 remains canonical.
- PR #219's migration module/tests differ from the older #192 files and include later subject-boundary/fixture corrections. Validate #219 first; then close #192 as superseded if no unique requirement remains.
- PRs #183, #202 and #203 are closed and unmerged; compatible unique content was selectively carried forward into the current identity stack.
- PR #218 is merged and must not be recreated.

## 4. Acceptance gaps and execution order

1. Complete WP00-A #231 by merging/reviewing #282 and #289, finishing route/action/store/test/workflow evidence and reconciling the remaining stale PRs.
2. Finish identity contract #232 using #219 → #222 → #223 → #224 and separately reconcile issuer/session trust #188/#196 and OIDC integration issue #248.
3. Implement tenant-first store migrations/ownership enforcement #233; then Gateway/Proxy route authorization #234; then two-tenant HTTP negative tests #235 and concurrency/revocation races #236.
4. Keep #237/#238 target-host acceptance, #239 Runner execution authority, #240 Terminal OS isolation and #241 project import/build/preview/test behind their stated dependencies.
5. Keep all production migrations, cloud/Runner enrollment, Terminal execution, deployment and live host changes disabled until their explicit target-host/security gates pass.

**Limitations:** This is an exact inventory snapshot, not an acceptance certificate. Open PRs with queued/in-progress checks or no review are not merge-ready. Historical CI evidence does not transfer to refreshed heads. Optional self-hosted Windows runner acceptance remains SKIPPED where the workflow reports SKIPPED.
