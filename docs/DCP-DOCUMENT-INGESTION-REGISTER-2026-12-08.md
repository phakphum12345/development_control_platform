# DCP Document Ingestion and Requirement Crosswalk

**Status:** Ingested from open document PRs #225–#229; design/plan source material only.  
**Current-main baseline:** b908f35daec496a6ed40d80fffcce1a35bbcee17.  
**Source status:** None of the 29 document files listed below exists on current main at this baseline. They remain on open Draft PR branches and are not yet authoritative merged repository documents.

This register records each document's intended requirement family, existing WBS mapping, dependency and implementation/acceptance boundary. It does not claim that a document's design is implemented.

## 1. Source document inventory

### PR #225 — Master engineering plan and security governance

| Document | Ingested requirement | WBS mapping | Classification |
|---|---|---|---|
| DCP-MASTER-ENGINEERING-AND-ACCEPTANCE-PLAN.md | Cross-workstream dependency plan; immutable ownership; workers are job-scoped; no cross-tenant inference; exact-SHA evidence and merge/change control | #230/#231; #232–#246; #248–#261 | Supplemental master plan; reconcile with #230, do not replace it. |
| WSP-01L-THREAT-MODEL.md | Threat model across identity, tenant selection, Gateway, stores, runners, jobs, artifacts and cross-repository calls; abuse cases and launch blockers | #232–#240; #243–#245; #248 | Design; no security acceptance. |
| WSP-01M-AUTHORIZATION-AND-PRIVILEGE-MATRIX.md | Principal, tenant, membership, workspace role and capability model; server-side decision sequence; denial and revocation semantics | #232–#236; #248; #234 | Design; must reconcile with merged identity primitives and actual route inventory. |
| WSP-01N-AUDIT-AND-SECURITY-EVENTS.md | Tenant-aware event envelope, integrity, privacy, reliability and audit delivery semantics | #233–#236; #243–#244 | Design; no durable audit implementation/acceptance. |

### PR #226 — Secret, data, worker and job lifecycle contracts

| Document | Ingested requirement | WBS mapping | Classification |
|---|---|---|---|
| WSP-01O-SECRETS-AND-KEY-MANAGEMENT.md | Secret classes, owner, purpose, scope, audience, storage, expiry, rotation, revocation, redaction and recovery | #232; #243–#244; #248 | Design; no secret provisioning/rotation authorized. |
| WSP-01P-DATA-CLASSIFICATION-RETENTION.md | Data classes, canonical ownership, retention, deletion, replicas, logs, caches, exports and backups | #233; #243; #255 | Design; no deletion/retention implementation accepted. |
| WSP-01Q-WORKER-TRUST-AND-ISOLATION.md | Worker trust states, enrollment/attestation, OS isolation, job-scoped access, revocation and shutdown | #237–#240; #239; #251 | Design; no live enrollment or execution authorization. |
| WSP-01R-JOB-LIFECYCLE-AND-LEASE-PROTOCOL.md | Immutable job tenant owner, lease envelope, claim/heartbeat/completion, idempotency, retry, cancellation, recovery and concurrency | #233–#236; #239 | Design; reconcile with JobStore/Scheduler before implementation. |

### PR #227 — Runner, provider, API, service trust and data contracts

| Document | Ingested requirement | WBS mapping | Classification |
|---|---|---|---|
| WSP-01S-RUNNER-ENROLLMENT-AND-REVOCATION.md | Enrollment, attestation, capability validation, drain, credential rotation and revocation | #239; #251; #237–#238 | Design; registration is not execution authorization. |
| WSP-01T-PROVIDER-ROUTING-AND-FAILOVER.md | Separate user preference, tenant authorization, provider capability, cost approval and provider health; automatic failover default OFF | #245; #250; #261; #243 | Design; no provisioning or paid failover. |
| WSP-01U-GATEWAY-API-CONTRACTS.md | Method/path/schema/status/error/auth/tenant/capability/idempotency/rate limit for every route; pagination bound to tenant/filter/sort/version | #234; #235; #266; #231 | Design; reconcile against current route/method inventory. |
| WSP-01V-SERVICE-TO-SERVICE-TRUST.md | Service identity, issuer/audience/signature/expiry/scope/revocation, delegated actor context and cross-repository ownership | #245; #248; #234 | Design; no cross-repository trust acceptance. |
| WSP-01W-EVENT-AND-MESSAGE-CONTRACTS.md | Versioned event/message envelopes, idempotency, ordering, retry, dead-letter, tenant context and privacy | #233–#236; #243; #245 | Design; reconcile with audit and job lifecycle contracts. |
| WSP-01X-ARTIFACT-SECURITY-AND-PROVENANCE.md | Artifact owner, job/tenant binding, digest, provenance, access, retention, download and release integrity | #233–#235; #244 | Design; current global ArtifactStore ownership gap remains. |

