# DCP Current-Main Repository Audit — 2026-12-04

**Audit state:** IN_PROGRESS — source and GitHub metadata snapshot, not final acceptance  
**Repository:** `phakphum12345/development_control_platform`  
**Default branch:** `main`  
**Latest audited main SHA:** `a9d5896aadb5650add72238f8befe89aff09c3ad`  
**Tree API:** complete, `truncated=false`

## 1. Executive result

The repository has a substantial implementation and test base, but the project-level documentation and work tracking are not fully synchronized with current source and the active PR stack. The largest delivery gap remains all-account tenant isolation: identity schemas, migration/resolver and authorization building blocks exist in open PRs, but the current main branch does not yet prove tenant ownership enforcement across every store and HTTP route.

This audit intentionally separates:
- **Current-main implementation** — code already present on the audited SHA.
- **Open PR candidate** — code/docs not yet merged and requiring exact-head CI/review.
- **Design contract** — documented requirement, not runtime enforcement.
- **Acceptance evidence** — a test or target-host result tied to exact source SHA.
- **Operational deployment** — separate from CI and static Pages publication.

No production database migration, credential change, cloud provisioning, deployment or Terminal enablement is authorized by this audit.

## 2. Repository inventory

Recursive Git tree at the exact SHA:
- 379 files, 29 directories; response not truncated.
- 92 documentation files under `docs/`.
- 125 test files under `tests/`.
- 107 source files under `tools/`.
- 10 GitHub Actions workflows under `.github/workflows/`.

These are path counts, not test collection counts or proof of runtime coverage.

Core workflows:
1. `.github/workflows/validate-control-plane.yml`
2. `.github/workflows/local-first-emulator.yml`
3. `.github/workflows/cross-platform-recovery.yml`
4. `.github/workflows/cloud-gateway-live-smoke.yml`
5. `.github/workflows/deploy-pages.yml`
6. `.github/workflows/macos-cloud-runner.yml`
7. `.github/workflows/package-release.yml`
8. `.github/workflows/static.yml`
9. `.github/workflows/windows-psec-host-acceptance.yml`

## 3. Main-branch CI and protection

The latest observed runs on `b805b4acad967116d124ed0b8b4ef49e451c4d6a`:
- Validate Control Plane — run `47020447591` — SUCCESS.
- Local-first Minimal Emulator — run `47020447845` — SUCCESS.
- Cross-platform Recovery Acceptance — run `47020447715` — SUCCESS.

Active ruleset `protect-main-required-ci`, ID `27894637`:
- Targets `refs/heads/main`; enforcement active.
- No bypass actors.
- Deletion and non-fast-forward are prohibited.
- Strict required status checks are enabled.
- Required contexts: `validate`, `Linux Minimal Emulator (Gateway + health + safe defaults)`, `Windows 11 local Auth Proxy + Gateway end-to-end`, `Recovery tests (ubuntu-latest)`, `Recovery tests (windows-latest)`, `WP-06 native Windows handle-relative file operations`, and `Windows dynamic-port launcher integration`.
- Required approving review count is zero, but required review-thread resolution is enabled. Any project/user review requirements still apply.

A green workflow is not a substitute for a passing required context on the exact PR head. Skipped optional self-hosted or target-host jobs are not PASS evidence.

## 4. Active PR register — observed snapshot

