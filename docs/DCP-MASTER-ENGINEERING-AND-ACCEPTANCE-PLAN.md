# DCP Master Engineering and Acceptance Plan

**Repository:** `phakphum12345/development_control_platform`  
**Protocol:** DCP-CEEP v2.0 (active from 2026-12-19); v1.0 is superseded historical guidance  
**Status:** GOVERNANCE PLAN / IN_PROGRESS — not implementation or production acceptance evidence  
**Initial baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
**Scope:** DCP Control Plane, identity, tenant isolation, Gateway, runners, artifacts, operations, and cross-repository contracts.

## 1. Purpose

This document is the authoritative navigation and dependency plan for engineering and acceptance work. It connects requirements, architecture, implementation PRs, tests, exact commit evidence, operational acceptance, and release decisions. It does not supersede source code, branch protection, DCP-CEEP, or the current exact-SHA evidence.

The target is a local-first, provider-neutral Control Plane that supports eligible accounts and multiple personal/organization tenants with least privilege. “All accounts” means eligible authenticated accounts can receive explicitly granted capabilities; it never means global administrator access or cross-tenant visibility.

## 2. Non-negotiable invariants

1. Authenticate every protected request using verified identity and an active session.
2. Resolve tenant membership and capability from server-side authoritative state; a tenant ID from a client is a selector, not authority.
3. Every private resource has one canonical owner. Missing, ambiguous, conflicting, or orphaned ownership fails closed and is quarantined; never assign a default tenant.
4. Workers are execution principals. Tenant data access is limited to a currently valid lease for a job owned by that tenant.
5. Authorize the resource operation and re-check membership in the same transaction where the storage model permits.
6. Never expose cross-tenant existence through list, pagination, counts, errors, logs, events, exports, artifacts, or timing-sensitive behavior.
7. Preserve separate application-domain databases. DCP owns control-plane identity/policy/orchestration, not another application's domain transactions.
8. Cloud provisioning, VM creation, deployment, paid provider activity, and automatic fallback remain OFF unless separately authorized and accepted.
9. Terminal execution remains fail-closed; templates remain disabled until platform-specific OS isolation acceptance.
10. No production acceptance claim without evidence from the actual target environment.

## 3. Baseline and active dependency chain

At plan creation, `main` is `b805b4acad967116d124ed0b8b4ef49e451c4d6a`. At the initial plan baseline, identity work was under review in the following stacked sequence (historical snapshot):

| PR | Work | Dependency | Current handling |
|---|---|---|---|
| #218 | WSP-01A identity/tenant/workspace contracts | main | Exact-head checks must be complete; Draft and pending combined status are HOLD |
| #219 | WSP-01B additive identity migration foundation | #218 | Rebase/update after #218 merges; rerun exact-head checks |
| #222 | WSP-01C verified identity resolver | #219 | Rebase/update after #219 merges; rerun exact-head checks |
| #223 | Tenant authorization | #222 | Rebase/update after #222 merges; rerun exact-head checks |
| #224 | WSP-01D resource ownership inventory and migration plan | #223 | Retarget/rebase to main after dependencies merge; rerun checks |

This table is a planning snapshot, not a live status feed. Re-check PR head/base SHA, review threads, required contexts, and exact-head check runs before each action.

## 4. Workstream register

