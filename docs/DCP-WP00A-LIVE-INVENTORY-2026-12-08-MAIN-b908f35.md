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
