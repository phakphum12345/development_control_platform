# WP00-A Live Inventory Snapshot — 2026-12-04

**Purpose:** First auditable inventory tranche for Issue [#231](https://github.com/phakphum12345/development_control_platform/issues/231), under program [#230](https://github.com/phakphum12345/development_control_platform/issues/230).  
**Exact source baseline:** `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`.  
**Snapshot method:** GitHub REST recursive tree (`truncated=false`), open issues endpoint, open pull requests endpoint, and exact-SHA workflow-run lookup.  
**State:** IN_PROGRESS. This is a dated metadata snapshot, not final WP00-A acceptance.

## 1. Repository tree inventory

| Measure | Count |
|---|---:|
| Recursive tree entries | 410 |
| Files | 381 |
| Directories | 29 |
| Files under `docs/` | 94 |
| Files under `tests/` | 125 |
| Files under `tools/` | 107 |
| Workflow files under `.github/workflows/` | 10 |

The recursive tree response was complete (`truncated=false`). These are path counts only. They do not prove Python test discovery, runtime execution, route coverage, production readiness, or target-host acceptance.

The 10 workflow files at this baseline are:
- `.github/workflows/cloud-gateway-live-smoke.yml`
- `.github/workflows/cross-platform-recovery.yml`
- `.github/workflows/dcp-automation-controller.yml`
- `.github/workflows/deploy-pages.yml`
- `.github/workflows/local-first-emulator.yml`
- `.github/workflows/macos-cloud-runner.yml`
- `.github/workflows/package-release.yml`
- `.github/workflows/static.yml`
- `.github/workflows/validate-control-plane.yml`
- `.github/workflows/windows-psec-host-acceptance.yml`

## 2. Exact-main CI evidence

PR #267 (read-only DCP Automation Controller) merged as `a2213b3d6bb4ee23abe19040c7b00fddd3447127`.

PR #267 merged as `a2213b3d6bb4ee23abe19040c7b00fddd3447127`; PR #268 then added the Linux Bubblewrap PID-1 descendant-cleanup correction, and PR #247 merged the refreshed audit/WBS. The verified current main SHA is `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`. Post-merge push runs for this exact current SHA:
- Validate Control Plane — run `47317755522` — SUCCESS.
- Local-first Minimal Emulator — run `47317755502` — SUCCESS.
- Cross-platform Recovery Acceptance — run `47317755552` — SUCCESS.

PR #268's Ubuntu host acceptance passed 5/5 for the specific Linux process-cleanup regression; this is not full WP-18 cross-platform acceptance. The optional self-hosted Windows acceptance was skipped in the earlier PR evidence and is not target-host PASS evidence. The Automation Controller is read-only planning only; it does not execute issue work or create code changes. At its prior queue snapshot, 35 open issues were untriaged and zero had the explicit `dcp:automation-ready` label.

Active ruleset observed: `protect-main-required-ci`, ID `27894637`, enforcement `active`. Required contexts and review-thread resolution must be re-fetched for every PR action; this snapshot does not assert that any candidate PR satisfies them.

## 3. Open issue register

The open issues endpoint returned **35 open Issues** (pull requests excluded). Issue IDs:
`#165, #166, #174, #230–#246, #248–#261, #266`.

Delivery order from the current WBS:
1. **#231 WP00-A** — exact-main source/API/Dashboard/test/workflow inventory and PR reconciliation (ACTIVE; this issue).
2. **#232 WSP-01** — canonical identity and tenant contract integration.
3. **#233 WSP-02** — tenant-scoped stores and ownership enforcement.
4. **#234 WSP-03** — Gateway and Local Auth Proxy authorization.
5. **#235 WSP-04** — adversarial cross-tenant HTTP tests.
6. **#236 WSP-05** — revocation, lease fencing and concurrency races.
7. **#237/#238** — Windows protected bootstrap and PSEC target-host acceptance.
8. **#239 RCEP** — Runner enrollment/connection/execution authority.
9. **#240 WP-18** — cross-platform OS isolation; Terminal templates remain disabled until host acceptance.
10. **#241–#245** — import/build/test, Dashboard mapping, operations, supply chain/release and cross-repository adapters.
11. **#246 WP31** — final integration and release audit.
12. **#248–#261** — additional identity, product, UX, developer workflow, data, extension, performance, collaboration and scale workstreams.
13. **#266** — targeted runtime HTTP coverage for existing `GET /v1/runners/{id}`; dependency-linked to #231 and #234.

The sequence is dependency-driven, not simply ascending issue number. #232 must not be treated as accepted until #231 is complete; execution/Runner enablement remains gated by identity, store ownership, route authorization, adversarial tests, revocation/fencing and OS isolation.

## 4. Open pull request register — exact observed head/base

The open PR endpoint returned **38 open pull requests**. The following records preserve the observed branch, base ref, base SHA and head SHA. This table is a metadata register, not a claim that checks are current or that the PRs are mergeable.

| PR | Scope (short title) | Base ref | Base SHA | Head SHA | Draft |
|---:|---|---|---|---|---|
| #264 | WP00-A Gateway/Proxy/Dashboard/test traceability | `docs/current-main-audit-wbs-20261204` | `8099281286823ffa0d46b64c50a5bd993c9fe775` | `452847849d5b0261deecab07db331b1c3e15ec05` | yes |
| #262 | CEEP continuous audit workflow | `main` | `5e5ffc9f6d8546551dd557d70b25446135ff8b2f` | `d6da12f2b4166399a6030e83b7b1c5309643842e` | yes |
| #229 | Identity migration/Gateway authorization design | `main` | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `7554c8f10a3bbbe6b0640baab0c820aa145fa4a6` | yes |
| #228 | Operations/release/recovery governance docs | `main` | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `1d1b0c67b21433ed4d3c2675f38f11a5d457f299` | yes |
| #227 | Runner/provider/API/service/artifact contracts | `main` | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `20ef90338169a58ea04a8e863cb8e7ec75ac1580` | yes |
| #226 | Secrets/data lifecycle/worker trust/leases docs | `main` | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12` | yes |
| #225 | Master engineering/security governance docs | `main` | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `0ab770e87196825a4c3a938ba88d0e89fd3a7ac3` | yes |
| #224 | Resource ownership inventory | `work/wsp-01c-tenant-authorization-after-resolver-v2` | `606ec8815e592b452d78944611a5977b2119bae1` | `fe065d8aa0721a8389935e75900ceba59b352504` | yes |
| #223 | Database-backed tenant authorization | `work/wsp-01c-identity-resolver-after-01b-v2` | `951cf438ef34924bae684e60124f145bb2d76581` | `606ec8815e592b452d78944611a5977b2119bae1` | yes |
| #222 | Verified identity resolver/personal tenant | `work/wsp-01b-identity-migrations-b805b4` | `3c6c1ae961401d3516ef910e3d44b82747f98b92` | `951cf438ef34924bae684e60124f145bb2d76581` | yes |
| #219 | SQLite identity migration foundation | `main` | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `6997d6e9490583eea075aa0bba9aeba6e6faa522` | yes |
| #218 | WSP-01A identity contracts | `main` | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `147a602387e243551f7ac82e3b389538b3a02a34` | yes |
| #217 | PSEC trusted runtime integration | `main` | `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | `ee62976a3866ecb3c586ab18ff33709d84e0fc8e` | yes |
| #214 | Unified execution coordinator architecture | `main` | `249560f1b8a63c1c7f50609149898453afe43eb5` | `ab8becbabc2bda74b51b8950b4941967002910d2` | yes |
| #211 | Current-main implementation/remediation docs | `main` | `249560f1b8a63c1c7f50609149898453afe43eb5` | `1087fe319882de20e24befe0e8d07d19bd6e700e` | yes |
| #209 | ARPS bounded experiments/anti-loop safeguards | `feat/arps-3-evidence-based-strategy-evaluation` | `eaa0a7a16b474b7ee199d0c14d6672c521d03e2b` | `771c01f40d34f1c40c99bcdc6e4bd9e5998ceb9a` | no |
| #208 | ARPS evidence-based strategy evaluation | `feat/arps-2-diagnosis-strategy-proposals` | `ec049de12ccd89a3601f81b51d199b77b32415db` | `eaa0a7a16b474b7ee199d0c14d6672c521d03e2b` | no |
| #207 | ARPS diagnosis/strategy proposals | `feat/arps-1-task-contract-schema` | `c2989f2b85b985a6c0f6637f89a442cac340041d` | `ec049de12ccd89a3601f81b51d199b77b32415db` | no |
| #206 | ARPS task contract/authority validation | `main` | `b7276bcf01558539b35d9159ee45bbabf83b075a` | `209a7cc57f530fb2971e54e538d0511c87d3fb84` | no |
| #205 | ARPS adaptive reasoning design | `main` | `b7276bcf01558539b35d9159ee45bbabf83b075a` | `50722d9635b976ccbcfe7ea66f96850d7e5455de` | no |
| #204 | Runner host preflight status | `feat/rcep-1-runner-status-selector` | `dddc5add5869556822071b4b5f880fa71868fed9` | `3606a395381123512455dfda17ad9d394ffd643f` | yes |
| #203 | Fresh canonical membership authorization | `feat/wsp-01c-identity-resolver-dependent-20261201` | `2e1adcde7327c9e4403aa6a30631d74dbe054f6a` | `70e8f86686002013d3b3edd6bae3f2ee55ad9556` | yes |
| #202 | Identity resolver/personal tenant (older candidate) | `feat/wsp-01c-synthetic-identity-migrations-main` | `9d1cfc0f1ed74ca34e4057150e96adf66eb32ec4` | `e2d0d71dafe3f84d5b355629164cb042fa51db61` | no |
| #200 | Master product specification reconciliation | `main` | `b7276bcf01558539b35d9159ee45bbabf83b075a` | `6919b0ac41a8cca72d8242f743a461c700ce895f` | no |
| #199 | RCEP-1 status/mode selector | `main` | `b7276bcf01558539b35d9159ee45bbabf83b075a` | `3fd75b8f5306734b46aba1aca785e35363d189ac` | no |
| #198 | RCEP-0 source mapping | `main` | `249560f1b8a63c1c7f50609149898453afe43eb5` | `353bbd5adde83a2ece8ba276533974e637b0b2d5` | no |
| #196 | OIDC issuer-bound sessions | `main` | `b7276bcf01558539b35d9159ee45bbabf83b075a` | `2e3a64380597eabba4a0707bd3bd48e79c438093` | no |
| #195 | Tenant authorization policy primitives | `main` | `249560f1b8a63c1c7f50609149898453afe43eb5` | `aa05a10b73fc5aced675d3d8b56c5c8344c0b515` | no |
| #192 | Synthetic identity migrations/adversarial tests | `main` | `249560f1b8a63c1c7f50609149898453afe43eb5` | `9d1cfc0f1ed74ca34e4057150e96adf66eb32ec4` | no |
| #190 | Identity persistence/migration docs | `main` | `b7276bcf01558539b35d9159ee45bbabf83b075a` | `a04b58a32f49b9433f3245cee22586d59a75a24b` | no |
| #188 | OIDC issuer/audience trusted identity assertions | `main` | `249560f1b8a63c1c7f50609149898453afe43eb5` | `025d68a980c8e4dc005e9831dcf1f6ba6c82346d` | no |
| #187 | SQLite backup/restore rehearsal | `feat/wsp-01b-readonly-store-diagnostics` | `6346f8435471f078f7b855a8f7b5e6dd3c894be0` | `c4627d182e1dba8f9e68f152955cc9f4bc46ba57` | no |
| #186 | Canonical tenant authority/trusted issuer docs | `feat/wsp-01b-storage-inventory` | `815591cbe254b960d91ca4a4c978c659f073fd06` | `472ae117bfbd5e57d88617f1594c95efa827e7fa` | no |
| #185 | Read-only persistence inventory diagnostic | `feat/wsp-01b-storage-inventory` | `815591cbe254b960d91ca4a4c978c659f073fd06` | `6346f8435471f078f7b855a8f7b5e6dd3c894be0` | no |
| #184 | Gateway stores/tenancy migration docs | `feat/wsp-01a-identity-tenant-contract` | `69591ffa42f1c0d55dea1e31441ace27297d2893` | `815591cbe254b960d91ca4a4c978c659f073fd06` | no |
| #183 | Identity/tenant Workspace contracts (older candidate) | `main` | `249560f1b8a63c1c7f50609149898453afe43eb5` | `6ca829c60b7e29be24fbd21e8c7f4d6ee2512b44` | no |
| #181 | Application Control typed contracts | `main` | `b7276bcf01558539b35d9159ee45bbabf83b075a` | `2ab68b9422acc667d96625b7f9f319a8c27a9adb` | no |
| #180 | Application Control Center design | `main` | `249560f1b8a63c1c7f50609149898453afe43eb5` | `31c74fc06bf1c7398c1722b9dd55cc630f654ab6` | no |

## 5. Initial PR reconciliation findings

- **#264 — stacked WP00-A candidate, not current-main aligned.** It targets `docs/current-main-audit-wbs-20261204` at base `8099281...`; the compare API reports divergence from current main and 65 commits ahead / 1 behind. Do not retarget directly to `main` without first reconstructing the intended minimal diff; that would risk exposing a large historical stack as one PR. Its route map is explicitly partial and does not satisfy final WP00-A acceptance.
- **#262 — stale main base.** Base is `5e5ffc9...`, older than the current main baseline. Refresh/rebase and rerun before review or merge.
- **#225–#229, #218–#219, #217, #211, #214 and older main-based candidates** have base SHAs older than current main. Each requires a fresh compare and exact-head checks before acceptance.
- **#222–#224** form a stacked identity chain; their bases reference predecessor branch heads. Preserve the order #218 → #219 → #222 → #223 → #224 and refresh each only after its predecessor is accepted.
- **#207–#209** form a stacked ARPS chain; #204, #203, #202, #187, #185, #184 and #186 also target predecessor branches. These are not independent main-ready PRs.
- No PR is approved for merge by this inventory. Reviews, unresolved threads, required check conclusions and mergeability must be fetched individually on the current exact head.

## 6. Known WP00-A gaps carried forward

The existing PR #264 traceability document is a useful first slice (Gateway/Proxy route families, Dashboard view mapping, core import edges and workflow inventory), but explicitly does not complete:
- Exact route + HTTP method + parameter/dispatch condition → auth class → tenant/resource ownership → service/store → audit event → test mapping.
- Complete DOM action/handler → browser API call → Proxy route → Gateway route → authorization → store/evidence mapping.
- All production modules and operational scripts → tests → workflows mapping.
- Runtime test collection, skips, fixtures, subprocess tests and executed counts separated from AST declarations.
- Full PR-by-PR status/review/thread/required-check evidence and duplicate/superseded/stale classification.
- Stale document and relative-link reconciliation against this exact baseline.

Issue #266 corrects an earlier route finding: `GET /v1/runners/{id}` already exists in Gateway `do_GET`, is Bearer-authorized and returns an allowlisted public representation; the gap is focused live HTTP runtime test coverage, not a missing handler. Its acceptance remains dependent on #231 and #234.

## 7. Safety and acceptance boundary

- No secrets or GitHub Secrets changed.
- No production database writes/migrations, cloud provisioning, VM creation, deployment, publishing or Runner enrollment performed.
- No issue labels were added to force the Automation Controller queue.
- No arbitrary code execution or automatic merge is enabled.
- Terminal templates remain disabled until #240 platform isolation acceptance.
- This snapshot is not the completion of #231. Continue with source-backed route/DOM/test/workflow mapping and per-PR check/review audits; only then close #231 and start #232.


## 8. Source-dispatch and Dashboard structure anchors (first mapping pass)

Exact source blobs on the audited baseline:
- Gateway HTTP dispatch: `tools/cloud_gateway/server.py`, blob `91849151083f66ed2b611270f18ce5a34869c98a`, 1,898 lines.
- Local Auth Proxy dispatch: `tools/local_auth_proxy.py`, blob `23fd3e72c197a36b48bd9d103c968978af770358`, 1,003 lines.
- Dashboard: `dashboard/index.html`, blob `1a72ca2096cb5aa377746cb9c5c8a686dab445fb`, 2,641 lines.
- Gateway service façade: `tools/cloud_gateway/service.py`, blob `6140e4433f4ea9f4b6dce24f87fac489844cba74`, 248 lines.

### Gateway dispatch anchors

| HTTP method | Source range / representative dispatch | Authorization boundary to trace |
|---|---|---|
| GET | `server.py::do_GET`, lines 334–739; includes `/healthz`, document workflow, local projects, terminal templates, jobs/logs/previews, runners, infrastructure, artifacts, `/v1/runner/*`, GitHub repository reads, cloud-runner reads and `/api/auth/session`. | `proxy_identity()` is used by protected `/api/*` families; `runner_identity()` is used by `/v1/runner/*`. Individual role, resource ownership, tenant and child-resource rules still need per-route proof. |
| POST | `server.py::do_POST`, lines 874–1620; includes terminal jobs/grants, infrastructure gates/actions, terminal template review/import, command preview, jobs/create/resume, runner register/enroll/ping/claim and local runner drain/enable. | Identity checks and role checks vary by operation. Trace each branch to service/store mutation, audit and denial side effects; do not infer that a common prefix check is sufficient. |
| DELETE | `server.py::do_DELETE`, lines 1628–1700; includes preview stop, infrastructure deletion and cloud-runner termination. | Protected identity and lifecycle-specific policy need operation-level ownership and no-side-effect negative tests. |

### Local Auth Proxy dispatch anchors

| HTTP method | Source range / representative dispatch | Proxy boundary to trace |
|---|---|---|
| GET | `local_auth_proxy.py::do_GET`, lines 548–696; health/session, preview content, GitHub repository/refs/commit/project reads, jobs/logs/events/artifacts, terminal events, infrastructure reads and static Dashboard fallback. | Session checks are applied to `/api/*` allowlisted routes; preview content uses a separate preview-cookie/session path. Static Dashboard fallback is not a protected API. |
| POST | `local_auth_proxy.py::do_POST`, lines 712–907; login/logout, job create, infrastructure gates/actions and cloud-runner operations. | Authenticated session + CSRF checks guard mutating paths; verify exact allowlist, origin, payload, idempotency and Gateway forwarding for every operation. |
| DELETE | `local_auth_proxy.py::do_DELETE`, lines 907–940; cloud-runner deletion path. | Authenticated session + CSRF before forwarding; confirm server-side authorization remains authoritative in Gateway. |

### Dashboard DOM inventory

Static parsing of `dashboard/index.html` on the exact baseline found:
- 23 `.view` sections and 23 matching `data-tab` navigation entries.
- 332 distinct DOM IDs.
- 105 distinct element IDs referenced by direct `onclick`, `onchange` or `addEventListener` assignments.
- Navigator includes `contact`, `home`, `account`, `project-import`, `terminal-studio`, `code-navigator`, `cloud-runners`, `infrastructure`, `dev-tools`, `ui-routes`, `ui-simulator`, `route-colors`, `github-api`, `repo-selector`, `repo`, `pr`, `user`, `workspace`, `evidence`, `gates`, `checkpoint`, `document-generator` and `audit`.

These are static source counts, not proof every DOM action has an end-to-end route, authorization or test. The complete handler → fetch/API → Proxy → Gateway → service/store → test/evidence crosswalk remains open under #231/#242. The browser-local UI Route Manager explicitly describes its Access values as metadata, not server-side authorization.

### Important route correction

Issue #266 is correct: `GET /v1/runners/{id}` is implemented in Gateway `do_GET` under the `/v1/runners/` prefix (source around lines 739 onward in the dispatch path; inspect the full branch for exact validation and response behavior). `GatewayService.public()` allowlists public lifecycle fields. The missing evidence is live HTTP coverage for unauthenticated, existing, unknown, malformed, redaction and no-mutation cases; do not add a duplicate handler or alter OpenAPI solely to address the earlier mistaken finding.

**Remaining:** exact branch-level route table with line anchors for every method/path variant; complete handler-to-fetch crosswalk; per-route authorization/tenant/store/audit mapping; runtime test collection and per-route coverage; source-to-workflow evidence.


## 9. PR-by-PR lineage refresh — 2026-12-04

All 39 currently open PRs were re-fetched individually after PR #272 was opened. Base/head SHAs below are the live PR metadata at this observation. “Mergeable” is GitHub's mergeability calculation only; it does not mean checks/reviews are satisfied or that the PR is authorized to merge.

| PR | Base ref | Base SHA | Head ref | Head SHA | Draft | GitHub mergeable | Initial disposition |
|---:|---|---|---|---|---|---|---|
| #180 | main | 249560f1b8a63c1c7f50609149898453afe43eb5 | feature/application-control-foundation-20261130 | 31c74fc06bf1c7398c1722b9dd55cc630f654ab6 | no | yes | stale main base; APPCTRL candidate |
| #181 | main | b7276bcf01558539b35d9159ee45bbabf83b075a | feature/appctrl-domain-contract-20261130 | 2ab68b9422acc667d96625b7f9f319a8c27a9adb | no | yes | stale main base; APPCTRL contract candidate |
| #183 | main | 249560f1b8a63c1c7f50609149898453afe43eb5 | feat/wsp-01a-identity-tenant-contract | 6ca829c60b7e29be24fbd21e8c7f4d6ee2512b44 | no | no | stale main base; identity predecessor candidate; mergeability false |
| #184 | #183 branch | 69591ffa42f1c0d55dea1e31441ace27297d2893 | feat/wsp-01b-storage-inventory | 815591cbe254b960d91ca4a4c978c659f073fd06 | no | yes | stacked on #183 |
| #185 | #184 branch | 815591cbe254b960d91ca4a4c978c659f073fd06 | feat/wsp-01b-readonly-store-diagnostics | 6346f8435471f078f7b855a8f7b5e6dd3c894be0 | no | yes | stacked on #184 |
| #186 | #184 branch | 815591cbe254b960d91ca4a4c978c659f073fd06 | docs/wsp-01b-identity-authority-decision | 472ae117bfbd5e57d88617f1594c95efa827e7fa | no | yes | sibling stack on #184 |
| #187 | #185 branch | 6346f8435471f078f7b855a8f7b5e6dd3c894be0 | feat/wsp-01b-sqlite-backup-rehearsal | c4627d182e1dba8f9e68f152955cc9f4bc46ba57 | no | yes | stacked on #185 |
| #188 | main | 249560f1b8a63c1c7f50609149898453afe43eb5 | feat/oidc-assertion-v2-issuer-bound-pr | 025d68a980c8e4dc005e9831dcf1f6ba6c82346d | no | yes | stale main base; OIDC candidate |
| #190 | main | b7276bcf01558539b35d9159ee45bbabf83b075a | docs/wsp-01c-identity-persistence-migration | a04b58a32f49b9433f3245cee22586d59a75a24b | no | yes | stale main base; identity migration docs |
| #192 | main | 249560f1b8a63c1c7f50609149898453afe43eb5 | feat/wsp-01c-synthetic-identity-migrations-main | 9d1cfc0f1ed74ca34e4057150e96adf66eb32ec4 | no | yes | stale main base; migration candidate |
| #195 | main | 249560f1b8a63c1c7f50609149898453afe43eb5 | feat/wsp-01c-tenant-scoped-authorization-main | aa05a10b73fc5aced675c36efb6f0a4cc4c0b515 | no | yes | stale main base; authorization candidate |
| #196 | main | b7276bcf01558539b35d9159ee45bbabf83b075a | feat/wsp-01b-oidc-issuer-bound-sessions | 2e3a64380597eabba4a0707bd3bd48e79c438093 | no | yes | stale main base; OIDC session candidate |
| #198 | main | 249560f1b8a63c1c7f50609149898453afe43eb5 | docs/rcep-0-runner-source-mapping | 353bbd5adde83a2ece8ba276533974e637b0b2d5 | no | yes | stale main base; RCEP source mapping |
| #199 | main | b7276bcf01558539b35d9159ee45bbabf83b075a | feat/rcep-1-runner-status-selector | 3fd75b8f5306734b46aba1aca785e35363d189ac | no | yes | stale main base; RCEP selector |
| #200 | main | b7276bcf01558539b35d9159ee45bbabf83b075a | docs/dcp-master-product-spec-20261201 | 6919b0ac41a8cca72d8242f743a461c700ce895f | no | no | stale main base; product spec; mergeability false |
| #202 | #192 branch | 9d1cfc0f1ed74ca34e4057150e96adf66eb32ec4 | feat/wsp-01c-identity-resolver-dependent-20261201b | e2d0d71dafe3f84d5b355629164cb042fa51db61 | no | yes | stacked on #192 |
| #203 | predecessor identity branch | 2e1adcde7327c9e4403aa6a30631d74dbe054f6a | feat/wsp-01c-tenant-auth-fresh-membership-20261201 | 70e8f86686002013d3b3edd6bae3f2ee55ad9556 | yes | yes | stacked identity authorization candidate; reconcile predecessor ref |
| #204 | #199 branch | dddc5add5869556822071b4b5f880fa71868fed9 | feat/rcep-2-authenticated-host-preflight-report-20261201 | 3606a395381123512455dfda17ad9d394ffd643f | yes | yes | stacked on #199 |
| #205 | main | b7276bcf01558539b35d9159ee45bbabf83b075a | docs/apdcs-arps-adaptive-reasoning-design | 50722d9635b976ccbcfe7ea66f96850d7e5455de | no | yes | stale main base; ARPS design |
| #206 | main | b7276bcf01558539b35d9159ee45bbabf83b075a | feat/arps-1-task-contract-schema | 209a7cc57f530fb2971e54e538d0511c87d3fb84 | no | no | stale main base; ARPS chain root; mergeability false |
| #207 | #206 branch | c2989f2b85b985a6c0f6637f89a442cac340041d | feat/arps-2-diagnosis-strategy-proposals | ec049de12ccd89a3601f81b51d199b77b32415db | no | yes | stacked on #206 |
| #208 | #207 branch | ec049de12ccd89a3601f81b51d199b77b32415db | feat/arps-3-evidence-based-strategy-evaluation | eaa0a7a16b474b7ee199d0c14d6672c521d03e2b | no | yes | stacked on #207 |
| #209 | #208 branch | eaa0a7a16b474b7ee199d0c14d6672c521d03e2b | feat/arps-4-bounded-experiment-anti-loop | 771c01f40d34f1c40c99bcdc6e4bd9e5998ceb9a | no | yes | stacked on #208 |
| #211 | main | 249560f1b8a63c1c7f50609149898453afe43eb5 | docs/current-main-remediation-status-20261201 | 1087fe319882de20e24befe0e8d07d19bd6e700e | yes | no | stale main base; audit docs; mergeability false |
| #214 | main | 249560f1b8a63c1c7f50609149898453afe43eb5 | docs/unified-execution-coordinator-plan | ab8becbabc2bda74b51b8950b4941967002910d2 | yes | no | stale main base; coordinator proposal; mergeability false |
| #217 | main | b805b4acad967116d124ed0b8b4ef49e451c4d6a | integration/wp-psec-trusted-runtime-main-b805b4 | ee62976a3866ecb3c586ab18ff33709d84e0fc8e | yes | no | stale main base; PSEC candidate; mergeability false |
| #218 | main | b805b4acad967116d124ed0b8b4ef49e451c4d6a | work/wsp-identity-integration-b805b4 | 147a602387e243551f7ac82e3b389538b3a02a34 | yes | no | stale main base; WSP-01A candidate; mergeability false |
| #219 | main | b805b4acad967116d124ed0b8b4ef49e451c4d6a | work/wsp-01b-identity-migrations-b805b4 | 6997d6e9490583eea075aa0bba9aeba6e6faa522 | yes | no | stale main base; WSP-01B candidate; mergeability false |
| #222 | #219 branch | 3c6c1ae961401d3516ef910e3d44b82747f98b92 | work/wsp-01c-identity-resolver-after-01b-v2 | 951cf438ef34924bae684e60124f145bb2d76581 | yes | yes | stacked on #219 |
| #223 | #222 branch | 951cf438ef34924bae684e60124f145bb2d76581 | work/wsp-01c-tenant-authorization-after-resolver-v2 | 606ec8815e592b452d78944611a5977b2119bae1 | yes | yes | stacked on #222 |
| #224 | #223 branch | 606ec8815e592b452d78944611a5977b2119bae1 | work/wsp-01d-resource-ownership-inventory | fe065d8aa0721a8389935e75900ceba59b352504 | yes | yes | stacked on #223 |
| #225 | main | b805b4acad967116d124ed0b8b4ef49e451c4d6a | docs/dcp-master-engineering-governance | 0ab770e87196825a4c3a938ba88d0e89fd3a7ac3 | yes | no | stale main base; governance docs; mergeability false |
| #226 | main | b805b4acad967116d124ed0b8b4ef49e451c4d6a | docs/wsp-01o-01r-execution-security | 2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12 | yes | no | stale main base; security docs; mergeability false |
| #227 | main | b805b4acad967116d124ed0b8b4ef49e451c4d6a | docs/wsp-01s-01x-integration-contracts | 20ef90338169a58ea04a8e863cb8e7ec75ac1580 | yes | no | stale main base; platform contracts; mergeability false |
| #228 | main | b805b4acad967116d124ed0b8b4ef49e451c4d6a | docs/wsp-01y-02c-operations-governance | 1d1b0c67b21433ed4d3c2675f38f11a5d457f299 | yes | no | stale main base; operations docs; mergeability false |
| #229 | main | b805b4acad967116d124ed0b8b4ef49e451c4d6a | docs/wsp-01e-01k-tenant-acceptance | 7554c8f10a3bbbe6b0640baab0c820aa145fa4a6 | yes | no | stale main base; identity/security plan; mergeability false |
| #262 | main | 5e5ffc9f6d8546551dd557d70b25446135ff8b2f | automation/dcp-ceep-workflow-20261204 | d6da12f2b4166399a6030e83b7b1c5309643842e | yes | yes | stale main base; CEEP workflow candidate |
| #264 | docs/current-main-audit-wbs-20261204 | 8099281286823ffa0d46b64c50a5bd993c9fe775 | docs/wp00a-source-api-dashboard-traceability-20261204 | 452847849d5b0261deecab07db331b1c3e15ec05 | yes | yes | stacked WP00-A; historical base, not a main-ready PR |
| #272 | main | e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4 | docs/wp00a-live-inventory-current-main-e12 | 26a84ab747ff0e3ab7a4107aeebcb0dedef6217a | yes | yes | current-main WP00-A candidate; latest CI pending at capture |

### PR lineage conclusions and remaining evidence

- 39/39 open PR metadata records were fetched individually. This is a live metadata/lineage inventory, not a full review/check acceptance audit.
- Main-based PRs with base SHA older than e12f007 must be reconciled before merge. Stacked PRs must preserve predecessor order; do not retarget a child directly to main and accidentally include its entire stack.
- GitHub reports mergeable=false for #183, #200, #206, #211, #214, #217, #218, #219, #225–#229. Investigate conflict/base state before any merge action.
- Reviews, review requests, unresolved threads and exact-head required contexts still need per-PR verification. Do not interpret the table's mergeable=true as a pass.
- PR #272 itself has no submitted reviews and no review threads at this capture. Its latest exact-head CI was pending; re-fetch before any status decision.


## Exact-head CI refresh — PR #272 head 03cae544d54e210b12f575aaba76d17aa1cd3400

Refreshed after the earlier pending snapshot above. These three workflow runs completed successfully on the exact PR head:

| Workflow | Run | Overall result | Job-level notes |
|---|---:|---|---|
| Validate Control Plane | 47334936227 | SUCCESS | `validate`, Windows dynamic-port launcher integration and WP-06 native Windows handle-relative operations succeeded. Optional self-hosted Windows acceptance was SKIPPED. |
| Local-first Minimal Emulator | 47334936134 | SUCCESS | Linux Minimal Emulator and Windows 11 Local Auth Proxy + Gateway E2E both succeeded. |
| Cross-platform Recovery Acceptance | 47334936156 | SUCCESS | Ubuntu and Windows recovery jobs succeeded. Windows-only-inapplicable Bubblewrap/Terminal host steps were SKIPPED; Ubuntu executed the Linux Bubblewrap, Terminal executor and ephemeral Linux host acceptance steps successfully. |

This updates only the CI observation for head `03cae544...`; it does not complete Issue #231. PR #272 remains Draft, has no submitted reviews and no review threads at this observation. The optional self-hosted Windows job was not run, so no user-host Windows target acceptance is claimed. The outstanding route/method authorization and tenant matrix, per-DOM-action API mapping, full production-module/test/workflow crosswalk, PR-by-PR review/check audit and document freshness reconciliation remain open. Do not merge this partial inventory.


## 2026-12-05 exact-head PR checks, review and ancestry audit

**Comparison baseline:** current `main@e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`.  
**Ruleset:** `protect-main-required-ci` (ID `27894637`), active, strict required checks, seven required contexts, zero bypass actors.  
**Scope:** all 39 PRs returned by the live `GET /pulls?state=open` snapshot. Check status is read from each exact PR head SHA. Ahead/behind is compared against current main, not the historical base SHA stored in the PR snapshot.

| PR | Exact head SHA | Base ref @ base SHA | vs current main (ahead / behind) | Required checks | Review state | Threads | Draft / disposition |
|---:|---|---|---:|---|---|---:|---|
| 272 | `33659afdd9e9bdd75bf5a15dd2962541793c5782` | main @ `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4` | 20 / 0 | 2 success, 5 in progress | none | 0 | Draft; active WP00-A |
| 264 | `452847849d5b0261deecab07db331b1c3e15ec05` | docs/current-main-audit-wbs-20261204 @ `8099281286823ffa0d46b64c50a5bd993c9fe775` | 65 / 1 | 7/7 success | none | 0 | Draft; stacked on merged #247 branch; sync carefully, do not retarget blindly |
| 262 | `d6da12f2b4166399a6030e83b7b1c5309643842e` | main @ `5e5ffc9f6d8546551dd557d70b25446135ff8b2f` | 4 / 4 | 7/7 success + CEEP audit success | none | 0 | Draft; sync main before merge |
| 229 | `7554c8f10a3bbbe6b0640baab0c820aa145fa4a6` | main @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | 7 / 4 | 7/7 success | none | 0 | Draft; stale base |
| 228 | `1d1b0c67b21433ed4d3c2675f38f11a5d457f299` | main @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | 10 / 4 | 7/7 success | none | 0 | Draft; stale base |
| 227 | `20ef90338169a58ea04a8e863cb8e7ec75ac1580` | main @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | 8 / 4 | 7/7 success | none | 0 | Draft; stale base |
| 226 | `2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12` | main @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | 6 / 4 | 7/7 success | none | 0 | Draft; stale base |
| 225 | `0ab770e87196825a4c3a938ba88d0e89fd3a7ac3` | main @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | 9 / 4 | 7/7 success | none | 0 | Draft; stale base |
| 224 | `fe065d8aa0721a8389935e75900ceba59b352504` | work/wsp-01c-tenant-authorization-after-resolver-v2 @ `606ec8815e592b452d78944611a5977b2119bae1` | 21 / 4 | 7/7 success | none | 0 | Draft; stacked on #223 |
| 223 | `606ec8815e592b452d78944611a5977b2119bae1` | work/wsp-01c-identity-resolver-after-01b-v2 @ `951cf438ef34924bae684e60124f145bb2d76581` | 19 / 4 | 7/7 success | none | 0 | Draft; stacked on #222 |
| 222 | `951cf438ef34924bae684e60124f145bb2d76581` | work/wsp-01b-identity-migrations-b805b4 @ `3c6c1ae961401d3516ef910e3d44b82747f98b92` | 13 / 4 | 7/7 success | none | 0 | Draft; stacked on #219 |
| 219 | `6997d6e9490583eea075aa0bba9aeba6e6faa522` | main @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | 13 / 4 | 7/7 success | none | 0 | Draft; stale base |
| 218 | `147a602387e243551f7ac82e3b389538b3a02a34` | main @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | 14 / 4 | 7/7 success | none | 0 | Draft; stale base |
| 217 | `ee62976a3866ecb3c586ab18ff33709d84e0fc8e` | main @ `b805b4acad967116d124ed0b8b4ef49e451c4d6a` | 6 / 4 | 7/7 success | dismissed | 0 | Draft; target-host review was dismissed; re-review required |
| 214 | `ab8becbabc2bda74b51b8950b4941967002910d2` | main @ `249560f1b8a63c1c7f50609149898453afe43eb5` | 3 / 15 | 7/7 success | approved | 0 | Draft; architecture reconciliation still requested |
| 211 | `1087fe319882de20e24befe0e8d07d19bd6e700e` | main @ `249560f1b8a63c1c7f50609149898453afe43eb5` | 22 / 15 | 7/7 success | approved | 0 | Draft; stale base and incomplete audit |
| 209 | `771c01f40d34f1c40c99bcdc6e4bd9e5998ceb9a` | feat/arps-3-evidence-based-strategy-evaluation @ `eaa0a7a16b474b7ee199d0c14d6672c521d03e2b` | 35 / 15 | 7/7 success | approved | 0 | Non-draft; stacked on #208; stale chain |
| 208 | `eaa0a7a16b474b7ee199d0c14d6672c521d03e2b` | feat/arps-2-diagnosis-strategy-proposals @ `ec049de12ccd89a3601f81b51d199b77b32415db` | 22 / 15 | 7/7 success | approved | 0 | Non-draft; stacked on #207; stale chain |
| 207 | `ec049de12ccd89a3601f81b51d199b77b32415db` | feat/arps-1-task-contract-schema @ `c2989f2b85b985a6c0f6637f89a442cac340041d` | 16 / 15 | 7/7 success | approved | 0 | Non-draft; stacked on #206; stale chain |
| 206 | `209a7cc57f530fb2971e54e538d0511c87d3fb84` | main @ `b7276bcf01558539b35d9159ee45bbabf83b075a` | 11 / 8 | 7/7 success | approved | 0 | Non-draft; stale base |
| 205 | `50722d9635b976ccbcfe7ea66f96850d7e5455de` | main @ `b7276bcf01558539b35d9159ee45bbabf83b075a` | 11 / 8 | 7/7 success | approved | 0 | Non-draft; stale base |
| 204 | `3606a395381123512455dfda17ad9d394ffd643f` | feat/rcep-1-runner-status-selector @ `dddc5add5869556822071b4b5f880fa71868fed9` | 30 / 15 | 7/7 success | approved | 0 | Draft; stacked on #199; stale chain |
| 203 | `70e8f86686002013d3b3edd6bae3f2ee55ad9556` | feat/wsp-01c-identity-resolver-dependent-20261201 @ `2e1adcde7327c9e4403aa6a30631d74dbe054f6a` | 31 / 15 | 7/7 success | 2 approvals | 0 | Draft; stacked on #202; stale chain |
| 202 | `e2d0d71dafe3f84d5b355629164cb042fa51db61` | feat/wsp-01c-synthetic-identity-migrations-main @ `9d1cfc0f1ed74ca34e4057150e96adf66eb32ec4` | 31 / 15 | 7/7 success | approved | 0 | Non-draft; stacked on #192; stale chain |
| 200 | `6919b0ac41a8cca72d8242f743a461c700ce895f` | main @ `b7276bcf01558539b35d9159ee45bbabf83b075a` | 13 / 8 | 7/7 success | approved | 0 | Non-draft; stale base |
| 199 | `3fd75b8f5306734b46aba1aca785e35363d189ac` | main @ `b7276bcf01558539b35d9159ee45bbabf83b075a` | 9 / 8 | 7/7 success | approved | 0 | Non-draft; stale base |
| 198 | `353bbd5adde83a2ece8ba276533974e637b0b2d5` | main @ `249560f1b8a63c1c7f50609149898453afe43eb5` | 2 / 15 | 7/7 success | approved | 0 | Non-draft; stale base |
| 196 | `2e3a64380597eabba4a0707bd3bd48e79c438093` | main @ `b7276bcf01558539b35d9159ee45bbabf83b075a` | 18 / 8 | 7/7 success | approved | 0 | Non-draft; stale base |
| 195 | `aa05a10b73fc5aced675c36efb6f0a4cc4c0b515` | main @ `249560f1b8a63c1c7f50609149898453afe43eb5` | 9 / 15 | 7/7 success | approved | 0 | Non-draft; stale base |
| 192 | `9d1cfc0f1ed74ca34e4057150e96adf66eb32ec4` | main @ `249560f1b8a63c1c7f50609149898453afe43eb5` | 21 / 15 | 7/7 success | approved | 0 | Non-draft; stale base |
| 190 | `a04b58a32f49b9433f3245cee22586d59a75a24b` | main @ `b7276bcf01558539b35d9159ee45bbabf83b075a` | 6 / 8 | 7/7 success | approved | 0 | Non-draft; stale base |
| 188 | `025d68a980c8e4dc005e9831dcf1f6ba6c82346d` | main @ `249560f1b8a63c1c7f50609149898453afe43eb5` | 33 / 15 | 7/7 success | approved | 0 | Non-draft; stale base |
| 187 | `c4627d182e1dba8f9e68f152955cc9f4bc46ba57` | feat/wsp-01b-readonly-store-diagnostics @ `6346f8435471f078f7b855a8f7b5e6dd3c894be0` | 39 / 16 | 7/7 success | approved | 0 | Non-draft; stacked identity chain |
| 186 | `472ae117bfbd5e57d88617f1594c95efa827e7fa` | feat/wsp-01b-storage-inventory @ `815591cbe254b960d91ca4a4c978c659f073fd06` | 14 / 16 | 7/7 success | approved | 0 | Non-draft; stacked identity chain |
| 185 | `6346f8435471f078f7b855a8f7b5e6dd3c894be0` | feat/wsp-01b-storage-inventory @ `815591cbe254b960d91ca4a4c978c659f073fd06` | 27 / 16 | 7/7 success | approved | 0 | Non-draft; stacked identity chain |
| 184 | `815591cbe254b960d91ca4a4c978c659f073fd06` | feat/wsp-01a-identity-tenant-contract @ `69591ffa42f1c0d55dea1e31441ace27297d2893` | 12 / 16 | 7/7 success | approved | 0 | Non-draft; stacked identity chain |
| 183 | `6ca829c60b7e29be24fbd21e8c7f4d6ee2512b44` | main @ `249560f1b8a63c1c7f50609149898453afe43eb5` | 15 / 15 | 7/7 success | approved | 0 | Non-draft; stale base |
| 181 | `2ab68b9422acc667d96625b7f9f319a8c27a9adb` | main @ `b7276bcf01558539b35d9159ee45bbabf83b075a` | 8 / 8 | 7/7 success | dismissed | 0 | Non-draft; dismissed review, re-review required |
| 180 | `31c74fc06bf1c7398c1722b9dd55cc630f654ab6` | main @ `249560f1b8a63c1c7f50609149898453afe43eb5` | 4 / 15 | 7/7 success | approved | 0 | Non-draft; stale base |

### PR audit summary

- 39 open PRs were inspected. The seven required contexts are present on every head; 38 PRs have all 7 required contexts SUCCESS. PR #272 has 2 SUCCESS and 5 IN_PROGRESS at this checkpoint; none of its required contexts is FAIL or missing.
- Every PR has zero review threads returned. Review state: 24 have an APPROVED review, 13 have no review submission, and 2 have a DISMISSED review (#217 and #181). An APPROVED review does not remove the need to refresh stale branches and revalidate exact heads.
- 38 of 39 PRs are behind current main by 1–16 commits (and several are deliberately stacked on another PR). #272 is the only current-main-based PR at 0 behind. Required CI success on a stale/stacked head is historical evidence, not current-main merge readiness.
- Do not merge or retarget stacked PRs blindly. In particular: #264 was stacked on #247's branch, but #247 was squash-merged into main; #224→#223→#222→#219 is an identity chain; #187→#186/#185→#184 is another identity chain; #209→#208→#207→#206 is the ARPS chain; #204 is stacked on #199; #203 is stacked on #202→#192.
- Before merge, refresh the intended base, preserve the dependency order, resolve conflicts without force-push, run the seven required contexts on the new exact head, and verify review state again.

**Status:** this is a read-only PR metadata/check/review/ancestry audit. It does not authorize merging any of the 39 PRs. #231 remains IN_PROGRESS.