| ID | Workstream | Deliverable | Exit condition |
|---|---|---|---|
| WSP-01A–01D | Identity foundation and ownership inventory | Contracts, migration foundation, resolver, authorization, ownership inventory | Sequential PR acceptance and current-main integration |
| WSP-01E | Tenant-scoped storage migration implementation | Store-by-store additive migration, migration ledger, quarantine and restore evidence | Disposable-copy migration tests, restart/resume tests, integrity checks |
| WSP-01F | Gateway authorization integration | Route-to-policy map and tenant-scoped repository calls | Every protected route tested for authorized and cross-tenant requests |
| WSP-01G | Resource ownership enforcement | Jobs, logs, events, artifacts, workers/leases, infrastructure, document workflow | Ownership enforced at storage boundary; no unscoped path remains |
| WSP-01H | Adversarial HTTP acceptance | Two-tenant positive/negative route tests | No disclosure or mutation across all route families |
| WSP-01I | Concurrency and revocation acceptance | Membership/lease race tests | Transactional behavior and stale lease rejection proven |
| WSP-01J | Security acceptance report | Findings, evidence, limitations, residual risk | Evidence tied to exact SHA and target environment |
| WSP-01K | Operations and recovery runbook | Migration, quarantine, backup, restore, incident and rollback steps | Rehearsed recovery on disposable target-equivalent environment |
| WSP-01L–01P | Security governance | Threat model, authorization matrix, audit events, key/secret lifecycle, data lifecycle | Controls mapped to code, tests, owners and evidence |
| WSP-01Q–01T | Execution trust | Worker isolation, job/lease protocol, runner enrollment/revocation, provider routing | Worker trust and execution gates verified; no unsupported platform claim |
| WSP-01U–01X | API and artifact trust | API contracts, service trust, event contracts, artifact provenance | Compatibility, identity propagation, integrity and access tests |
| WSP-01Y–02C | Release and operations | Deployment, DR, observability, capacity, supply-chain security | Operational drills and release evidence complete |
| DCP-GOV | Cross-repository governance | Ownership, change control, integration and acceptance standards | Versioned contracts and independent domain-data ownership |

## 5. Implementation sequence

### Gate A — identity foundation
- Verify schemas and migration/resolver contracts agree on identifier constraints.
- Historical Gate A sequence: #218 → #219 → #222 → #223 → #224. All five PRs are now merged into main; do not repeat this foundation sequence.
- Current downstream work is Gateway route enforcement #234, operations/DR #243 and cross-repository integration #245.

### Gate B — storage ownership
- Inventory every table, file store, cache, index, queue, background task and cleanup path.
- Choose and document the owner for each resource class before changing schemas.
- Add nullable ownership only for a controlled backfill phase; record migration ID, checksum, source schema version, counts and state.
- Backfill only from authoritative evidence. Quarantine unresolved or conflicting rows.
- Add tenant-aware repository APIs and composite constraints; remove or block unscoped access.
- Make tenant ownership mandatory only after backfill integrity and recovery acceptance.

### Gate C — request and worker enforcement
- Build a route crosswalk for methods, paths, resource IDs, tenant selectors, query filters, pagination and side effects.
- Bind verified principal, active session, selected tenant, current membership and capability to each protected operation.
- Re-check membership inside the protected write transaction.
- Bind worker actions to job ID + tenant owner + lease token/generation + expiry. Reject stale, expired, reassigned or mismatched leases.
- Authorize artifact upload/download and document workflow operations against the same ownership chain.

### Gate D — adversarial and race testing
- Use independent Tenant A and Tenant B fixtures with different principals, memberships, projects, jobs, workers, logs, events, artifacts and infrastructure.
- Test ID substitution, tenant selector spoofing, list/count/pagination leakage, event streams, downloads, retries, cancellation, exports and cleanup.
- Race membership revocation against protected writes and reads.
- Race lease expiry/reassignment against worker completion, log append and artifact upload.
- Test duplicate idempotency keys in separate tenants, migration interruption and partial backfill.
- Require zero unauthorized disclosure and zero unauthorized mutation.

### Gate E — operations and release
- Rehearse backup, restore, quarantine review, migration resume and rollback on a disposable target-equivalent environment.
- Record SLI/SLO, alert thresholds, capacity limits, retention and incident ownership.
- Verify deployment compatibility and rollback boundaries; no cloud provisioning or paid resources are implied.
- Publish an acceptance report with exact SHA, workflow/run IDs, test inventory, target host, evidence location, exceptions and residual risks.

## 6. Required evidence record

Every accepted work package must record:

