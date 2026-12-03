# DCP Master Work Breakdown and Dependency Graph

**Status:** ACTIVE DELIVERY REGISTER  
**Parent program:** [#230](https://github.com/phakphum12345/development_control_platform/issues/230)  
**Baseline for planning:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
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
| Dashboard | #242 | UI → API → policy → store → test mapping | #231/#234/#235/#241 | No unmapped interactive route; authenticated E2E |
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
| UXQA | #252 | Browser matrix, accessibility, responsive and visual regression | #241/#242/#251 | Playwright artifacts, accessibility evidence and reviewed visual baselines |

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
