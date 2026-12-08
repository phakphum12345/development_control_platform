# WP00-A — Live Repository Inventory and PR Reconciliation (2026-12-05)

**Repository:** `phakphum12345/development_control_platform`  
**Snapshot main SHA:** `7fce61318e62593371de888e08b5b676e17ee12a`  
**Main tree SHA:** `fad68aed38861796b1217e6d752b737c8e7e9c17`  
**Status:** IN_PROGRESS — refreshed snapshot; this document does not close Issue #231 or authorize merges.

## 1. Exact repository inventory

| Measure | Current value |
|---|---:|
| Recursive tree entries | 418 |
| Files | 389 |
| Directories | 29 |
| Markdown/text docs under docs/ | 98 |
| Test files under tests/ | 127 |
| Files under tools/ | 107 |
| GitHub workflow files | 11 |
| Open Issues (excluding PRs) | 37 |
| Open Pull Requests | 31 |
| Dashboard views / Code Navigator mappings | 24 |

Historical 2026-12-04 counts remain historical and are not reused as current counts.

## 2. Open Issue register

| Issue | Title | Labels | Last updated |
|---|---|---|---|
| [#165](https://github.com/phakphum12345/development_control_platform/issues/165) | WP-06: prove handle-relative Windows protection against reparse/path races | — | 2026-12-03 |
| [#166](https://github.com/phakphum12345/development_control_platform/issues/166) | WP-PSEC: obtain supported Windows target-host acceptance evidence | — | 2026-12-03 |
| [#174](https://github.com/phakphum12345/development_control_platform/issues/174) | UB-02: implement all-account tenancy and cross-tenant isolation | — | 2026-12-03 |
| [#230](https://github.com/phakphum12345/development_control_platform/issues/230) | DCP Master Delivery Program: current-main reconciliation, complete WBS and dependency graph | enhancement | 2026-12-05 |
| [#231](https://github.com/phakphum12345/development_control_platform/issues/231) | WP00-A — Refresh current-main inventory and source-to-test traceability | documentation | 2026-12-05 |
| [#232](https://github.com/phakphum12345/development_control_platform/issues/232) | WSP-01 — Identity and tenant contract integration gate | documentation | 2026-12-05 |
| [#233](https://github.com/phakphum12345/development_control_platform/issues/233) | WSP-02 — Tenant-scoped store migrations and ownership enforcement | enhancement | 2026-12-05 |
| [#234](https://github.com/phakphum12345/development_control_platform/issues/234) | WSP-03 — Gateway and Local Auth Proxy authorization coverage | enhancement | 2026-12-05 |
| [#235](https://github.com/phakphum12345/development_control_platform/issues/235) | WSP-04 — Adversarial HTTP and cross-tenant negative test suite | enhancement | 2026-12-05 |
| [#236](https://github.com/phakphum12345/development_control_platform/issues/236) | WSP-05 — Membership revocation, lease fencing and concurrency races | enhancement | 2026-12-03 |
| [#237](https://github.com/phakphum12345/development_control_platform/issues/237) | WP-06 — Windows protected bootstrap target-host acceptance (reopen) | bug | 2026-12-03 |
| [#238](https://github.com/phakphum12345/development_control_platform/issues/238) | WP-PSEC — Windows trusted runtime and target-host acceptance | bug | 2026-12-03 |
| [#239](https://github.com/phakphum12345/development_control_platform/issues/239) | RCEP — Runner enrollment, connection, collaboration and execution authority | enhancement | 2026-12-03 |
| [#240](https://github.com/phakphum12345/development_control_platform/issues/240) | WP-18 — Cross-platform Terminal OS isolation and process cleanup | bug | 2026-12-05 |
| [#241](https://github.com/phakphum12345/development_control_platform/issues/241) | IMP/BUILD/TEST — End-to-end project import, build, preview and test acceptance | enhancement | 2026-12-03 |
| [#242](https://github.com/phakphum12345/development_control_platform/issues/242) | Dashboard — Complete route, handler, permission and evidence mapping | enhancement | 2026-12-05 |
| [#243](https://github.com/phakphum12345/development_control_platform/issues/243) | OPS — Backup, restore, disaster recovery, observability, SLO and capacity | enhancement | 2026-12-03 |
| [#244](https://github.com/phakphum12345/development_control_platform/issues/244) | SEC/REL — Supply-chain, SBOM, signing, release and rollback pipeline | enhancement | 2026-12-03 |
| [#245](https://github.com/phakphum12345/development_control_platform/issues/245) | DCP Integration — Research OS, Virtual Cloud Control Center and Calendar adapters | enhancement | 2026-12-03 |
| [#246](https://github.com/phakphum12345/development_control_platform/issues/246) | WP31 — Final integration audit, release readiness and post-merge verification | enhancement | 2026-12-03 |
| [#248](https://github.com/phakphum12345/development_control_platform/issues/248) | WSP-01L — OIDC issuer/audience-bound identity and session integration | enhancement, security | 2026-12-03 |
| [#249](https://github.com/phakphum12345/development_control_platform/issues/249) | APPCTRL — Application Control Center lifecycle and end-to-end acceptance | enhancement | 2026-12-03 |
| [#250](https://github.com/phakphum12345/development_control_platform/issues/250) | ARPS — Adaptive reasoning and problem-solving workflow integration | enhancement | 2026-12-03 |
| [#251](https://github.com/phakphum12345/development_control_platform/issues/251) | RCEP-UI — Runner discovery, host preflight and explicit connection-mode acceptance | enhancement | 2026-12-03 |
| [#252](https://github.com/phakphum12345/development_control_platform/issues/252) | UXQA — Browser, accessibility, responsive and visual-regression acceptance | enhancement | 2026-12-03 |
| [#253](https://github.com/phakphum12345/development_control_platform/issues/253) | DEVX — File Explorer, Code Editor and visual Git workspace | enhancement | 2026-12-03 |
| [#254](https://github.com/phakphum12345/development_control_platform/issues/254) | FLOW — Typed Visual Workflow Builder and governed execution graph | enhancement | 2026-12-03 |
| [#255](https://github.com/phakphum12345/development_control_platform/issues/255) | DATA — Isolated Test Database and Environment Studio | enhancement, security | 2026-12-03 |
| [#256](https://github.com/phakphum12345/development_control_platform/issues/256) | OPS-UPGRADE — DCP self-test, safe upgrade, rollback and recovery point | enhancement | 2026-12-03 |
| [#257](https://github.com/phakphum12345/development_control_platform/issues/257) | EXT — Signed, permission-scoped Plugin and Adapter System | enhancement, security | 2026-12-03 |
| [#258](https://github.com/phakphum12345/development_control_platform/issues/258) | TERM-AUTHORING — Inert Command Pack Import and Visual Command Builder | enhancement, security | 2026-12-03 |
| [#259](https://github.com/phakphum12345/development_control_platform/issues/259) | QA-API-PERF — API contract, performance and bounded load testing | enhancement, security | 2026-12-03 |
| [#260](https://github.com/phakphum12345/development_control_platform/issues/260) | COLLAB — Collaboration, bug tracking and release coordination scope | enhancement | 2026-12-03 |
| [#261](https://github.com/phakphum12345/development_control_platform/issues/261) | SCALE — Multi-runner scheduling and provider adapter readiness (cloud remains disabled) | enhancement, security | 2026-12-03 |
| [#266](https://github.com/phakphum12345/development_control_platform/issues/266) | API contract parity: add runtime coverage for implemented GET /v1/runners/{id} | bug | 2026-12-04 |
| [#274](https://github.com/phakphum12345/development_control_platform/issues/274) | DCP Autonomous Repository Worker — event-driven, fenced and human-gated execution | enhancement, security | 2026-12-05 |
| [#276](https://github.com/phakphum12345/development_control_platform/issues/276) | WP-TRACE — Governed Work Item to Code/PR Traceability Engine | enhancement, security | 2026-12-05 |

## 3. Open Pull Request exact-head register

Every listed PR head was queried for the seven required branch-protection contexts. All seven required contexts were SUCCESS on the recorded exact head. Optional self-hosted Windows target-host acceptance was skipped/not configured and is not a required context or proof of target-host acceptance. A green head does not make a stale or stacked PR merge-ready.

**Classification:** 19 PRs target an older `main` base; 12 are stacked on another PR branch. No open PR is based on current main SHA `7fce61318e62593371de888e08b5b676e17ee12a`.

| PR | Title | Base class | Exact base SHA | Exact head SHA | Draft | Required checks | Review | Unresolved threads | Workflow run IDs | Disposition |
|---|---|---|---|---|---|---|---|---:|---|---|
| [#181](https://github.com/phakphum12345/development_control_platform/pull/181) | feat(application-control): define typed application control contracts | STALE_MAIN | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `af92d59c20d852f11d89f479972eb741761970fd` | no | 7/7 PASS | DISMISSED | 0 | `47473419335, 47473419301, 47473419307` | REVIEW_RESET — latest review dismissed |
| [#184](https://github.com/phakphum12345/development_control_platform/pull/184) | docs(wsp): inventory Gateway stores and define tenancy migration gates | STACKED → #218 | `9417185a3e86a87add66543c4be04f43cb52708e` | `3b48bf44dcc0f0cf610e57535a2b423ac27234b0` | no | 7/7 PASS | APPROVED | 0 | `47484941718, 47484941725, 47484941713` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#185](https://github.com/phakphum12345/development_control_platform/pull/185) | feat(wsp): add read-only persistence inventory diagnostic | STACKED → #184 | `3b48bf44dcc0f0cf610e57535a2b423ac27234b0` | `5c0dde7ad8c1ca511aba8212367b068fa392085b` | no | 7/7 PASS | APPROVED | 0 | `47484984568, 47484984584, 47484984496` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#186](https://github.com/phakphum12345/development_control_platform/pull/186) | docs(identity): define canonical tenant authority and trusted issuer context | STACKED → #184 | `3b48bf44dcc0f0cf610e57535a2b423ac27234b0` | `736b7e31787d575b32b11835777cfc158a5a5229` | no | 7/7 PASS | APPROVED | 0 | `47485024949, 47485024936, 47485024951` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#187](https://github.com/phakphum12345/development_control_platform/pull/187) | feat(wsp): add verified SQLite backup and restore rehearsal | STACKED → #185 | `5c0dde7ad8c1ca511aba8212367b068fa392085b` | `5383dbc48411f8423eb3d50dd9ea7e2b0666fe95` | no | 7/7 PASS | APPROVED | 0 | `47485065620, 47485065629, 47485065707` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#188](https://github.com/phakphum12345/development_control_platform/pull/188) | feat(auth): bind OIDC issuer and audience in trusted identity assertions | STALE_MAIN | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `6efd2e67f13fc6577150044fea35b3c7f301cde2` | no | 7/7 PASS | DISMISSED | 2 | `47485791766, 47485791762, 47485791738` | BLOCKED — 2 unresolved review thread(s) |
| [#190](https://github.com/phakphum12345/development_control_platform/pull/190) | docs(wsp): define identity persistence and safe migration gates | STALE_MAIN | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `c85b5a746951c314718641ae9c75826ffc6fb50c` | no | 7/7 PASS | DISMISSED | 3 | `47484662435, 47484662464, 47484662415` | BLOCKED — 3 unresolved review thread(s) |
| [#192](https://github.com/phakphum12345/development_control_platform/pull/192) | feat(wsp): add synthetic identity schema migrations and adversarial tests | STALE_MAIN | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `dfc4d4ec5c58c131bcad8af89ed746982c829fec` | no | 7/7 PASS | APPROVED | 0 | `47473438243, 47473438232, 47473438340` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#195](https://github.com/phakphum12345/development_control_platform/pull/195) | feat(wsp): add tenant-scoped authorization policy primitives | STALE_MAIN | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `68d312c8216817a3642a1d959b396c199fada0e5` | no | 7/7 PASS | APPROVED | 0 | `47473447055, 47473447126, 47473447089` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#196](https://github.com/phakphum12345/development_control_platform/pull/196) | WSP-01B: Bind OIDC sessions to verified issuer | STALE_MAIN | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `05567dc81dd1f24cf6f7baf653374cc87ae1c57e` | no | 7/7 PASS | APPROVED | 0 | `47473451589, 47473451627, 47473451717` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#199](https://github.com/phakphum12345/development_control_platform/pull/199) | feat(runner): add fail-closed RCEP-1 status and mode selector | STALE_MAIN | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `4b99b62b713fa2eecc8dd3b05d00911f3747896a` | no | 7/7 PASS | APPROVED | 0 | `47473458956, 47473458954, 47473459015, 47473458946` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#200](https://github.com/phakphum12345/development_control_platform/pull/200) | docs(product): reconcile master specification on current main | STALE_MAIN | `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | `f93b7abe31ceccf5339b6c468c443e49c6cdf5a8` | no | 7/7 PASS | DISMISSED | 0 | `47473637127, 47473637192, 47473637186` | REVIEW_RESET — latest review dismissed |
| [#204](https://github.com/phakphum12345/development_control_platform/pull/204) | feat(runner): report authenticated read-only host preflight status | STACKED → #199 | `dddc5add5869556822071b4b5f880fa71868fed9` | `3606a395381123512455dfda17ad9d394ffd643f` | yes | 7/7 PASS | APPROVED | 0 | `46807407317, 46807407340, 46807407293, 46807407309` | DRAFT — rebase and complete review |
| [#206](https://github.com/phakphum12345/development_control_platform/pull/206) | feat(arps): add versioned task contract and authority validation | STALE_MAIN | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `5d6aea54c20d90dfb1e1c68a7836e3222fcf9124` | no | 7/7 PASS | DISMISSED | 0 | `47486177384, 47486177390, 47486177388` | REVIEW_RESET — latest review dismissed |
| [#207](https://github.com/phakphum12345/development_control_platform/pull/207) | feat(arps): add diagnosis and alternative strategy proposals | STACKED → #206 | `5d6aea54c20d90dfb1e1c68a7836e3222fcf9124` | `9eaffbf4e31f8decf94560dbc090ce9e53986c79` | no | 7/7 PASS | APPROVED | 0 | `47486295573, 47486295542, 47486295524` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#208](https://github.com/phakphum12345/development_control_platform/pull/208) | feat(arps): add evidence-based strategy evaluation | STACKED → #207 | `9eaffbf4e31f8decf94560dbc090ce9e53986c79` | `4620fbf7dd4002d9baaa2dd2b25cb712ef2b0866` | no | 7/7 PASS | APPROVED | 0 | `47486363964, 47486363986, 47486363939` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#209](https://github.com/phakphum12345/development_control_platform/pull/209) | feat(arps): add bounded experiments and anti-loop safeguards | STACKED → #208 | `4620fbf7dd4002d9baaa2dd2b25cb712ef2b0866` | `8ca72641305d90084c397f7c59a0dd9926f33629` | no | 7/7 PASS | APPROVED | 0 | `47486625768, 47486625292, 47486625323` | APPROVED ON PRIOR HEAD — revalidate after rebase |
| [#214](https://github.com/phakphum12345/development_control_platform/pull/214) | docs(architecture): define unified execution coordinator and repository delivery order | STALE_MAIN | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `c30a14e87484f4959b580fc0d7653a54924db8df` | no | 7/7 PASS | DISMISSED | 0 | `47521167841, 47521167839, 47521167863, 47521167837` | REVIEW_RESET — latest review dismissed |
| [#217](https://github.com/phakphum12345/development_control_platform/pull/217) | integration(psec): reconcile trusted runtime with completed WP-06 | STALE_MAIN | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `ee62976a3866ecb3c586ab18ff33709d84e0fc8e` | yes | 7/7 PASS | DISMISSED | 0 | `47071643341, 47071643156, 47071643565, 47071643184` | REVIEW_RESET — latest review dismissed |
| [#218](https://github.com/phakphum12345/development_control_platform/pull/218) | feat(identity): bring WSP-01A contracts onto current main | STALE_MAIN | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `9417185a3e86a87add66543c4be04f43cb52708e` | no | 7/7 PASS | NONE | 0 | `47482385503, 47482385483, 47482385564` | NO REVIEW — rebase and obtain review |
| [#219](https://github.com/phakphum12345/development_control_platform/pull/219) | feat(identity): add explicit WSP-01B SQLite migration foundation | STACKED → #218 | `9417185a3e86a87add66543c4be04f43cb52708e` | `55cd4eeacd57b74d950fdceea1a51a714987b3ba` | no | 7/7 PASS | NONE | 0 | `47483880939, 47483881014, 47483881019` | NO REVIEW — rebase and obtain review |
| [#222](https://github.com/phakphum12345/development_control_platform/pull/222) | feat(identity): resolve verified identities and provision personal tenants | STACKED → #219 | `55cd4eeacd57b74d950fdceea1a51a714987b3ba` | `3490c5ac72198a85ff2662cf8ea3b382743d78f0` | no | 7/7 PASS | NONE | 0 | `47485235629, 47485235656, 47485235663` | NO REVIEW — rebase and obtain review |
| [#223](https://github.com/phakphum12345/development_control_platform/pull/223) | feat(identity): add database-backed tenant authorization | STACKED → #222 | `3490c5ac72198a85ff2662cf8ea3b382743d78f0` | `e3de0374a72e76a8acb1b7306440ce1c96778215` | no | 7/7 PASS | NONE | 0 | `47485274273, 47485274316, 47485274336` | NO REVIEW — rebase and obtain review |
| [#224](https://github.com/phakphum12345/development_control_platform/pull/224) | docs(identity): add WSP-01D resource ownership inventory and tenant migration plan | STACKED → #223 | `e3de0374a72e76a8acb1b7306440ce1c96778215` | `41aabbdf1c939e172d95874658157c6584961a63` | yes | 7/7 PASS | NONE | 0 | `47485311788, 47485311749, 47485311737` | DRAFT — rebase and complete review |
| [#225](https://github.com/phakphum12345/development_control_platform/pull/225) | docs(dcp): add master engineering and security governance baseline | STALE_MAIN | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `0ab770e87196825a4c3a938ba88d0e89fd3a7ac3` | yes | 7/7 PASS | NONE | 0 | `47179598028, 47179597951, 47179597943` | DRAFT — rebase and complete review |
| [#226](https://github.com/phakphum12345/development_control_platform/pull/226) | docs(security): define secrets, data lifecycle, worker trust and leases | STALE_MAIN | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12` | yes | 7/7 PASS | NONE | 0 | `47175546838, 47175546758, 47175546552` | DRAFT — rebase and complete review |
| [#227](https://github.com/phakphum12345/development_control_platform/pull/227) | docs(platform): specify runner, provider, API, service and artifact contracts | STALE_MAIN | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `20ef90338169a58ea04a8e863cb8e7ec75ac1580` | yes | 7/7 PASS | NONE | 0 | `47175553719, 47175553588, 47175553533` | DRAFT — rebase and complete review |
| [#228](https://github.com/phakphum12345/development_control_platform/pull/228) | docs(ops): add release, recovery, observability and governance policies | STALE_MAIN | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `1d1b0c67b21433ed4d3c2675f38f11a5d457f299` | yes | 7/7 PASS | NONE | 0 | `47175565875, 47175565932, 47175565871` | DRAFT — rebase and complete review |
| [#229](https://github.com/phakphum12345/development_control_platform/pull/229) | docs(identity): define tenant migration, Gateway enforcement and acceptance | STALE_MAIN | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `7554c8f10a3bbbe6b0640baab0c820aa145fa4a6` | yes | 7/7 PASS | NONE | 0 | `47176046008, 47176045949, 47176046050` | DRAFT — rebase and complete review |
| [#272](https://github.com/phakphum12345/development_control_platform/pull/272) | docs(wp00): add current-main inventory tranche for issue 231 | STALE_MAIN | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `3adc2ef4694dff8b4069d6ae18e00f94855cc444` | yes | 7/7 PASS | NONE | 0 | `47486750457, 47486750466, 47486750548` | DRAFT — rebase and complete review |
| [#275](https://github.com/phakphum12345/development_control_platform/pull/275) | docs(automation): define autonomous repository worker architecture | STALE_MAIN | `c47564aea53fa0e3f87c3161a3103783365eeec0` | `0d974a68bd1fe8f6b32c3b60b1e470aa9a504356` | yes | 7/7 PASS | NONE | 0 | `47520981068, 47520981037, 47520981061, 47520981036` | DRAFT — rebase and complete review |

### Review reconciliation summary

- APPROVED on previously reviewed heads: 12 PRs (#184, #185, #186, #187, #192, #195, #196, #199, #204, #207, #208, #209). Revalidate after rebase.
- DISMISSED / review reset required: 7 PRs (#181, #188, #190, #200, #206, #214, #217).
- No review submission recorded: 12 PRs (#218, #219, #222, #223, #224, #225, #226, #227, #228, #229, #272, #275).
- Five unresolved review threads remain: PR #188 has 2; PR #190 has 3. These are blockers and must be addressed, not merely dismissed.
- No duplicate PR is declared solely from titles. File-level overlap and dependency ownership must be reconciled before superseding any remaining PR.

### Stacked dependency lineages

- WSP: #218 → #184 → (#185, #186) → #187; separately #218 → #219 → #222 → #223 → #224.
- RCEP: #199 → #204. The recorded #204 base SHA must be checked against the current #199 branch head before replay.
- ARPS: #206 → #207 → #208 → #209.
- Rebase parents first, then children in dependency order.

## 4. Current-main CI provenance and artifacts

The merged PR #281 head and current main have the same Git tree SHA `fad68aed38861796b1217e6d752b737c8e7e9c17`, so its validation artifact describes the exact source tree now on main:

- Validate Control Plane run: `47522288087`, head `b1558633b67d78c531ca9ed87f7f210cf4fcee07`.
- Test inventory artifact: `15932749703` (`dcp-test-inventory-b1558633b67d78c531ca9ed87f7f210cf4fcee07`).
- DCP CEEP Continuous Audit run: `47522288066`.
- CEEP evidence artifact: `15933073109` (`dcp-ceep-audit-evidence-b1558633b67d78c531ca9ed87f7f210cf4fcee07`).
- PR #281 merged to main as `7fce61318e62593371de888e08b5b676e17ee12a`; post-merge push did not trigger Pages deployment because #281 removed the push trigger.
- PR #273, #279, #280 and #281 are merged. PR #277 and #278 are superseded/closed; PR #262 was closed after its current-main successor #279 merged.

## 5. Dashboard / API / action source trace — Work Playlist addition

| Surface | Source / handler | Authority | State | Evidence |
|---|---|---|---|---|
| Dashboard tab | `dashboard/index.html` — `data-tab="work-playlist"` | Static view only | Browser view | Dashboard contract test |
| Code Navigator | `CODE_NAV_MAPPINGS` entry `work-playlist` | Metadata only | 24 views mapped | `tests/test_dashboard_contract.py` |
| Live Issues | `dashboard/work-playlist.js` — GitHub REST `GET /issues?state=all` | Public read-only API | Refreshed in memory | `tests/work_playlist.test.cjs` |
| Live PRs | `dashboard/work-playlist.js` — GitHub REST `GET /pulls?state=open` | Public read-only API | Refreshed in memory | `tests/work_playlist.test.cjs` |
| Queue checkpoint | Browser `localStorage` | Browser-local only | Mode, selected issue, cursor, review marks | Node browser harness |
| Play / Pause / Resume / Stop / Next | Planner callbacks in `dashboard/work-playlist.js` | No repository write or execution authority | Manual planner progression | Node tests |
| Mark reviewed | Local browser state only | No Issue/PR mutation | Per-browser review mark | Node tests |

The Work Playlist does **not** call a DCP Gateway route, does not use an authenticated tenant API, and does not create/modify Issues, branches or PRs. It does not run code, invoke a Runner, deploy, or merge. `READY` requires the explicit `dcp:automation-ready` label; `PLANNABLE` is a human-review lane for acceptance criteria with closed dependencies. The checkpoint is browser-local and does not synchronize across devices.

## 6. Merged delivery checkpoints

- PR #273 — Linux terminal descendant cleanup; merged commit `d4a3a3e4b72dbea9f8aee5106fb91f9cc92ba6a5`; post-merge required checks passed.
- PR #279 — CEEP continuous audit workflow; merged commit `3fa264818c68e34112aa3085e47f0267413619e0`; post-merge checks passed.
- PR #280 — Work Playlist planner MVP; merged commit `88feb60dc2b38a049a9f40969d03cfa833c98f36`; post-merge required checks passed.
- PR #281 — Pages deployment manual-confirmation gate; merged commit `7fce61318e62593371de888e08b5b676e17ee12a`; removes automatic push-to-main Pages deployment and requires `workflow_dispatch` with `confirm_deployment=true`.
- The existing Pages site from the automatic deployment triggered by PR #280 remains live at `https://phakphum12345.github.io/development_control_platform/`. It was not unpublished. No further deployment was initiated.

## 7. Remaining WP00-A acceptance gaps

1. Complete the route × HTTP method × authn/authz × tenant/resource ownership × store × audit × test × evidence matrix for every Gateway and Local Auth Proxy route.
2. Complete the Dashboard DOM action × event handler × API × server route × permission × evidence matrix for all 24 views, not only Work Playlist.
3. Map every production module to source entry points, tests, workflows and runtime evidence; current tree counts are not full module acceptance.
4. Rebase all 31 open PRs onto current main or their refreshed parent branches; re-run all seven required contexts on the new exact heads.
5. Resolve PR #188/#190 review findings; obtain fresh review for dismissed/no-review PRs; revalidate old approvals after rebase.
6. Reconcile all Issue↔PR links, duplicates, dependency edges, and issue acceptance criteria. Keep Issues open until their acceptance evidence and qualifying PR merge.
7. Reconcile WP00A source inventory before starting Worker Phase 1.

## 8. Worker sequencing and safety boundary

- #274 remains open; #275 is a stale Draft architecture PR and must be rebased/reviewed.
- Phase 0 architecture and threat model must be accepted before Phase 1 dry-run Worker.
- Phase 1 must remain read-only and use the existing #267 planner and #214 coordinator; no competing orchestrator.
- Phase 2 branch authoring / Draft PR creation remains a separate approval gate. No secrets, credentials, GitHub write permissions, branch protection, database schema, cloud provisioning, Runner enrollment or Terminal execution authority is enabled by this inventory.
- Do not close #231 until all WP00-A acceptance gaps above are satisfied.

## 9. Snapshot integrity

This is a new 2026-12-05 snapshot. It does not overwrite the historical 2026-12-04 inventory. PR run IDs and head/base SHAs are recorded as observed; if any head moves, its check/review evidence is invalidated and must be refreshed.


## 2026-12-06 live refresh — all 32 open PRs

**Repository baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`. This register was refreshed from GitHub on 2026-12-06 after PR #282's route-ownership evidence commit. Head/base SHAs, draft/mergeability, review submissions, inline threads and PR-triggered workflow runs were individually queried. It supersedes older open-PR counts and dispositions in this document; historical snapshots above remain historical.

| PR | Exact head SHA | Base branch @ SHA | Draft | Mergeable | Review submission | Unresolved threads | Workflow runs (IDs) |
|---:|---|---|---|---|---|---:|---|
| #282 | `b04d079fd8a50d7784474ec0f8e9d86f67f67e04` | `main` @ `7fce61318e62593371de888e08b5b676e17ee12a` | Draft | true | none | 0 | Validate running; CEEP/Local-first/Recovery success — 47647204957, 47647204916, 47647204944, 47647204890 |
| #283 | `ffba909677273f3b56cfcde3e452f524aab2e625` | `main` @ `7fce61318e62593371de888e08b5b676e17ee12a` | Ready | true | none | 0 | 4/4 success — 47526027679, 47526027690, 47526027699, 47526027739 |
| #275 | `0d974a68bd1fe8f6b32c3b60b1e470aa9a504356` | `main` @ `c47564aea53fa0e3f87c3161a3103783365eeec0` | Draft | true | none | 0 | 4/4 success — 47520981068, 47520981037, 47520981061, 47520981036 |
| #214 | `c30a14e87484f4959b580fc0d7653a54924db8df` | `main` @ `c47564aea53fa0e3f87c3161a3103783365eeec0` | Ready | true | DISMISSED | 0 | 4/4 success — 47521167841, 47521167839, 47521167863, 47521167837 |
| #223 | `e3de0374a72e76a8acb1b7306440ce1c96778215` | `work/wsp-01c-identity-resolver-after-01b-v2` @ `3490c5ac72198a85ff2662cf8ea3b382743d78f0` | Ready | true | none | 0 | 3/3 success — 47485274273, 47485274316, 47485274336 |
| #222 | `3490c5ac72198a85ff2662cf8ea3b382743d78f0` | `work/wsp-01b-identity-migrations-b805b4` @ `55cd4eeacd57b74d950fdceea1a51a714987b3ba` | Ready | true | none | 0 | 3/3 success — 47485235629, 47485235656, 47485235663 |
| #224 | `41aabbdf1c939e172d95874658157c6584961a63` | `work/wsp-01c-tenant-authorization-after-resolver-v2` @ `e3de0374a72e76a8acb1b7306440ce1c96778215` | Draft | true | none | 0 | 3/3 success — 47485311788, 47485311749, 47485311737 |
| #219 | `55cd4eeacd57b74d950fdceea1a51a714987b3ba` | `work/wsp-identity-integration-b805b4` @ `9417185a3e86a87add66543c4be04f43cb52708e` | Ready | true | none | 0 | 3/3 success — 47483880939, 47483881014, 47483881019 |
| #209 | `8ca72641305d90084c397f7c59a0dd9926f33629` | `feat/arps-3-evidence-based-strategy-evaluation` @ `4620fbf7dd4002d9baaa2dd2b25cb712ef2b0866` | Ready | true | APPROVED | 0 | 3/3 success — 47486625768, 47486625292, 47486625323 |
| #208 | `4620fbf7dd4002d9baaa2dd2b25cb712ef2b0866` | `feat/arps-2-diagnosis-strategy-proposals` @ `9eaffbf4e31f8decf94560dbc090ce9e53986c79` | Ready | true | APPROVED | 0 | 3/3 success — 47486363964, 47486363986, 47486363939 |
| #207 | `9eaffbf4e31f8decf94560dbc090ce9e53986c79` | `feat/arps-1-task-contract-schema` @ `5d6aea54c20d90dfb1e1c68a7836e3222fcf9124` | Ready | true | APPROVED | 0 | 3/3 success — 47486295573, 47486295542, 47486295524 |
| #218 | `9417185a3e86a87add66543c4be04f43cb52708e` | `main` @ `c47564aea53fa0e3f87c3161a3103783365eeec0` | Ready | true | none | 0 | 3/3 success — 47482385503, 47482385483, 47482385564 |
| #206 | `5d6aea54c20d90dfb1e1c68a7836e3222fcf9124` | `main` @ `c47564aea53fa0e3f87c3161a3103783365eeec0` | Ready | true | DISMISSED | 0 | 3/3 success — 47486177384, 47486177390, 47486177388 |
| #196 | `05567dc81dd1f24cf6f7baf653374cc87ae1c57e` | `main` @ `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | Ready | true | APPROVED | 0 | 3/3 success — 47473451589, 47473451627, 47473451717 |
| #195 | `68d312c8216817a3642a1d959b396c199fada0e5` | `main` @ `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | Ready | true | APPROVED | 0 | 3/3 success — 47473447055, 47473447126, 47473447089 |
| #192 | `dfc4d4ec5c58c131bcad8af89ed746982c829fec` | `main` @ `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | Ready | true | APPROVED | 0 | 3/3 success — 47473438243, 47473438232, 47473438340 |
| #229 | `7554c8f10a3bbbe6b0640baab0c820aa145fa4a6` | `main` @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | Draft | true | none | 0 | 3/3 success — 47176046008, 47176045949, 47176046050 |
| #228 | `1d1b0c67b21433ed4d3c2675f38f11a5d457f299` | `main` @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | Draft | true | none | 0 | 3/3 success — 47175565875, 47175565932, 47175565871 |
| #227 | `20ef90338169a58ea04a8e863cb8e7ec75ac1580` | `main` @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | Draft | true | none | 0 | 3/3 success — 47175553719, 47175553588, 47175553533 |
| #226 | `2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12` | `main` @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | Draft | true | none | 0 | 3/3 success — 47175546838, 47175546758, 47175546552 |
| #225 | `0ab770e87196825a4c3a938ba88d0e89fd3a7ac3` | `main` @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | Draft | true | none | 0 | 3/3 success — 47179598028, 47179597951, 47179597943 |
| #200 | `f93b7abe31ceccf5339b6c468c443e49c6cdf5a8` | `main` @ `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | Ready | true | DISMISSED | 0 | 3/3 success — 47473637127, 47473637192, 47473637186 |
| #217 | `ee62976a3866ecb3c586ab18ff33709d84e0fc8e` | `main` @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | Draft | false | DISMISSED | 0 | 4/4 success — 47071643341, 47071643156, 47071643565, 47071643184 |
| #181 | `af92d59c20d852f11d89f479972eb741761970fd` | `main` @ `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | Ready | false | DISMISSED | 0 | 3/3 success — 47473419335, 47473419301, 47473419307 |
| #204 | `3606a395381123512455dfda17ad9d394ffd643f` | `feat/rcep-1-runner-status-selector` @ `dddc5add5869556822071b4b5f880fa71868fed9` | Draft | true | APPROVED | 0 | 4/4 success — 46807407317, 46807407340, 46807407293, 46807407309 |
| #199 | `4b99b62b713fa2eecc8dd3b05d00911f3747896a` | `main` @ `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | Ready | false | APPROVED | 0 | 4/4 success — 47473458956, 47473458954, 47473459015, 47473458946 |
| #190 | `c85b5a746951c314718641ae9c75826ffc6fb50c` | `main` @ `c47564aea53fa0e3f87c3161a3103783365eeec0` | Ready | true | DISMISSED + COMMENTED | 3 | 3/3 success — 47484662435, 47484662464, 47484662415 |
| #188 | `6efd2e67f13fc6577150044fea35b3c7f301cde2` | `main` @ `c47564aea53fa0e3f87c3161a3103783365eeec0` | Ready | true | DISMISSED + COMMENTED | 2 | 3/3 success — 47485791766, 47485791762, 47485791738 |
| #184 | `3b48bf44dcc0f0cf610e57535a2b423ac27234b0` | `work/wsp-identity-integration-b805b4` @ `9417185a3e86a87add66543c4be04f43cb52708e` | Ready | true | APPROVED | 0 | 3/3 success — 47484941718, 47484941725, 47484941713 |
| #187 | `5383dbc48411f8423eb3d50dd9ea7e2b0666fe95` | `feat/wsp-01b-readonly-store-diagnostics` @ `5c0dde7ad8c1ca511aba8212367b068fa392085b` | Ready | true | APPROVED | 0 | 3/3 success — 47485065620, 47485065629, 47485065707 |
| #186 | `736b7e31787d575b32b11835777cfc158a5a5229` | `feat/wsp-01b-storage-inventory` @ `3b48bf44dcc0f0cf610e57535a2b423ac27234b0` | Ready | true | APPROVED | 0 | 3/3 success — 47485024949, 47485024936, 47485024951 |
| #185 | `5c0dde7ad8c1ca511aba8212367b068fa392085b` | `feat/wsp-01b-storage-inventory` @ `3b48bf44dcc0f0cf610e57535a2b423ac27234b0` | Ready | true | APPROVED | 0 | 3/3 success — 47484984568, 47484984584, 47484984496 |

### Aggregate review and check disposition

- 32 open PRs: 12 have an APPROVED review submission; 7 have at least one DISMISSED submission; 13 have no review submission. PR #188 and #190 additionally have COMMENTED submissions and respectively 2 and 3 **unresolved, non-outdated** inline review threads. Do not count a dismissed review as approval.
- 5 unresolved inline threads are concentrated on #188 (P2 Cloud Runner read-role restriction; P3 IPv6 loopback/server bind mismatch) and #190 (SQLite foreign-key enforcement; quarantined-principal denial; one-personal-tenant uniqueness). They remain unresolved at the exact heads listed above.
- All queried PR heads except #282 have their observed PR-triggered workflow runs completed successfully (3–4 workflows per head, depending on the branch's workflow triggers). PR #282's new head `b04d079fd8a50d7784474ec0f8e9d86f67f67e04` has CEEP, Local-first and Recovery SUCCESS; Validate run `47647204957` is still IN_PROGRESS at this snapshot. The optional self-hosted Windows runner job is SKIPPED by its manual-only gate and is not counted as PASS.
- Workflow success is a workflow-level observation. The required-check gate still requires the exact required status contexts on the exact current head, resolved review threads, independent approval and H3. Do not infer merge eligibility from this table alone.

### Base and dependency reconciliation

- Only #282 and #283 currently target the observed current main SHA directly.
- Main-based PRs whose base SHA is older than current main require explicit sync/rebase-forward and fresh exact-head checks before merge consideration. Never force-push or retarget blindly.
- Stacked chains must be preserved and reviewed in dependency order: identity #218 → #219 → #222 → #223 → #224; ARPS #206 → #207 → #208 → #209; WSP storage/inventory #184 → #185/#186 → #187; Runner UI #199 → #204. #275/#214 are overlapping Worker/Coordinator architecture proposals and must be reconciled with #226 before implementation is duplicated.
- #217, #181 and #199 currently report `mergeable=false`; investigate their merge-base/conflict state before any integration attempt.
- #188 and #190 remain blocked by unresolved review threads. #283 has no submitted review and its Codex review attempt failed due usage limits; it is not independently approved. #282 remains Draft and has no submitted review on its current head.

**Disposition:** No PR was merged, closed, retargeted, rebased, force-pushed, or promoted from Draft in this audit. No branch-protection or permission change was made.
