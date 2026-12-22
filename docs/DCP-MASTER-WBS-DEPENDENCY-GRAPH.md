# DCP Master Work Breakdown and Dependency Graph

**Status:** ACTIVE DELIVERY REGISTER  
**Parent program:** [#230](https://github.com/phakphum12345/development_control_platform/issues/230)  
**Baseline for planning:** `main@75b6a8b1d90251c2969e3899a78396e8673fae73`  
**Rule:** This register tracks work and dependencies; it does not claim that any open PR or planned acceptance is complete.

## 1. Work package register

| ID | GitHub task | Scope | Depends on | Exit evidence |
|---|---|---|---|---|
| WP00-A | #231 | Repository/source/API/Dashboard/test/workflow/docs inventory | Current main SHA | Complete route/source/test map |
| WSP-01 | #232 | Identity schemas, issuer+subject, migration, resolver, membership | #231; PR #218/#219/#222 | Consistent contract and migration/resolver evidence |
| WSP-02 | #233 | Tenant ownership in every persistent store | #232; PR #224/#229 | Two-tenant migration and store tests |
| WSP-03 | #234 | Gateway + Local Auth Proxy route authorization | #232, #233; PR #225/#229 | Every protected route/method scoped |
| WSP-04 | #235 | Cross-tenant adversarial HTTP tests | #234 | No data/side-effect leakage across all route families |
| WSP-05 | #236 | Membership revocation and lease races | #233, #234 | Deterministic concurrency invariants |
| WP-06 | #237 | Windows protected bootstrap host acceptance | Existing WP-06 PR chain #210/#212/#213 | Final reviewed source SHA + full NTFS host artifact |
| WP-PSEC | #238 | Windows trusted runtime host acceptance | WP-06 as applicable; PR #217/#173 | Required PSEC capabilities all PASS on supported host |
| RCEP | #239 | Runner enrollment, connection, collaboration and execution authority | #232–#236; #237/#238 | Active tenant-bound lease and revocation tests |
| WP-18 | #240 | Linux/Windows/macOS isolation and process cleanup | #238/#239 | Platform host acceptance; templates remain disabled until PASS |
| IMP/BUILD/TEST | #241 | Import, snapshot, build, preview, browser test and artifacts | #234/#239/#240 | Real supported-host end-to-end evidence |
| Dashboard | #242 | UI → API → policy → store → test mapping | #231/#234/#235 | No unmapped interactive route; authenticated E2E; missing project flows remain NOT_TESTED/BLOCKED with owner links |
| OPS | #243 | Backup/restore, DR, observability, SLO, capacity, incident | #233/#234 | Restore drills, measured SLO/capacity and incident exercises |
| SEC/REL | #244 | Dependency/workflow security, SBOM, signing, release/rollback | #231/#243 | Source-bound SBOM/provenance/signature and rollback rehearsal |
| DCP Integration | #245 | Research OS/VCCC/Calendar service contracts | #232/#234/#243 | Versioned service contracts and isolated domain DBs |
| WP31 | #246 | Final audit, release readiness, post-merge verification | Applicable #231–#245 | Complete exact-SHA evidence and residual-risk register |

## 2. PR-to-work mapping

### Identity chain
- #218 — WSP-01A identity/tenant/workspace contracts.
- #219 — WSP-01B SQLite identity migration foundation.
- #222 — WSP-01C verified identity resolver and personal tenant provisioning.
- #223 — database-backed tenant authorization.
- #224 — resource ownership inventory.
- Required order: #218 → #219 → #222 → #223 → #224. Refresh every stacked base and rerun all required checks after integration.

### Design/governance documents
- #225 — master engineering/acceptance plan, threat model, privilege matrix and audit events.
- #226 — secrets/key lifecycle, data classification/retention, worker trust/isolation and job lease protocol.
- #227 — runner enrollment, provider routing, Gateway API, service trust, event/message and artifact provenance contracts.
- #228 — deployment/rollback, disaster recovery, SLO/observability, capacity, supply chain and governance.
- #229 — tenant migration, Gateway authorization, ownership enforcement, adversarial HTTP, concurrency and operational runbooks.
- These remain design candidates until reviewed, integrated and reflected in source-backed acceptance.

### Older PR reconciliation
- #211, #214 and #217 are older open branches based on older main snapshots. Reconcile their unique changes against current main; do not merge stale branches wholesale.
- #183–#203 contain prior identity/tenancy candidate work. Determine superseded vs reusable commits before merging; avoid duplicate identity resolvers, migrations or authorization paths.
- #165 and #166 are target-host acceptance gates, not substitutes for PR CI.

## 3. Hard dependency rules

1. Identity must be canonical before tenant ownership is backfilled.
2. Store-level tenant scoping must exist before route-level multi-tenant acceptance.
3. Route enforcement must exist before adversarial HTTP acceptance can pass.
4. Revocation and lease fencing must be proven before worker execution can be enabled for multiple tenants.
5. OS isolation and target-host acceptance must pass before Terminal templates or arbitrary project execution are enabled.
6. Dashboard controls depend on server-side authorization; visual controls are not security controls.
7. Operations/recovery and release security depend on stable ownership, audit and exact-source provenance.
8. Cross-repository service adapters depend on canonical identity and explicit audience/scope grants.
9. Final release acceptance depends on post-merge verification and exact SHA evidence for every applicable workstream.

## 4. Non-negotiable constraints

- No production DB migration without separate authorization and verified backup/restore.
- No default-tenant assignment for ambiguous legacy resources; quarantine instead.
- No GitHub Secrets or credential changes without explicit permission.
- No paid cloud provisioning or production deployment without explicit approval.
- No branch-protection bypass, force-push or merge on stale checks.
- No Terminal enablement until OS isolation and host acceptance pass.
- Preserve Research OS Friend as AI provider/usage/policy authority.
- Preserve Virtual Cloud Control Center as a client/adapter.
- Preserve separate Calendar and other domain APIs/databases.

## 5. Work tracking rules

Each issue must carry:
- exact scope and excluded scope;
- prerequisite issue/PR IDs;
- acceptance tests and required evidence;
- exact base/head SHA;
- owner/reviewer;
- blockers and residual risks;
- post-merge verification SHA.

A dependent task may be developed in parallel only when it does not consume unaccepted interfaces or weaken the gate. It cannot be closed until its blockers are accepted.


## 6. Expanded WBS — 2026-12-04

The following tasks extend the original 16-workstream register; they are not evidence of implementation completion.

| ID | GitHub task | Scope | Depends on | Exit evidence |
|---|---|---|---|---|
| WSP-01L | #248 | OIDC issuer/audience-bound identity and session integration; reconcile #188/#196 | #232 | Issuer/client/tenant-bound sessions, key rotation/revocation tests |
| APPCTRL | #249 | Application Control Center lifecycle; reconcile #180/#181 | #232/#233/#234/#241/#242/#244 | Versioned state machine, tenant-scoped API, provenance and E2E |
| ARPS | #250 | Adaptive reasoning, evidence-based proposals, bounded experiments; reconcile #205–#209 | #231/#232/#234/#239/#241 | Bounded task contract, anti-loop, approval and audit evidence |
| RCEP-UI | #251 | Runner discovery, authenticated host preflight and explicit mode UI; reconcile #198/#199/#204 | #231/#232/#234; prerequisite to final #239 acceptance | Read-only preflight, freshness, authorized mode transition and E2E |
| UXQA | #252 | Browser matrix, accessibility, responsive and visual regression | #242/#251 | Playwright artifacts, accessibility evidence and reviewed visual baselines; #241 feature flows are consumer inputs, not prerequisites |

## 7. Corrected dependency graph

#230 Program
  └─ #231 Source/API/Dashboard/test/workflow/docs inventory
       └─ #232 Canonical identity + membership integration
            ├─ #248 OIDC issuer/audience-bound sessions
            └─ #233 Tenant-scoped stores and ownership
                 └─ #234 Gateway/Proxy authorization (consumes #248 trust context)
                      ├─ #235 Adversarial HTTP tests
                      └─ #236 Revocation/lease concurrency (depends on #233/#234/#235)
#237 WP-06 Windows host gate ─┐
#238 PSEC Windows host gate ──┼─ #239 Runner execution authority
#251 Runner UI/preflight ─────┘        │
                                      ▼
                                  #240 OS isolation
                                      │
                                      ▼
                                  #241 Import/build/preview/test
                                      │
                           ┌──────────┴─────────┐
                           ▼                    ▼
                       #242 Dashboard        #252 UXQA

#233 + #234 → #243 Operations/DR → #244 Supply chain/release
#232 + #234 + #243 → #245 Cross-repository integration
#232 + #233 + #234 + #241 + #242 + #244 → #249 Application Control Center
#231 + #232 + #234 + #239 + #241 → #250 ARPS
#231–#252 (applicable predecessors) → #246 Final audit/release gate

## 8. Dependency integrity and GitHub relationship limitations

Issue bodies #232–#246 were corrected to use actual issue numbers and avoid the previous off-by-one references and #245 self-dependency. New issues #248–#252 include explicit prerequisites. This is a textual graph only: no native GitHub blocked-by relationship was created or verified through the available repository actions.

## 9. Current review gate

As refreshed on 2026-12-04 03:12 ICT, PRs #247, #218, #219 and #225–#229 have all seven required contexts SUCCESS on their observed heads, but remain Draft with no reviews returned. PRs #222–#224 have green observed checks but are stacked and must be refreshed in order. Re-fetch before any merge; user authorization is still required.


## 8. Expanded WBS — additional backlog issues #253–#261

These issues are in the same parent program but are downstream capabilities, not prerequisites for the first identity/tenant integration chain. Their scope must not be promoted to implementation acceptance merely because the issue is registered.

| ID | GitHub task | Scope | Depends on | Exit evidence |
|---|---|---|---|---|
| DEVX | #253 | Project-scoped File Explorer, Code Editor, visual Git workspace | #231, #232–#234, #242; #239 for Runner/remote Git mutations; #252 | Path-safe read/write, reviewable diffs, scoped Git actions, audit and UI acceptance |
| FLOW | #254 | Typed visual workflow authoring over existing DCP jobs/policies | #231, #232–#234, #239–#242, #252 | Versioned typed graph, static safety validation, bounded execution, durable recovery and adversarial tests |
| DATA | #255 | Isolated test database/environment studio | #231–#234, #241, #243, #244 | Disposable per-tenant DBs, production-target denial, secret redaction, restore and teardown evidence |
| OPS-UPGRADE | #256 | DCP self-test, safe upgrade, rollback and recovery point | #231, #243, #244; final verification #246 | Source-bound package, recoverable checkpoint, interrupted-upgrade and rollback drills |
| EXT | #257 | Signed, least-privilege plugin/adapter registry | #231–#234, #239, #240, #244, #245 | Signature/provenance validation, revocable tenant grants, isolated execution and adversarial tests |
| TERM-AUTHORING | #258 | Inert command-pack import and typed command builder | #231–#234, #239, #240, #242, #252 | Strict schema, disabled imported proposals, structured argv preview and no execution enablement |
| QA-API-PERF | #259 | API contract, performance and bounded load testing | #231, #234, #235, #241, #243, #252 | Route contract matrix, reproducible bounded load results and tenant fairness evidence |
| COLLAB | #260 | Collaboration, bug tracking and release coordination scope decision | #231–#234, #242, #243, #252 | Explicit Phase A GO/DEFER decision; Phase B remains blocked until GO |
| SCALE | #261 | Multi-runner scheduling and provider adapter readiness (cloud disabled) | #231–#234, #236, #239, #243–#245 | Local/mock multi-runner fairness, lease fencing and provider-denial evidence; cloud remains OFF |

### Additional dependency constraints

- #253–#261 all depend on the WP00-A inventory and must reuse canonical identity, scoped stores and Gateway authorization; none may create parallel tenant or permission models.
- #254, #257 and #258 must use existing governed job/Runner paths; no arbitrary shell or privileged in-process plugin loading.
- #255 is test-only and must deny production/private DB endpoints by default.
- #256 is separate from application publishing in #244; no automatic self-upgrade or production mutation.
- #260 is a scope-decision task. Do not start Phase B implementation unless Phase A explicitly records GO.
- #261 may implement local/mock scheduling and typed provider adapters only. Cloud/VM/deployment and provider activation remain disabled.
- #246 remains the final acceptance parent for all applicable workstreams, including #253–#261 only if the parent program explicitly includes those capabilities in release scope.


## Execution checkpoint — 2026-12-04

Current main: `a2213b3d6bb4ee23abe19040c7b00fddd3447127` (379 files; 92 docs; 125 tests; 107 tools; 10 workflows). PR #267 merged and the read-only controller is active on schedule/manual dispatch; its queue currently has 0 ready candidates because no issue is explicitly labeled `dcp:automation-ready`. It is not an autonomous code executor.

The authoritative next task is WP00-A #231. Do not start #232 until #231's full inventory, exact route/method mapping, Dashboard action map, module/test/workflow traceability, stale-document reconciliation and current PR register meet acceptance. The corrected #266 follow-up is runtime GET test coverage, not missing Gateway handler implementation.


## Post-PR #268 current-main refresh — 2026-12-04

- Latest `main` SHA: `a9d5896aadb5650add72238f8befe89aff09c3ad`.
- Recursive tree remains complete: 408 entries = 379 files + 29 directories; 92 docs, 125 test files, 107 tools files and 10 workflows.
- Open register at this checkpoint: 35 issues and 39 PRs (re-fetch before decisions).
- PR #268 merged the Linux Bubblewrap process cleanup fix. The workload is configured as PID 1 in its isolated PID namespace, and the real forked-descendant timeout regression passes. PR checks passed all seven required contexts; Ubuntu host acceptance passed 5/5. This fixes the specific CI regression only; WP-18 #240 remains open for complete Linux/Windows/macOS isolation, crash/lease-loss cleanup and target-host evidence. Terminal templates remain disabled.
- Post-merge main runs on this exact SHA all passed: Validate Control Plane `47315459765`, Local-first Minimal Emulator `47315459691`, and Cross-platform Recovery Acceptance `47315460025`. Optional self-hosted Windows runner acceptance was SKIPPED.
- PR #269 merged main into the audit branch at `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`. PR #247 is now base `main@a9d5896aadb5650add72238f8befe89aff09c3ad`, head `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`; its fresh exact-head checks are running.
- PR #264 remains a stacked WP00-A traceability slice and its branch still requires merge-forward synchronization with the latest audit branch before acceptance.
- WP00-A #231 remains IN_PROGRESS. Do not start #232 until the complete source/API/Dashboard/test/workflow traceability and old-PR reconciliation satisfy #231.

## 2026-12-19 — Atomic child-issue decomposition for remaining broad work packages

The following child Issues split the broad acceptance scopes in #241, #243, #244 and #245 into independently reviewable work. They remain subordinate to their parent work packages; creating them is planning registration, not implementation or acceptance evidence.

| Parent | Child | Atomic scope | Key dependency / exit evidence |
|---|---|---|---|
| #243 OPS | #421 | Cross-store recovery points and consistency reconciliation | #233/#234/#381; verified multi-store manifest, consistency and interrupted restore tests |
| #243 OPS | #422 | Artifact/object-store backup and isolated restore | #233–#235; metadata/blob digest binding and isolated restore tests |
| #243 OPS | #423 | Backup encryption, key custody and key-loss recovery | #232–#234; synthetic custody/rotation/revocation/key-loss tests; no live keys |
| #243 OPS | #424 | Tenant-safe telemetry redaction, retention and cardinality | #232–#235; log/metric/trace redaction and tenant-isolation tests |
| #243 OPS | #425 | Measurable SLI/SLO, approved RTO/RPO and alert policy | #421–#424; reproducible metrics; targets remain unapproved until an explicit decision |
| #243 OPS | #426 | Tenant quota, capacity and scheduling fairness | #233–#236/#239; deterministic fairness and bounded-load evidence |
| #243 OPS | #427 | Incident response, recovery exercises and postmortems | #421–#425; tabletop evidence and corrective-action traceability |
| #244 SEC/REL | #428 | Dependency, workflow permission and action supply-chain hardening | #231/#243; workflow pinning, least privilege and scanning checks |
| #244 SEC/REL | #429 | Source-bound SBOM and build provenance | #428; exact source SHA/artifact digest binding and tamper rejection |
| #244 SEC/REL | #430 | Release artifact signing, verification and key rotation | #428/#429/#423; authorized signer and signature/revocation tests |
| #244 SEC/REL | #431 | Staged release, integrity gate and rollback rehearsal | #243/#428–#430; isolated promotion/rollback evidence |
| #245 Integration | #432 | Research OS Friend provider/service contract adapter | #232/#234/#243; Research OS retains provider/usage/cost authority |
| #245 Integration | #433 | VCCC client/adapter boundary | #232/#234/#243; VCCC retains cloud resource/provisioning authority |
| #245 Integration | #434 | Calendar service adapter and isolated domain authority | #232/#234/#243; Calendar retains its API/database and domain rules |
| #241 IMP/BUILD/TEST | #435 | Immutable import snapshot and source-revision verification | #231–#234; immutable Git SHA/local fingerprint and path-safety tests |
| #241 IMP/BUILD/TEST | #436 | Framework/toolchain detection and safe dependency preparation | #231/#233/#234/#239/#240/#244; deterministic detection and install-policy tests |
| #241 IMP/BUILD/TEST | #437 | Bounded build/preview process lifecycle and artifact integrity | #233/#234/#239/#240/#243; timeout/cancel/revoke/cleanup/provenance tests |
| #241 IMP/BUILD/TEST | #438 | Authenticated preview, Playwright journey and evidence bundle | #232–#236/#239/#240/#242/#243; traced positive/negative E2E evidence |

### Decomposition rules

- Existing parent Issues remain OPEN until all applicable child acceptance criteria are met or explicitly dispositioned.
- Child work may prepare designs, contracts and synthetic tests while predecessors are pending, but cannot claim runtime/production acceptance or bypass the dependency graph.
- #381 remains a single-database backup/restore foundation; it does not close #243 or replace #421/#422.
- #256 remains the DCP self-upgrade work package; #431 covers the broader release pipeline and its isolated rollback rehearsal.
- #432–#434 preserve separate application-domain APIs and databases. DCP does not become the AI provider, cloud provisioner or Calendar domain owner.
- #435–#438 do not authorize arbitrary project-code execution, Terminal enablement, public deployment or production publication.
- This addendum records issue registration only; every task still requires exact-SHA implementation, tests, review, required CI and post-merge verification.

## 2026-12-19 — Atomic decomposition of remaining product backlog packages

The broad backlog packages #253–#261 were reviewed against current source/docs. The following child Issues split the outstanding scopes. Existing implementation checkpoints were treated as partial foundations, not repeated as new work.

| Parent | Child | Atomic scope | Exit evidence / dependency |
|---|---|---|---|
| #253 DEVX | #440 | Project-scoped read-only File Explorer and content browsing | Path-safe tenant/project/snapshot reads; #231–#234/#242/#252 |
| #253 DEVX | #441 | Reviewable project edit proposals and controlled apply | Exact-diff/base approval, stale-SHA fencing, idempotent write recovery; #231–#234/#239/#243 |
| #253 DEVX | #442 | Visual Git status/history/branch/conflict inspection | Read-only repository/ref-bound UI and route tests; #231–#234/#242/#252 |
| #253 DEVX | #443 | Scoped Git branch/commit/push/PR lifecycle | Separate mutation capabilities, exact-ref authorization and audit; #231–#234/#239/#244/#252 |
| #254 FLOW | #444 | Versioned workflow graph schema/static validator | Deterministic side-effect-free graph validation; #231–#234 |
| #254 FLOW | #445 | Typed node catalog, bindings and capability policy | All nodes map to existing Gateway operations; no parallel policy engine; #444/#239/#240/#241/#244 |
| #254 FLOW | #446 | Durable workflow execution via existing JobStore/Runner leases | Checkpoint, retry, cancel and fencing tests; #239/#240/#233–#236 |
| #254 FLOW | #447 | Visual editor, preview, versioning and recovery UX | Browser/accessibility evidence; #242/#252/#444/#445 |
| #255 DATA | #448 | Tenant-scoped environment profiles and secret references | Typed/redacted profiles; production target denial; #232–#234/#243/#244 |
| #255 DATA | #449 | Isolated per-tenant disposable test DB lifecycle | Cross-tenant isolation, cleanup and endpoint denial; #232–#234/#241/#243/#426 |
| #255 DATA | #450 | Safe schema migration and seed dry-run | Side-effect-free dry-run and approved disposable execution; #448/#449 |
| #255 DATA | #451 | Disposable DB snapshot/restore/schema diff/teardown | New-location digest-verified restore and idempotent cleanup; #421–#423/#449/#450/#243 |
| #256 OPS-UPGRADE | #452 | Upgrade package provenance/signature/compatibility verifier | Synthetic tamper/revocation/downgrade rejection; #428–#430/#243 (parent #256 is tracking only) |
| #256 OPS-UPGRADE | #453 | Upgrade preflight and recoverable checkpoint contract | Read-only preflight; immutable verified checkpoint; #421/#423/#428–#430 (parent #256 is tracking only) |
| #256 OPS-UPGRADE | #454 | Resumable staged upgrade and rollback triggers | Fault-injected state-machine recovery; #452/#453/#243/#430 (parent #256 is tracking only) |
| #256 OPS-UPGRADE | #455 | Upgrade/rollback adversarial acceptance harness | Disposable matrix, data preservation and recovery evidence; #452–#454/#243/#244; #246 consumes evidence downstream |
| #258 TERM-AUTHORING | #456 | Strict script-file import and command-pack export | Inert proposals, schema/provenance round trip; no command execution |
| #258 TERM-AUTHORING | #457 | Inert command-template edit/version/workspace binding/revocation | Stale-review invalidation and immediate deny after revoke; #231–#234/#242/#252 |
| #259 QA-API-PERF | #458 | Route/schema/authorization contract coverage inventory | Every in-scope route/method maps to tests and policy; #231/#234–#236/#242 (parent #259 is tracking only) |
| #259 QA-API-PERF | #459 | Reproducible bounded performance/capacity baselines | Exact-SHA local benchmark with reproducible workload; #243/#425/#426 |
| #261 SCALE | #468 | Local multi-runner scheduling, fairness and lease-fencing | Deterministic concurrency invariants; #233–#236/#239/#426 (parent #261 is tracking only) |
| #261 SCALE | #469 | Typed provider readiness and explicit cloud-denial contracts | No provider call on denial; all cloud actions remain OFF; #232–#236/#239/#243/#244/#245/#426 (parent #261 is tracking only) |

### Remaining package disposition

- #257 EXT overlaps the shared UAC-00 plugin/provider architecture in docs/automation-center/PLUGIN_FRAMEWORK.md; keep one canonical plugin trust/manifest model and reconcile the EXT scope against UAC-00 before creating duplicate child work. #428–#430 supply shared dependency, SBOM, provenance and signing controls.
- #260 COLLAB remains a Phase A GO/DEFER decision. Do not create Phase B implementation work until a decision is recorded.
- #456/#457 cover only command-pack/script-file and template lifecycle gaps; current inert JSON import, owner review and typed preview foundations are not re-opened. All built-in Terminal templates remain disabled until #240 and explicit authorization gates pass.
- #468/#469 are local/mock contracts only. Cloud provisioning, VM creation, deployment, credentials and automatic provider fallback stay OFF.
- These registrations do not close parent Issues. Every child needs exact-SHA implementation, tests, security review where applicable, required checks and post-merge verification.


### Dependency integrity correction — 2026-12-19

The parent column records program ownership only; a child issue must not list its own parent as a blocking prerequisite. Downstream work must not block an upstream child when the upstream parent cannot close until that child is accepted. The canonical child dependency descriptions were corrected accordingly:

- #421–#427 are independent of parent #243; #423 does not depend on #244, #426 does not depend on downstream #259/#261, and #427 does not depend on #244.
- #428–#430 are independent of parent #244. #431 depends on OPS evidence and #428–#430, not #256 or final gate #246.
- #432–#434 are independent of parent #245; #435–#437 are independent of parent #241.
- #438's own browser/accessibility deliverable can feed #252; #252 is not a blocker because #252 already depends on #241.
- #426 is an input to #459/#468/#469 rather than waiting on those downstream work packages.

This removes parent/child and upstream/downstream cycles; all exact child descriptions remain the authoritative acceptance source.

## 2026-12-19 — UAC-00 child work-package registration

UAC-00 (#315) already contains 15 design documents and source/reuse inventory. This register turns its remaining UAC-01 through UAC-12 implementation/acceptance gaps into independently reviewable child Issues. UAC-00 source route-collision work package 1 is already represented by PR #383 and is not duplicated here.

| Parent | Child | Work package | Dependency / exit evidence |
|---|---|---|---|
| #315 UAC | #470 | Source-backed architecture, API ownership and threat-model contract closeout | PR #383 route/method map; #232–#234; docs distinguish implemented/proposed/blocked |
| #315 UAC | #471 | Canonical plugin manifest, registry and quarantined OpenAPI validation | #470; #232–#234; #428–#430; no code execution in Gateway |
| #315 UAC | #472 | Provider account consent, encrypted credential reference and revocation | #470/#471; #232/#234/#243/#423; synthetic vault only until approval |
| #315 UAC | #473 | Local runtime registry and read-only capability discovery | #470; #232/#234/#239/#240; #237/#238 for host acceptance |
| #315 UAC | #474 | Least-privilege GitHub Actions dispatch and workflow evidence adapter | #470/#472; #232/#234/#236/#368/#370/#243/#428 |
| #315 UAC | #475 | Pure cross-runtime planner and deterministic job preview | #470–#473; FLOW graph/catalog #444/#445; no Job or provider side effect |
| #315 UAC | #476 | Dashboard Automation Center runtime/plugin/account/evidence views | #470–#475 as applicable; #242/#252; server-authoritative API |
| #315 UAC | #477 | Guarded dispatch, approval binding and evidence verification | #474/#475; #232–#236/#368/#370/#239/#243/#428–#430 |
| #315 UAC | #478 | Hybrid runtime DAG and tenant-safe artifact transfer | #475/#477; #233–#236/#422/#243/#428–#430; verified artifact edges |
| #315 UAC | #479 | Additional provider adapter catalog and custom OpenAPI contract tests | #471/#472/#474; #428–#430; named Research OS/VCCC/Calendar work stays #432–#434 |
| #315 UAC | #480 | VRAM read-only status and preview integration adapter | #298/#301–#304; #232/#234/#243/#245; no host apply |
| #315 UAC | #481 | UAC security, resilience, accessibility and release evidence gate | #470–#480; #232–#245/#252/#428–#430; report feeds #246 |

### UAC decomposition boundaries

- #315 is the tracking parent, not a blocking prerequisite for its child work. Upstream children do not wait on downstream parent closure.
- #383 remains the source of truth for UAC-00 route collision/method authorization crosswalk; #470 consumes that evidence and closes the remaining cross-document/API ownership decisions.
- #253/#254/#241/#245/#257 remain canonical owners for DEVX, generic visual workflows, import/build, named-domain integration and extension product scope. UAC reuses them rather than building parallel stores, schedulers, DAG engines, domain adapters or plugin trust systems.
- #368 owns tenant-to-repository grants; #370 owns pending-intent expiry/reconciliation; #236 owns revocation/lease concurrency. UAC must consume these authorities.
- #428–#430 own shared dependency/provenance/signing controls. UAC plugin packages and GitHub workflows do not invent a second supply-chain authority.
- #480 consumes VRAM #298/#301–#304 through the VRAM Core contract. It cannot apply ZRAM, swap, pagefile, cache, kernel or service settings.
- #481 is a UAC-specific evidence roll-up. #246 remains the repository-wide final integration gate and consumes the UAC report; #246 is not a prerequisite for #481.
- UAC implementation issues start with mocks, contracts and read-only/preview behavior. Real account connections, third-party execution, Runner enrollment, host mutation, Terminal enablement, cloud provisioning and deployment remain separately gated.
- Registration does not claim implementation. Every child requires exact-SHA tests, security review where applicable, independent review, required checks and post-merge verification.


### Parent/child dependency-cycle audit — 2026-12-19 (DEVX/FLOW/DATA/UPGRADE/QA/SCALE)

Child Issues #443, #445, #449, #451–#455, #458, #468 and #469 were reconciled after cross-package review. A parent ID in the WBS owner column is a tracking relationship, not a blocking prerequisite. Closed duplicate #463 is not a dependency; FLOW-02 #445 depends on canonical FLOW schema #444. Upgrade children #452–#454 do not wait on parent #256, and #455 does not wait on final integration gate #246. The canonical child Issue dependency sections are authoritative; this table is their human-readable mapping.


## 2026-12-19 — Atomic decomposition of remaining application, ARPS, UXQA and compatibility workstreams

The live open-Issue audit found four broad acceptance workstreams without registered atomic child Issues. The following children are registered as execution slices. Parent IDs are ownership/tracking relationships only and are not blocking prerequisites.

| Parent | Child | Atomic scope | Dependency / exit evidence |
|---|---|---|---|
| #249 APPCTRL | #483 | Current-main inventory, reconcile #180/#181 candidates and define canonical manifest/lifecycle contract | #231/#232; source-backed inventory, versioned manifest, state-transition contract |
| #249 APPCTRL | #484 | Tenant-owned application registry, lifecycle persistence and authorization | #483; #232–#234; tenant/resource ownership, audit, migration and concurrency tests |
| #249 APPCTRL | #485 | Application import, validation, configuration, version history and revoke | #483/#484; #241; immutable source provenance and idempotent lifecycle tests |
| #249 APPCTRL | #486 | Preview/test evidence and publish-eligibility gates | #483–#485; #239–#241; #243/#244; exact source/job/artifact provenance and fail-closed publish eligibility |
| #249 APPCTRL | #487 | Dashboard application journeys and end-to-end acceptance | #483–#486; #242; #232/#234 authorization; shared UXQA is non-blocking coordination input |
| #250 ARPS | #488 | Reconcile merged PRs #205–#209 and refresh the current-main ARPS source map | PR #205–#209 merged; current source/test inventory and exact-head CI/review evidence |
| #250 ARPS | #489 | CLOSED — covered by merged #207 diagnosis/proposal and #208 evidence-based evaluation | Exact original heads: 5/5 required workflows SUCCESS; approved independent review; 0 unresolved threads |
| #250 ARPS | #490 | CLOSED — covered by merged #209 bounded experiment and anti-loop validation | Exact original head: 5/5 required workflows SUCCESS; approved independent review; 0 unresolved threads |
| #250 ARPS | #491 | ARPS-06 scoped approval and authorized apply adapter | #503; #232–#236/#239/#241/#244; proposal-digest-bound authorization through existing Gateway/Runner |
| #250 ARPS | #503 | ARPS-05 authoritative research provenance and independent criticism | #488 and merged #206–#209; #232/#234/#244; claim/source provenance, freshness/conflict handling, critic independence and preserved dissent |
| #250 ARPS | #504 | ARPS-07 AI-01 integration and end-to-end goal-preservation acceptance | #503/#491; #232–#236/#239/#241/#244/#444/#445; exact task/proposal/source digests, existing Gateway/Runner execution and seeded dead-end E2E |
| #252 UXQA | #492 | Supported browser/OS/device matrix and acceptance strategy | #231/#232/#234; #242/#251 are coverage inputs, #241 is NOT_TESTED/future coverage not a prerequisite |
| #252 UXQA | #493 | Deterministic Playwright critical journeys and recovery-state evidence | #492; #232/#234; #242/#251; #241 feature flows are future optional extensions, not blockers to parent UXQA closure |
| #252 UXQA | #494 | Keyboard, screen-reader semantics, focus and accessibility acceptance | #492; #242 and owning feature routes; automated plus documented manual accessibility evidence |
| #252 UXQA | #495 | Responsive layout, reviewed visual baselines and regression reporting | #492; #242 and owning feature routes; responsive matrix, reviewed baselines and reproducible reports |
| #343 COMPAT | #496 | Reconcile project detection sources and define provenance-bound analysis contract | #231/#241; read-only inventory and no duplicate project detector |
| #343 COMPAT | #497 | Versioned target profiles and dependency/toolchain compatibility matrix | #496; #241/#244; exact-SHA/profile/tool-version evidence and conflict fixtures |
| #343 COMPAT | #498 | API, authentication, data-format and provider integration compatibility contracts | #496; #232/#234/#245/#428–#430; typed schema/auth/data mismatch findings |
| #343 COMPAT | #499 | Evidence-based feasibility assessment, installation preflight and revalidation | #496–#498; #239/#240/#241/#243–#245/#252; read-only preflight and freshness-bound support decisions |

### Decomposition boundaries and dependency integrity

- #249, #250, #252 and #343 remain OPEN until their applicable child acceptance criteria are satisfied or explicitly dispositioned. Child Issues do not depend on their own parent.
- #483–#487 reuse the existing application manifest, store, Gateway, project pipeline, Dashboard and supply-chain authorities. No second registry, scheduler, executor or release system is created.
- #488–#491 preserve ARPS as a bounded planning/diagnostic capability. Proposal text never grants authority; any future apply path must use existing explicit approval and Gateway/Runner controls.
- #492–#495 own browser/device support policy, deterministic journey evidence, accessibility and visual/responsive quality. Feature work owns its API and domain acceptance; UXQA consumes those contracts without making feature completion depend on a circular parent gate.
- #496–#499 reuse #241 project/toolchain detection and #244 dependency/SBOM controls. Static analysis remains read-only; dynamic checks require existing #239/#240/#241 isolation and authority.
- #260 remains Phase A GO/DEFER only. No Phase B implementation child is created before an explicit GO decision.
- This register is planning traceability, not implementation or acceptance evidence. Every child requires exact-head tests, independent review where applicable, required CI and post-merge verification. Production changes, secret provisioning, cloud spend/deployment, Terminal execution and host mutation remain separately gated.


### ARPS current-main reconciliation correction — 2026-12-19

PRs #205–#209 are already merged and their exact original heads passed the relevant CI/review gates. Therefore #489 and #490 are closed as complete/covered by #207–#209; they must not be reimplemented. #488 is narrowed to current-main source-map reconciliation. Residual ARPS work is sequenced as #503 research provenance/independent criticism, #491 scoped approval/apply adapter and #504 AI-01 E2E integration. This sequence preserves existing Job Control/Runner/Gateway authorities and adds no parallel scheduler or executor.

## 2026-12-19 — Delta registration: RCEP-UI children

The atomic APPCTRL, ARPS, UXQA and COMPAT workstream mappings are already registered in the preceding section; do not duplicate them here. A second live Issue inventory found that the Runner UI parent #251 had no atomic child Issues, so two narrowly scoped children were registered:

| Parent | Child | Work package | Source/implementation boundary and exit evidence |
|---|---|---|---|
| #251 RCEP-UI | #506 | Authenticated, freshness-bound, read-only Runner discovery and host-readiness status | Reuse #239 Runner identity/authority and current authenticated preflight sources; no new enrollment registry or execution grant. |
| #251 RCEP-UI | #507 | Dashboard server-confirmed status and explicit connection-mode transitions | Reuse #242 route/action mapping and #506; server-authoritative mode state, revocation and audit; no client-created authority. |

#506/#507 are the only new work items introduced by this delta section. Other package IDs #483–#499 remain defined once in the preceding atomic decomposition table. RCEP-UI is downstream of Runner authority #239 and the WP-06/PSEC host gates #237/#238; this decomposition does not enable host execution.
 
### Remaining-package dependency and completion rules

- Parent IDs are tracking relationships, not blocking dependencies. #483–#487, #488–#491/#503/#504, #506/#507, #492–#495 and #496–#499 remain individually tracked.
- #489 and #490 are already CLOSED as completed; they are shown as foundations, not new open tasks. Their component merges do not complete the full ARPS integration, which remains #491/#503/#504.
- PR #501 reconciles APPCTRL current-main source/contract status; PR #502 starts UXQA's evidence matrix; PR #505 reconciles ARPS foundations. Each PR remains subject to exact-head checks/review.
- RCEP-1 PR #199 delivered a presentation-only selector. Installed/connected/healthy/authorized status must come from #506 evidence; actual transitions are #507 and are distinct from scheduler Drain/Enable.
- #506/#507 consume Runner authority from #239 and existing status/preflight sources; they do not create another Runner registry or grant execution. #237/#238 remain actual target-host acceptance gates.
- COMPAT #343 children reuse #241, #243–#245 and #252; no second project detector, installer, scheduler, or provider authority is permitted.
- #248 is already closed for the OIDC producer/session boundary; no duplicate OIDC child work is added here.
- These mappings are task registration/traceability only. Parent closure requires accepted child evidence, independent review where required, exact-SHA CI, and post-merge verification.


## 2026-12-19 — WSP residual atomic acceptance decomposition (#511–#525)

These children cover only residual WSP store, Gateway-route, adversarial HTTP and race gaps. Existing merged PRs and open PR candidates are cited as partial evidence, not duplicated.

| Parent | Child | Atomic work package | Dependencies and exit evidence |
|---|---|---|---|
| #233 WSP-02 | #511 | Tenant-first JobStore, job events and logs ownership | #232/#233; owner-scoped parent/child SQL APIs, tenant tests, quarantine and backup restore |
| #233 WSP-02 | #512 | Document Workflow store owner scope and lifecycle integrity | #232/#248/#233; extend—not duplicate—#391 revoke-vs-approval race |
| #233 WSP-02 | #513 | Local Project Registry owner binding and safe tenant access | #232/#234/#241/#233; retain #409 fail-closed until positive owner binding is accepted |
| #233 WSP-02 | #514 | Cross-store migration, ownership reconciliation and recovery | #412/#414/#511–#513; checksum, backup, quarantine, replay and restore matrix |
| #234 WSP-03 | #515 | Job/artifact/preview/stream Gateway authorization completion | #232/#233/#376–#382/#235/#236; route/method owner/capability and no-side-effect evidence |
| #234 WSP-03 | #516 | External integration, infrastructure and host-local route authorization | #232/#248/#233/#239/#243; link #404/#407–#411/#413; no provider/host side effects |
| #234 WSP-03 | #517 | Document Workflow, Local Project and remaining Gateway authorization matrix | #512/#513/#409/#410; only actual routes, fail closed before store/filesystem calls |
| #235 WSP-04 | #518 | Two-tenant selector and resource-substitution HTTP matrix | #232/#233/#234; path/body/query/header/cursor/parent-child IDs, no count or data disclosure |
| #235 WSP-04 | #519 | Artifact upload/download/Range/preview lifecycle adversarial tests | #233/#234/#236; extend #392/#393/#420 without duplicate assertions |
| #235 WSP-04 | #520 | External integration, infrastructure and host-local HTTP denial tests | #232/#233/#234/#243; link #404/#407–#411; zero service/provider/filesystem calls |
| #235 WSP-04 | #521 | Route-matrix completeness report and fail-closed CI gate | #234/#518–#520; exact-SHA evidence, skipped tests never count PASS |
| #236 WSP-05 | #522 | Membership revocation races at artifact open/upload commit/protected write | #232/#233/#234; extend #392/#420 with deterministic fences |
| #236 WSP-05 | #523 | Role downgrade/capability revocation races across Gateway mutations | #232/#233/#234; extend #404 beyond infrastructure |
| #236 WSP-05 | #524 | Runner heartbeat, lease expiry/reassignment and stale-generation race matrix | #239/#233/#234; reuse #378/#379/#385; distinct preflight/heartbeat TTLs |
| #236 WSP-05 | #525 | Cross-store migration interruption, replay, recovery and idempotency races | #233/#234/#235; reuse #384/#391/#412/#414, disposable DB copies only |

### WSP work-order and non-duplication rules
- #511–#514 are WSP-02 store prerequisites. #412 (ArtifactStore) and #414 (RunnerRegistry/InfrastructureStore) are bounded candidates only.
- #515–#517 are WSP-03 route gaps. #404/#407–#411/#413 are bounded route slices, not full route-matrix acceptance.
- #518–#521 are adversarial tests distinct from route implementation. Do not invent SSE or unavailable cloud routes.
- #522–#525 cover remaining race cases. Reuse existing #379/#384/#385/#391/#392/#404 evidence; add only missing interleavings.
- Dependency order remains #233 → #234 → #235, with #236 consuming store/authorization and adversarial contracts. No child depends on its own parent. No production DB migration, live Runner, host mutation, Terminal execution, provider credentials or cloud spend is authorized.


## 2026-12-22 — Repository-wide documentation completeness follow-up

| Parent | Child | Atomic scope | Dependencies and exit evidence |
|---|---|---|---|
| #230 | #537 DOCS-01 | Complete current-main documentation inventory, freshness classification, index/cross-link validation and source-to-test/workflow/acceptance traceability | Builds on the historical WP00-A #231 snapshot and current-main inventory PRs #500–#502; exact-main recursive tree, every tracked document classified, all relative links resolved, contradictory current-state claims reconciled, critical requirements mapped to exact source/test/workflow/evidence or explicit UNKNOWN/BLOCKED, documentation checks and post-merge SHA recorded. |

DOCS-01 is a follow-up to the closed WP00-A snapshot, not a reopening of historical evidence. It preserves archived audits and dated checkpoints, and does not convert documentation presence or hosted CI into implementation or target-host acceptance. Parent #230 and final integration gate #246 remain open until their complete acceptance criteria are satisfied.


## 2026-12-22 — Current-main WBS baseline refresh

- Active planning baseline: `main@75b6a8b1d90251c2969e3899a78396e8673fae73` (post-#500 merge).
- #537 DOCS-01 is registered as a child of #230. PR #538 records that registration; PR #539 provides the initial exact-main census and automated inventory/index checks. Census classification remains provisional and every document remains CONTENT_REVIEW_REQUIRED until the content/source/evidence audit is completed.
- PR #538 was synchronized after PR #501 merged as `d46fb8aafcb1a05614646008c811a2b006e8febf`, using non-force two-parent commit `fe920097092352f4d8d41bb126c8389a6ad75a8c` (prior branch head `c70f8fe73d9d7a0aa0268c3eaed0a78045430043` plus current main); exact-head CI is required after this checkpoint.
- Issue registration and documentation checks do not close #537, #230 or final integration gate #246, and do not establish implementation or target-host acceptance.


## 2026-12-22 — UXQA matrix merge baseline refresh

- PR #502 merged as `75b6a8b1d90251c2969e3899a78396e8673fae73` after all seven required checks and both additional repository/automation checks passed; its UXQA matrix and schema are now on main.
- The active DOCS-01 planning baseline is refreshed to `main@75b6a8b1d90251c2969e3899a78396e8673fae73`. This WBS entry remains registration only; #537 content review, classification and source-to-evidence acceptance are still open.
- PR #538 branch is synchronized from prior head `b878083fa0ec8628a8364c3db375ef0a00d6a699` to the new main using a non-force two-parent commit; exact-head CI is required.