- Repository, branch, PR, base SHA and exact head SHA.
- Changed paths and reviewed diff.
- Required branch-protection contexts and exact-head run/job conclusions.
- Unit, integration, adversarial, race, migration and recovery test results.
- Review approvals and resolved review threads.
- Security findings, severity, disposition and residual risk.
- Target environment and whether evidence is synthetic, CI-hosted, or real target-host evidence.
- Backup/restore or rollback evidence where state changes are involved.
- Post-merge main SHA and post-merge verification.

PASS, FAIL, SKIPPED, UNKNOWN and IN_PROGRESS retain their distinct meanings. A skipped job is not a pass. A CI-hosted test is not proof of target-host acceptance.

## 7. Merge and change-control rules

- Follow READ → ANALYZE → MODIFY → TEST → AUDIT → MERGE → VERIFY → FOLLOW-UP.
- Never bypass branch protection or required checks.
- Never merge based on stale SHA evidence.
- Require all applicable required contexts to pass on the current PR head, required approvals, no unresolved blocking threads, and a clean scope audit.
- Use an expected-head-SHA merge guard.
- Preserve main history and prior audit records; append dated exact-SHA reconciliations rather than rewriting historical evidence.
- Do not modify GitHub Secrets, enable cloud provisioning, create billable resources, deploy, delete data, or modify the Local Runner worktree without separate explicit authorization.

## 8. Completion definition

DCP is not “multi-tenant ready” until every private resource surface and background operation has enforced ownership, cross-tenant HTTP and concurrency tests pass, migration and recovery have been rehearsed, and the result is accepted on the intended target environment. Documentation, schemas, synthetic tests, and green CI alone are insufficient.

## 9. Related canonical documents

- `DCP-CEEP-PROTOCOL.md` — execution and evidence protocol.
- `DCP-SECURITY-AND-SAFETY-POLICY.md` — security defaults and scope restrictions.
- `UNIFIED-BACKEND-MULTI-ACCOUNT-ARCHITECTURE.md` — all-account and domain-ownership architecture.
- `DCP-ACCEPTANCE-TEST-PLAN.md` — broader product and runtime acceptance.
- `DCP-REMAINING-WORK-INVENTORY.md` — existing work-package inventory; reconcile against current source before using old status.
- `WSP-01D-RESOURCE-OWNERSHIP-INVENTORY.md` — merged by PR #224; source-backed ownership inventory and migration design, not runtime route-enforcement evidence.
- `DCP-WP01B-GATEWAY-PROXY-ROUTE-CROSSWALK.md` — existing Gateway/Proxy route crosswalk.

**Maintenance:** update this plan when a dependency, work package, acceptance criterion, or exact-SHA evidence changes. Never silently convert a planned or UNKNOWN item to PASS.

## 10. Current-main reconciliation — 2026-12-11

Current baseline at reconciliation: main@c3da7d84ec448ee23d5e72de0836a40ba06e9a4b. The original baseline and PR table in Section 3 are retained as historical evidence, not a live status feed.

Confirmed current-main transitions:
- Identity/tenant contract and migration chain PRs #218, #219, #222, #223 and ownership inventory #224 are merged.
- Canonical identity contract #232 and tenant-scoped store work #233 are closed.
- OIDC session/JWKS work includes merged PRs #307, #308, #309, #310, #317 and canonical OIDC-to-principal binding PR #334. Protected Gateway route consumption remains separate work under #234.
- WP00-A inventory #231 is closed. Read-only queue planner #267 is merged.
- Worker architecture current-main reconciliation PR #325 is merged and independently approved. Phase 1 dry-run event intake is in progress under #327 / PR #335; no execution authority is enabled.
- #234 Gateway authorization, #243 operations/DR, and #245 cross-repository integration remain open. Their dependencies and exact acceptance evidence must be refreshed before implementation or closure.

This reconciliation does not claim multi-tenant route enforcement, production readiness, live OIDC deployment, whole-platform disaster recovery, or target-host acceptance. Preserve those distinctions in all downstream reports.