### PR #228 — Operations, cross-repository and release governance

| Document | Ingested requirement | WBS mapping | Classification |
|---|---|---|---|
| DCP-CHANGE-MANAGEMENT-POLICY.md | Change classes, mandatory workflow, independent review, exact SHA, rollback and exception expiry | #230; #231; #246 | Governance proposal; reconcile with adopted Master Execution Protocol. |
| DCP-CROSS-REPOSITORY-INTEGRATION.md | System ownership, explicit tenant/principal mapping, service identities, correlation and domain data ownership | #245; #232; #234 | Governance proposal; DCP must not access other domains' databases directly. |
| DCP-INCIDENT-AND-POSTMORTEM-POLICY.md | Severity, containment, evidence preservation, affected-tenant analysis, recovery verification and postmortem actions | #243; #244; #246 | Operations design; no incident drill accepted. |
| WSP-01Y-DEPLOYMENT-AND-ROLLBACK.md | Reproducible release inputs, approval gates, staged rollout, stop conditions and distinct code/config/data rollback | #244; #246 | Design; no deployment/rollback authorized. |
| WSP-01Z-DISASTER-RECOVERY.md | RTO/RPO ownership, backups, restore sequence, tenant-safe recovery and drills | #243; #246 | Design; numerical objectives must be measured, not invented. |
| WSP-02A-OBSERVABILITY-AND-SLO.md | Logs/metrics/traces/audit separation, tenant privacy, SLI/SLO governance and security invariant alerts | #243; #234 | Design; no SLO/operational acceptance. |
| WSP-02B-CAPACITY-AND-SCALABILITY.md | Tenant quotas/fairness, queue capacity, noisy-neighbor controls, DB consistency and load/resilience tests | #243; #261; #233 | Design; no scale-out or provider activation. |
| WSP-02C-SUPPLY-CHAIN-AND-RELEASE-SECURITY.md | Immutable Action pins, dependency locks, SBOM, build provenance, signing identity, workflow hardening and release verification | #244; #246 | Design; no signing/release acceptance. |

### PR #229 — Implementation runbooks and security acceptance plans

| Document | Ingested requirement | WBS mapping | Classification |
|---|---|---|---|
| WSP-01E-TENANT-STORAGE-MIGRATION-RUNBOOK.md | Store-by-store migration order; immutable ownership; quarantine ambiguous/orphaned data; migration ledger, rollback and tests | #233; #232 | Runbook design; depends on #224 ownership inventory and #232 identity acceptance. |
| WSP-01F-GATEWAY-AUTHORIZATION-INTEGRATION.md | Resolve tenant/membership, resource owner, capability, scoped store call, audit and negative tests for every route | #234; #231 | Implementation plan; no route integration accepted. |
| WSP-01G-RESOURCE-OWNERSHIP-ENFORCEMENT.md | Exactly one immutable tenant owner for private resource roots; explicit platform owner-kind; tenant predicates in repositories | #233; #234 | Design; no default tenant or NULL-as-shared. |
| WSP-01H-ADVERSARIAL-HTTP-TEST-PLAN.md | Disposable two-tenant Gateway/Proxy tests for ID substitution, roles, list leakage, no disclosure and no side effects | #235; #234 | Test plan NOT RUN; no HTTP acceptance claimed. |
| WSP-01I-CONCURRENCY-AND-REVOCATION-ACCEPTANCE.md | Serialization guarantees for membership revocation, protected writes, artifact streams, idempotency and lease races | #236; #233–#235 | Test plan NOT RUN; race safety not accepted. |
| WSP-01J-SECURITY-ACCEPTANCE-REPORT-TEMPLATE.md | Reviewer, source audit, exact SHA/run evidence, findings, operational evidence, residual risk and acceptance decision | #231; #246 | Template only; not a security acceptance report. |
| WSP-01K-OPERATIONS-AND-RECOVERY-RUNBOOK.md | Fail-closed operations, tenant suspension, membership/worker revocation, audit continuity, restore and drills | #243; #246; #233–#236 | Runbook design; no operational drill or production recovery claimed. |