| PR | Scope | Base | Exact head | Observed status / action |
|---|---|---|---|---|
| #218 | WSP-01A identity contracts | main | `147a602387e243551f7ac82e3b389538b3a02a34` | Draft; checks queued/in progress; no reviews. |
| #219 | WSP-01B SQLite identity migration | main | `b6f16287aa4f7bcb4d8f9700a2aeca26c9082a61` | Draft; checks queued/in progress; no reviews. |
| #222 | WSP-01C identity resolver | #219 predecessor branch | `951cf438ef34924bae684e60124f145bb2d76581` | All seven required contexts observed successful on its head; base points to an older #219 SHA. Rebase/update after #219 integration and rerun. |
| #223 | Tenant authorization | #222 branch | `606ec8815e592b452d78944611a5977b2119bae1` | All seven required contexts observed successful on its head; stacked on #222. Refresh after predecessor integration. |
| #224 | Resource ownership inventory | #223 branch | `fe065d8aa0721a8389935e75900ceba59b352504` | All seven required contexts observed successful on its head; documentation only and stacked on #223. Retarget/rebase after dependency chain. |
| #225 | Master engineering governance, threat/role/audit docs | main | `93054d1170af218231ede942b5c68bbc27d67b9a` | Draft; some checks pending/queued; no reviews. |
| #226 | Secrets, data lifecycle, worker trust, job leases | main | `2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12` | Draft; Windows recovery and dynamic-port checks still pending at snapshot. |
| #227 | Runner, provider, Gateway API, service trust, events, artifacts | main | `20ef90338169a58ea04a8e863cb8e7ec75ac1580` | Draft; recovery/dynamic-port/WP-06 checks pending. |
| #228 | Deployment, DR, SLO, capacity, supply chain and governance | main | `1d1b0c67b21433ed4d3c2675f38f11a5d457f299` | Draft; Windows recovery still in progress. |
| #229 | Tenant migration, Gateway auth, ownership, adversarial/race plans | main | `7554c8f10a3bbbe6b0640baab0c820aa145fa4a6` | Draft; validation, Windows recovery and emulator checks in progress/queued. |

At this snapshot, no reviews or inline comments were returned for PRs #218–#229. Re-fetch before any merge decision. PRs #211, #214 and #217 are older open candidates with older base SHAs and must be reconciled against current main before being treated as deliverable.

### PR dependency corrections

- The required integration order is #218 → #219 → #222 → #223 → #224.
- #222's base SHA is older than the latest #219 head; passing checks on #222 do not prove compatibility with the latest #219 changes.
- #223 and #224 are stacked descendants and must be refreshed after their parents are accepted.
- #225–#229 are independent documentation PRs targeting main. Their contents are not on main yet. Avoid parallel edits to `docs/INDEX.md`; consolidate the index after the document PR decisions.
- A docs-only PR is not a runtime implementation or security acceptance.

## 5. Current-main architecture and capability gaps

### Identity and tenancy
- Main contains OIDC/authentication and resource-store code, but the all-account tenant model is not fully implemented.
- Issue #174 remains the umbrella for tenant/principal ownership, membership, cross-tenant isolation and domain separation.
- PRs #218/#219/#222/#223 provide candidate identity contract, migration, resolver and authorization building blocks; they require integration, review and exact-head checks.
- #224 inventories ownership gaps; it does not enforce them.
- Required runtime stores include RunnerStore, JobStore, events/logs, ArtifactStore, RunnerRegistry, Scheduler/leases, InfrastructureStore, OIDCSessionStore, Document Workflow and Local Project Registry.
- No ambiguous legacy row may be assigned a default tenant. Unresolved ownership must remain quarantined.

### Gateway and Local Auth Proxy
- The current repository has multiple protected route families and a distinct Proxy surface.
- Parser hardening and existing owner/session checks do not prove complete per-route authorization.
- Every route/method needs a verified actor, current membership, tenant scope, resource owner, action capability, scoped store method, transaction boundary and audit behavior.
- UI visibility is not an authorization boundary.

### Runner, job and artifact execution
- Existing job lifecycle, scheduler, runner registry, artifact hashing and cleanup primitives require tenant ownership, lease fencing and cross-tenant negative acceptance.
- Workers must be execution principals restricted to a current, unexpired, fenced job lease.
- Artifact metadata, upload, preview, range and download need the same tenant/job/lease checks.
- Runner enrollment/revocation, collaboration and backend execution permissions must remain distinct.

### Terminal and OS isolation
- Keep Terminal templates disabled until platform-specific OS isolation and supported-host acceptance pass.
- Hosted CI, a policy probe, a command builder or a Job Object facade alone does not prove OS-level filesystem/network/process isolation.
- Linux, Windows and macOS acceptance must be explicit; unsupported platform behavior must fail closed.

### Product workflow
- Import/build/preview/test is partially implemented. Remaining acceptance includes real supported Windows-host flow, dependency-managed project policy, authenticated preview, artifact provenance and interruption recovery.
- Framework detection must not be confused with installed toolchain readiness.
- Arbitrary project code and package lifecycle scripts require explicit, scoped execution approval and isolation.

