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

PR #267 (read-only DCP Automation Controller) merged as `e12f00716f1d0cf2c2a10c621e1155ae1cf3d1e4`.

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