## 2. Cross-document invariants extracted

1. **Identity is not membership:** authenticated issuer+subject identifies a principal; tenant membership, role and capability are fresh server-side decisions.
2. **One owner per private resource root:** immutable tenant owner or explicit platform owner-kind; NULL, orphaned, conflicting or ambiguous ownership is quarantined, never assigned a default tenant.
3. **Workers are not owners:** worker identity has no standing tenant membership; data access is only through a current job lease and verified job owner.
4. **Tenant scoping is end-to-end:** list, pagination, counts, logs, events, artifacts, exports, caches, backups and errors must not reveal another tenant's data or existence.
5. **Authorization at the data boundary:** every route maps actor → selected tenant → membership/capability → resource owner → scoped repository → audit → negative tests.
6. **Revocation is serialized:** membership/grant/lease revocation and protected operations require explicit transaction/serialization points, generation fencing and race tests.
7. **Audit is a security control:** tenant-aware event envelope, integrity, privacy, retention, delivery and evidence reconstruction; audit loss fails closed for sensitive operations.
8. **Provider routing is not provisioning authority:** provider health, preference, capability, tenant permission, cost approval and paid resource creation are separate gates.
9. **Service boundaries remain separate:** DCP owns control-plane data; Research OS, VCCC, Calendar and other services own their domain data and expose explicit APIs.
10. **Release evidence is exact-SHA:** reproducible source/build, SBOM/provenance/signature where implemented, reviewer approval, tests, operational rollback and target-host acceptance.
11. **No false PASS:** a plan, template, skipped test, missing telemetry, static source check or stale workflow is not acceptance.
12. **Terminal remains disabled:** templates are inert until platform-specific OS isolation, process cleanup and target-host acceptance pass.

## 3. Dependency plan and WBS mapping

| Requirement group | Prerequisite order | Existing Issues | Acceptance artifact |
|---|---|---|---|
| Identity, issuer/audience and membership | #231 → #232 → #248 | #232, #248 | Verified principal/tenant/session contract and negative identity tests. |
| Storage ownership and migration | #232 → #233 | #233 | Tenant-first repositories, immutable owner, quarantine ledger, safe migration/rollback. |
| Gateway/Proxy authorization | #232 + #233 → #234 | #234, #266 | Per-route actor/owner/capability matrix and same-transaction enforcement. |
| Adversarial HTTP | #233 + #234 → #235 | #235 | Two-tenant substitution suite with no disclosure/no side effects. |
| Revocation, event and lease races | #232–#235 → #236 | #236 | Deterministic race tests and generation fencing. |
| Worker/Runner trust | #237/#238 prerequisites + #239 | #237–#239, #251 | Enrollment/attestation/revocation and host-preflight evidence; no live enrollment without approval. |
| Terminal isolation | #240 | #240, #258 | OS-specific isolation, process cleanup, host acceptance; templates remain disabled before this. |
| API/event/artifact contracts | #231 → #233/#234 → #235 | #231, #233–#235, #266 | Route schemas, event envelopes, artifact owner/provenance and adversarial tests. |
| Operations, SLO, DR and capacity | #233/#234 → #243 | #243 | Measured SLI/SLO, tenant-safe backup/restore, drills, capacity and incident evidence. |
| Supply chain and release | #243 + source acceptance → #244 | #244 | SBOM, provenance/signing, pinned workflows, rollout/rollback evidence. |
| Cross-repository integration | #232/#234/#243 → #245 | #245 | Service identity, API contract, tenant mapping, audit and integration tests. |
| Final product/release acceptance | applicable #231–#252 predecessors → #246 | #246 | End-to-end verified delivery and residual risk sign-off. |

Additional capability requirements map to #249 Application Control Center, #250 ARPS, #253 Developer Experience, #254 Workflow Builder, #255 Data/Environment Studio, #256 Operations Upgrade, #257 Extensions, #258 Terminal Authoring, #259 API/Performance QA, #260 Collaboration and #261 Scale. Their design documents do not supersede identity, ownership, safety or release prerequisites.