### Operations and release
- Design candidates exist for deployment/rollback, DR, SLO/observability, capacity and supply-chain controls in #228.
- Operational targets such as RTO/RPO and SLO thresholds must be approved and measured, not fabricated.
- SBOM, provenance, signing, release and rollback need source-bound evidence. No self-signed certificate is public trust.
- No production deployment, cloud provisioning, paid resource or secret mutation is authorized.

## 6. Documentation gaps on main

The following current-main documents still identify an older baseline (`0cf72f...`) or contain older PR/issue registers:
- `docs/DCP-ARCHITECTURE-AND-DEPENDENCY-MAP.md`
- `docs/DCP-TEST-AND-ACCEPTANCE-MATRIX.md`
- `docs/DCP-REQUIREMENTS-TRACEABILITY.md`
- `docs/DCP-IMPLEMENTATION-STATUS.md`
- `docs/DCP-REPOSITORY-INVENTORY.md`
- `docs/DCP-REMAINING-WORK-INVENTORY.md`
- `docs/DCP-MASTER-FEATURE-BACKLOG.md`
- `docs/DCP-MASTER-PROJECT-PLAN.md`
- `docs/INDEX.md` lacks links to the current WSP-01A–WSP-02C design package because those files remain in open PRs.

Historical audit documents must remain historical. Append a dated, exact-SHA reconciliation rather than rewriting their prior claims.

## 7. GitHub work tracking created

Program parent: [#230](https://github.com/phakphum12345/development_control_platform/issues/230).

| Issue | Workstream |
|---|---|
| #231 | WP00-A current-main inventory and source-to-test traceability |
| #232 | WSP-01 identity and tenant contract integration |
| #233 | WSP-02 tenant-scoped store migrations and ownership |
| #234 | WSP-03 Gateway/Proxy authorization coverage |
| #235 | WSP-04 adversarial HTTP and cross-tenant negative tests |
| #236 | WSP-05 membership revocation and lease concurrency |
| #237 | WP-06 Windows protected bootstrap target-host acceptance |
| #238 | WP-PSEC Windows trusted runtime target-host acceptance |
| #239 | RCEP Runner enrollment and execution authority |
| #240 | WP-18 cross-platform Terminal OS isolation and cleanup |
| #241 | Import/build/preview/test end-to-end acceptance |
| #242 | Dashboard route/handler/permission/evidence mapping |
| #243 | Backup/restore, DR, observability, SLO and capacity |
| #244 | Supply-chain, SBOM, signing, release and rollback |
| #245 | Research OS, Virtual Cloud Control Center and Calendar integration |
| #246 | WP31 final integration, release readiness and post-merge verification |

Existing issues retained:
- #174 — all-account tenancy umbrella.
- #165 — reopened because closure conflicted with outstanding target-host acceptance text.
- #166 — Windows PSEC target-host acceptance remains open.

## 8. Dependency graph and execution order

```text
#230 Program
  └─ #231 Baseline/source/test/document traceability
       ├─ #232 Identity contracts + migration + resolver integration
       │    └─ #233 Tenant-scoped stores and ownership
       │         └─ #234 Gateway/Proxy authorization
       │              ├─ #235 Adversarial HTTP matrix
       │              └─ #236 Revocation/lease concurrency races
       ├─ #237 WP-06 Windows protected-state host acceptance
       └─ #238 Windows PSEC host acceptance
            └─ #239 RCEP Runner authority / enrollment / lease enforcement
                 └─ #240 OS isolation and process cleanup acceptance
                      └─ #241 Import/build/preview/test execution acceptance
                           └─ #242 Dashboard end-to-end permission/evidence mapping

#233 + #234 → #243 Operations and recovery controls
#231 + #243 → #244 Supply chain / release / signing / rollback
#232 + #234 + #243 → #245 Cross-repository identity/service adapters
#231–#245 (as applicable) → #246 Final audit and release gate
```

The issue descriptions record explicit `Blocked by` references. GitHub native dependency relationships are not asserted unless independently created and verified; the graph above is the program's explicit tracked dependency contract.

## 9. Merge and completion rules

- Re-fetch PR base/head, reviews, unresolved threads, required contexts and workflow jobs before each merge.
- Re-run checks whenever head or base changes.
- No branch-protection bypass, force-push or stale-base merge.
- Do not merge PRs solely because all visible workflows are green if a required context is missing, skipped or belongs to a different SHA.
- Post-merge verify the merge commit on main.
- Close a task only when source, tests, documentation and acceptance evidence meet its stated criteria.
- PASS, FAIL, SKIPPED, UNKNOWN and IN_PROGRESS remain distinct.

## 10. Next actions

1. Complete #231 by mapping all source/API/Dashboard/test/workflow paths.
2. Resolve #218/#219 exact-head CI, schema/migration parity and reviews.
3. Refresh #222 → #223 → #224 only after each predecessor is integrated.
4. Review #225–#229, then consolidate the documentation index and status pages.
5. Implement WSP-02 through WSP-05 in dependency order.
6. Keep #165/#166 and Terminal execution gates open until genuine host evidence is accepted.
7. Close with #246 only after exact-SHA CI, security review, operational recovery and post-merge evidence.


## 11. Follow-up check refresh — 2026-12-04

After the initial snapshot above, the following exact-head observations were collected:

- PR #218 head `147a602387e243551f7ac82e3b389538b3a02a34`: all seven required contexts SUCCESS. The optional Windows runner acceptance job was SKIPPED. No review approvals/comments observed.
- PR #219 received a corrective test commit because its first control-character test fixture contained literal backslash sequences rather than actual newline/NUL characters. The fixture now uses actual Python control-character escapes on head `6997d6e9490583eea075aa0bba9aeba6e6faa522`. The required checks on this corrected head were queued/in progress at refresh time; do not treat the previous head's results as current.
- PR #225 role matrix was clarified to distinguish tenant membership roles from workspace membership roles, matching the WSP-01A workspace-membership schema. Its refreshed checks were queued/in progress.
- PRs #226, #227, #228 and #229: all seven required contexts observed SUCCESS on their exact heads; optional Windows runner acceptance remained SKIPPED. No review approvals/comments observed. They remain Draft and are not merged.
- PR #247: exact head `a17603fc06b1523008d0e60395e28084f3e15e8e`; validation, Windows recovery and Linux emulator were still in progress, with other required contexts successful. No review approvals/comments observed.

These observations are time-bounded. Re-fetch the current head and required contexts immediately before review or merge.


## 12. Corrected live refresh — 2026-12-04 03:12 ICT

This addendum supersedes only the time-sensitive PR/check observations above; the original snapshot remains historical.

### Exact-head PR checks

| PR | Current observed head | Base | Required contexts | Review state | Decision |
|---|---|---|---|---|---|
| #247 | cbf200826b9692799ea2ded45598831b4e71dc34 | main @ b805b4a... | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Draft; content review still required |
| #218 | 147a602387e243551f7ac82e3b389538b3a02a34 | main | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Draft; review required |
| #219 | 6997d6e9490583eea075aa0bba9aeba6e6faa522 | main | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Draft; review required |
| #222 | 951cf438ef34924bae684e60124f145bb2d76581 | #219 branch at older base SHA | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Stacked; refresh after #219 |
| #223 | 606ec8815e592b452d78944611a5977b2119bae1 | #222 branch | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Stacked; refresh after #222 |
| #224 | fe065d8aa0721a8389935e75900ceba59b352504 | #223 branch | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Stacked; refresh after #223 |
| #225 | 0ab770e87196825a4c3a938ba88d0e89fd3a7ac3 | main | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Draft; review required |
| #226 | 2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12 | main | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Draft; review required |
| #227 | 20ef90338169a58ea04a8e863cb8e7ec75ac1580 | main | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Draft; review required |
| #228 | 1d1b0c67b21433ed4d3c2675f38f11a5d457f299 | main | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Draft; review required |
| #229 | 7554c8f10a3bbbe6b0640baab0c820aa145fa4a6 | main | All 7 SUCCESS; optional self-hosted Windows runner acceptance SKIPPED | No reviews returned | Draft; review required |

Checks above are the seven required contexts in the active main ruleset. The skipped optional self-hosted Windows acceptance is not a PASS and none of these PRs is approved/merged by this observation.

### Main documentation freshness findings

At main SHA b805b4acad967116d124ed0b8b4ef49e451c4d6a, the following current documents still carry baseline 0cf72f116fe7deb23561ff6fd6b95e0be94a30b2 dated 2026-11-30: DCP-IMPLEMENTATION-STATUS.md, DCP-REQUIREMENTS-TRACEABILITY.md, and DCP-TEST-AND-ACCEPTANCE-MATRIX.md. The remaining-work inventory's newest append-only checkpoint is 2026-11-25. The roadmap/backlog contain older historical checkpoints and must be source-reconciled, not relabelled wholesale. Task #231 now owns the full append-only refresh and per-requirement evidence mapping.

### Expanded WBS tasks

The program parent #230 now includes additional issues:
- #248 — OIDC issuer/audience-bound identity and session integration (reconcile PRs #188/#196).
- #249 — Application Control Center lifecycle and end-to-end acceptance (reconcile PRs #180/#181).
- #250 — ARPS adaptive reasoning/problem-solving integration (reconcile PRs #205–#209).
- #251 — Runner discovery, host preflight and explicit connection-mode acceptance (reconcile PRs #198/#199/#204).
- #252 — Browser, accessibility, responsive and visual-regression acceptance.

Existing issue dependency references were corrected for #232–#246. The graph remains a textual dependency contract; native GitHub dependency edges are not claimed.

### Corrected dependency summary

- #231 → #232 → #233 → #234 → #235; #236 depends on #233/#234/#235.
- #248 depends on #232 and feeds trusted OIDC principal/session context into #234.
- #237 and #238 are host gates; #251 covers Runner UI/preflight and is a prerequisite to final #239 acceptance.
- #232–#236, #237/#238 and #251 feed #239; #239 feeds #240; #240 and #239 feed executable project acceptance #241.
- #241/#242/#251 feed product UX acceptance #252.
- #233/#234 feed #243; #243 feeds #244; #232/#234/#243 feed #245.
- #249 depends on #232/#233/#234/#241/#242/#244; #250 depends on #231/#232/#234/#239/#241.
- #246 is the final gate after all applicable workstreams #231–#252.

No PR was merged and no production database, secrets, cloud resources, deployment or Terminal execution settings were changed.


## 10. Live work-register refresh — 2026-12-04 execution

This section supersedes the earlier partial PR/issue snapshot above for the live register only. The source baseline remains `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`; the recursive tree API returned 405 entries (376 files + 29 directories, `truncated=false`). Directory-entry counts must not be confused with file counts.

### Open issue register

34 open issues were observed: #165, #166, #174, and #230–#246, #248–#261. The parent delivery program is #230. WP00-A #231 is the first active execution issue. #247 is a prerequisite audit/documentation PR; #263 is a corrective subtask for project discovery. New backlog issues #253–#261 are now represented in the WBS graph (see the expanded WBS section). No issue is marked complete by this inventory.

### Complete open PR metadata snapshot

The following table records exact base/head refs from the live API snapshot. It is a routing register, not a statement that checks passed. Re-fetch exact-head check runs, reviews and review threads immediately before any PR action.

| PR | Base ref (base SHA prefix) | Head ref (head SHA prefix) | Draft | Classification / next action |
|---|---|---|---|---|
| #263 | main (b805b4a) | fix/project-intelligence-split-python-requirements-20261204 (589d3ff) | yes | WP00-A corrective code, realistic root-only manifest regression, and required Recovery trigger repair; seven contexts were created and queued at last check. |
| #262 | main (b805b4a) | automation/dcp-ceep-workflow-20261204 (75a74f0) | yes | CEEP audit workflow candidate; retain draft until workflow and artifact evidence reviewed. |
| #264 | #247 (previous head 0236615) | docs/wp00a-source-api-dashboard-traceability-20261204 (314e58d) | yes | WP00-A source/API/Dashboard/workflow/test traceability first slice; stacked on #247; exact-head checks had not yet appeared at snapshot. |
| #247 | main (b805b4a) | docs/current-main-audit-wbs-20261204 (self-referential; re-fetch live PR head) | no | Current audit/WBS docs; newly refreshed for #253–#261 and live PR metadata; re-fetch exact head before merge. |
| #229 | main (b805b4a) | docs/wsp-01e-01k-tenant-acceptance (7554c8f) | yes | Identity/tenant design docs; reconcile with source and #225–#228. |
| #228 | main (b805b4a) | docs/wsp-01y-02c-operations-governance (1d1b0c6) | yes | Operations/release design docs; not operational acceptance. |
| #227 | main (b805b4a) | docs/wsp-01s-01x-integration-contracts (20ef903) | yes | Runner/provider/API contracts; design candidate. |
| #226 | main (b805b4a) | docs/wsp-01o-01r-execution-security (2ed2031) | yes | Secrets/data/worker trust docs; design candidate. |
| #225 | main (b805b4a) | docs/dcp-master-engineering-governance (0ab770e) | yes | Governance/threat/audit docs; design candidate. |
| #224 | #223 (606ec88) | work/wsp-01d-resource-ownership-inventory (fe065d8) | yes | Stacked ownership inventory; wait for #223 refresh/integration. |
| #223 | #222 (951cf43) | work/wsp-01c-tenant-authorization-after-resolver-v2 (606ec88) | yes | Stacked tenant authorization; wait for #222 refresh/integration. |
| #222 | #219 (3c6c1ae) | work/wsp-01c-identity-resolver-after-01b-v2 (951cf43) | yes | Stacked resolver; base SHA differs from current #219 head and must be refreshed. |
| #219 | main (b805b4a) | work/wsp-01b-identity-migrations-b805b4 (6997d6e) | yes | Identity migration candidate; prerequisite to #222. |
| #218 | main (b805b4a) | work/wsp-identity-integration-b805b4 (147a602) | yes | Canonical identity contract candidate; prerequisite to #219. |
| #217 | main (b805b4a) | integration/wp-psec-trusted-runtime-main-b805b4 (ee62976) | yes | PSEC integration candidate; security review and host acceptance remain. |
| #214 | old main (249560f) | docs/unified-execution-coordinator-plan (ab8becb) | yes | Stale-base architecture docs; reconcile unique content. |
| #211 | old main (249560f) | docs/current-main-remediation-status-20261201 (1087fe3) | yes | Stale audit docs; reconcile unique content with #247. |
| #209 | #208 (eaa0a7a) | feat/arps-4-bounded-experiment-anti-loop (771c01f) | no | ARPS stacked child; wait for #208. |
| #208 | #207 (ec049de) | feat/arps-3-evidence-based-strategy-evaluation (eaa0a7a) | no | ARPS stacked child; wait for #207. |
| #207 | #206 (c2989f2) | feat/arps-2-diagnosis-strategy-proposals (ec049de) | no | ARPS stacked child; wait for #206. |
| #206 | old main (b7276bc) | feat/arps-1-task-contract-schema (209a7cc) | no | ARPS foundation; base is stale relative to current main, refresh after source audit. |
| #205 | old main (b7276bc) | docs/apdcs-arps-adaptive-reasoning-design (50722d9) | no | ARPS design docs; reconcile with #206–#209 and #250. |
| #204 | #199 (dddc5ad) | feat/rcep-2-authenticated-host-preflight-report-20261201 (3606a39) | yes | Stacked Runner UI/preflight; reconcile with #251 and #199. |
| #203 | old resolver branch (2e1adcd) | feat/wsp-01c-tenant-auth-fresh-membership-20261201 (70e8f86) | yes | Older duplicate authorization candidate; compare with #223 before reuse. |
| #202 | old migration branch (9d1cfc0) | feat/wsp-01c-identity-resolver-dependent-20261201b (e2d0d71) | no | Older resolver candidate; compare with #222 before reuse. |
| #200 | main at old SHA (b7276bc) | docs/dcp-master-product-spec-20261201 (6919b0a) | no | Product-spec docs; reconcile with current master backlog. |
| #199 | main at old SHA (b7276bc) | feat/rcep-1-runner-status-selector (3fd75b8) | no | Runner mode selector; reconcile with #251/#239. |
| #198 | old main (249560f) | docs/rcep-0-runner-source-mapping (353bbd5) | no | Runner source-mapping docs; reconcile with #251. |
| #196 | main at old SHA (b7276bc) | feat/wsp-01b-oidc-issuer-bound-sessions (2e3a643) | no | Older OIDC candidate; compare with #188 and #248. |
| #195 | old main (249560f) | feat/wsp-01c-tenant-scoped-authorization-main (aa05a10) | no | Older tenant auth candidate; compare with #223. |
| #192 | old main (249560f) | feat/wsp-01c-synthetic-identity-migrations-main (9d1cfc0) | no | Older synthetic identity migration; compare with #219/#222. |
| #190 | main at old SHA (b7276bc) | docs/wsp-01c-identity-persistence-migration (a04b58a) | no | Persistence design docs; reconcile with #229. |
| #188 | old main (249560f) | feat/oidc-assertion-v2-issuer-bound-pr (025d68a) | no | OIDC assertion candidate; reconcile with #196/#248. |
| #187 | #185 (6346f84) | feat/wsp-01b-sqlite-backup-rehearsal (c4627d1) | no | Stacked backup rehearsal; prerequisite relation to #243, disposable data only. |
| #186 | #184 (815591c) | docs/wsp-01b-identity-authority-decision (472ae11) | no | Stacked identity ADR; reconcile with #218/#219. |
| #185 | #184 (815591c) | feat/wsp-01b-readonly-store-diagnostics (6346f84) | no | Stacked read-only store inventory; reconcile before reuse. |
| #184 | #183 (69591ff) | feat/wsp-01b-storage-inventory (815591c) | no | Stacked store inventory; reconcile with #224. |
| #183 | old main (249560f) | feat/wsp-01a-identity-tenant-contract (6ca829c) | no | Older identity contract; compare with #218. |
| #181 | main at old SHA (b7276bc) | feature/appctrl-domain-contract-20261130 (2ab68b9) | no | App Control contract; reconcile with #249. |
| #180 | old main (249560f) | feature/application-control-foundation-20261130 (31c74fc) | no | App Control foundation; reconcile with #181/#249. |

### Current execution sequence

1. Finish the PR #263 source fix gate; do not merge while any required context is pending. Windows runner acceptance is optional/skipped and is not host acceptance.
2. Re-review and refresh PR #247 against this complete register; it is a documentation-only audit and cannot claim runtime acceptance.
3. Complete WP00-A #231 route/source/test/workflow and Dashboard crosswalk, then close only when every acceptance item has evidence or explicit UNKNOWN.
4. Start #232 canonical identity/tenant contract integration; resolve duplicate/older PRs #183–#203 against #218/#219/#222/#223/#224 before any merge.
5. Continue strictly by dependency: #233 → #234 → (#235, #236) → #239; handle #237/#238 target-host gates separately; then #240 → #241 → #242/#252 and downstream operational/release/integration tasks.
6. Treat #248–#261 as explicit additional workstreams; honor their individual prerequisites and exclusions. #260 requires a Phase A GO decision before Phase B.

**Audit status remains IN_PROGRESS.** This register does not contain fresh exact-head check-run results for all 39 PRs, nor does it prove source-to-test completeness or target-host acceptance. Those are outstanding WP00-A deliverables.


### Post-snapshot PR head note

PR #263 head advanced from `6a05a26` to `589d3ffbabbc5f8103d4ee3168ce88894d84e289` after correcting fixture realism, root-only manifest classification and Recovery required-check trigger behavior. PR #264 head is `7c893cbbd67733e51c24e62a058d18413902cfa5`, based on the then-current #247 head `02366153f2f8baa0f577e51ed8bee2317f974ad8`. Both require live exact-head re-fetch before acceptance. The #247 row is deliberately self-referential; its exact current head must always be read from the live PR metadata because any update to this audit changes its own head SHA.


### Documentation index audit

At the latest audit head, all 89 relative Markdown links in `docs/INDEX.md` resolve to tracked paths. One duplicate link to `DCP-WP-01-17-ATOMIC-ACCEPTANCE-MAP-2026-11-25.md` was removed; the canonical descriptive entry remains. The relative `../checkpoints/DCP-CEEP-CONTINUITY.md` link resolves correctly. Re-run link validation if the index changes again.


### Backlog document reconciliation

The expanded #248–#261 issue-backed scope is now referenced in both `DCP-MASTER-FEATURE-BACKLOG.md` and `DCP-REMAINING-WORK-INVENTORY.md`, while the WBS graph remains the authoritative dependency register. These additions register work only; they do not promote any capability to implemented or accepted.


## Current-main refresh — 2026-12-04 (after PR #267)

- Canonical `main` SHA: `a2213b3d6bb4ee23abe19040c7b00fddd3447127`.
- Recursive tree: 408 entries = 379 files + 29 directories; `truncated=false`. Current path counts: 92 files under `docs/`, 125 under `tests/`, 107 under `tools/`, and 10 GitHub Actions workflows.
- Open GitHub register at this checkpoint: 35 issues and 39 pull requests. The register is live metadata and must be re-fetched before subsequent decisions.
- PR #267 merged normally to main at `a2213b3d6bb4ee23abe19040c7b00fddd3447127`. It adds the scheduled/manual DCP Automation Controller, focused unit tests and a dependency-aware read-only queue artifact.
- Post-merge main push runs on the exact merge SHA: Validate Control Plane run `47312744140`, Local-first Minimal Emulator run `47312744080`, and Cross-platform Recovery Acceptance run `47312744453` all completed SUCCESS. The optional self-hosted Windows runner acceptance job was SKIPPED and is not counted as host acceptance.
- Automation Controller PR validation on the same SHA completed successfully (run `47312754110`). Artifact `15828194693` records `open_issues=35`, `ready_candidates=0`, `blocked_ready_issues=0`, `untriaged_open_issues=35`. No issue currently carries the explicit `dcp:automation-ready` label. The controller performs planning only: repository mutations, code execution and merges are disabled.
- PR #265 merged the current main ancestry into the audit branch normally at `f6b0bea1a35131fb155d148e521661548e0fcd79`; PR #247 is now based on main `a2213b3d6bb4ee23abe19040c7b00fddd3447127` and must pass fresh exact-head checks before merge.
- WP00-A #231 remains the active first execution issue. PR #264 remains a partial, stacked traceability slice; it is not acceptance. Continue the exact route/method/auth/tenant/store/audit/test crosswalk and reconcile the issue #266 correction.
- Issue #266 was corrected after source re-verification: Gateway `do_GET` already implements Bearer-protected `GET /v1/runners/{id}`; the remaining gap is runtime HTTP coverage for existing/unknown/malformed IDs, redaction and no provider mutation. This is a test gap, not a missing handler.
- Execution order remains #231 → #232 → #233 → #234 → (#235, #236), with #237/#238 host gates feeding #239 → #240 → #241 → #242; #243/#244/#245 and final #246 follow the master WBS. No Terminal execution, cloud provisioning, production DB mutation, secrets changes, deployment or runner enrollment is authorized.


## Post-PR #268 current-main refresh — 2026-12-04

- Latest `main` SHA: `a9d5896aadb5650add72238f8befe89aff09c3ad`.
- Recursive tree remains complete: 408 entries = 379 files + 29 directories; 92 docs, 125 test files, 107 tools files and 10 workflows.
- Open register at this checkpoint: 35 issues and 39 PRs (re-fetch before decisions).
- PR #268 merged the Linux Bubblewrap process cleanup fix. The workload is configured as PID 1 in its isolated PID namespace, and the real forked-descendant timeout regression passes. PR checks passed all seven required contexts; Ubuntu host acceptance passed 5/5. This fixes the specific CI regression only; WP-18 #240 remains open for complete Linux/Windows/macOS isolation, crash/lease-loss cleanup and target-host evidence. Terminal templates remain disabled.
- Post-merge main runs on this exact SHA all passed: Validate Control Plane `47315459765`, Local-first Minimal Emulator `47315459691`, and Cross-platform Recovery Acceptance `47315460025`. Optional self-hosted Windows runner acceptance was SKIPPED.
- PR #269 merged main into the audit branch at `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`. PR #247 is now base `main@a9d5896aadb5650add72238f8befe89aff09c3ad`, head `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`; its fresh exact-head checks are running.
- PR #264 remains a stacked WP00-A traceability slice and its branch still requires merge-forward synchronization with the latest audit branch before acceptance.
- WP00-A #231 remains IN_PROGRESS. Do not start #232 until the complete source/API/Dashboard/test/workflow traceability and old-PR reconciliation satisfy #231.