## 4. Conflicts and reconciliation decisions

- The supplemental master plan in #225 is not a replacement for existing master Issue #230; #230 remains the repository delivery parent.
- The change-management document still contains an earlier shorter protocol; the current governing protocol is the Master Execution Protocol adopted in Issue #230 on 2026-12-08.
- WSP-01E explicitly depends on #224; #224 is ready for review but not merged. Do not begin tenant migration before ownership and identity prerequisites are accepted.
- WSP-01H and WSP-01I are test plans marked NOT RUN; do not report cross-tenant HTTP or race acceptance.
- WSP-01J is a template, not a completed security report.
- WSP-01Z does not invent RTO/RPO numbers; owners must measure and approve objectives.
- WSP-02C does not prove SBOM generation or signing exists; it is a design requirement only.
- All 29 docs are absent from main at b908f35 and remain in Draft PRs #225–#229, 120–127 commits behind current main. Their observed old-head CI is not current-main acceptance; review submissions are absent. Preserve and reconcile before merge.

## 5. Ingestion acceptance

**Ingestion status:** CONTENT REVIEWED / REQUIREMENT GROUPS EXTRACTED / MAIN INTEGRATION PENDING.

The five PR packs were reviewed by file, heading and requirement/security/dependency/acceptance content. Their requirements are mapped to existing WBS issues above. Any requirement that cannot be evidenced in source/tests remains a gap; no implementation or operational PASS is inferred from the documents. WP00-A #231 remains IN_PROGRESS.

## 6. Current-main revalidation — 2026-12-08 (append-only)

**Revalidation baseline:** `main@8800e90e941ef8179cb94274bb2b5fc2a5da0856`.

The earlier source baseline `b908f35daec496a6ed40d80fffcce1a35bbcee17` is historical. Re-fetched the complete recursive tree on the new baseline (`truncated=false`) and compared all file paths from PRs #225–#229 against it:

- All 29 document files in the five packs are still absent from current main.
- PR #225 also modifies `docs/INDEX.md`; the file exists on main, so that patch must be reconciled as an index delta, not treated as a missing document.
- These 29 files remain design/plan/runbook inputs, not implementation or acceptance evidence.
- Current PRs remain OPEN / DRAFT and have no review submissions at this checkpoint:
  - #225 base main@b805b4acad967116d124ed0b8b4ef49e451c4d6a; head 0ab770e87196825a4c3a938ba88d0e89fd3a7ac3; current-main comparison 9 ahead / 294 behind.
  - #226 base main@b805b4acad967116d124ed0b8b4ef49e451c4d6a; head 2ed2031cd6a9b76cd675d3d8b56c5c8345dcdb12; 6 ahead / 294 behind.
  - #227 base main@b805b4acad967116d124ed0b8b4ef49e451c4d6a; head 20ef90338169a58ea04a8e863cb8e7ec75ac1580; 8 ahead / 294 behind.
  - #228 base main@b805b4acad967116d124ed0b8b4ef49e451c4d6a; head 1d1b0c67b21433ed4d3c2675f38f11a5d457f299; 10 ahead / 294 behind.
  - #229 base main@b805b4acad967116d124ed0b8b4ef49e451c4d6a; head 7554c8f10a3bbbe6b0640baab0c820aa145fa4a6; 7 ahead / 294 behind.
- Exact-head check-runs for these five PRs show all seven required main contexts SUCCESS; optional self-hosted Windows runner acceptance is SKIPPED. This does not substitute for review, content reconciliation, or target-host acceptance.
- All five PRs have zero inline review threads, but also no independent review submissions. They are not ready to merge solely because CI is green.

### Current document handling decision

Do not merge the five old PR branches or retarget them blindly. After #231 completes the authoritative document/source trace, transplant reviewed unique documents onto a fresh current-main branch (or update the existing files where overlap exists), reconcile the #228 change-management policy to the adopted Master Execution Protocol, update the authoritative INDEX, then create a fresh PR with exact-head CI and independent review. Close #225–#229 as superseded only after the replacement content is merged and verified.

The original sections above remain the historical 29-document requirement extraction. No source document is declared implemented or accepted by this revalidation.
