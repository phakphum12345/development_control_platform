# WSP-01D Resource Ownership Inventory and Tenant-Scoped Storage Migration

**Status:** DESIGN / INVENTORY ONLY — no production enforcement or migration accepted  
**Inventory baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
**Identity dependency chain:** WSP-01A contracts → WSP-01B identity store → WSP-01C resolver → WSP-01C.5 authorization  
**Purpose:** define a source-backed ownership map and a fail-closed migration plan before tenant isolation is wired into Gateway runtime.

## 1. Security invariant

Every user-owned resource MUST have exactly one canonical tenant owner. Every read, write, mutation, list, download, event, log, retry, cancellation, and lease claim MUST be authorized against that owner at the data-access boundary. A client-supplied tenant ID is a selector, never proof of membership. Missing, ambiguous, orphaned, or legacy ownership MUST deny access; there is no implicit default tenant and no fallback to global visibility.

Workers are execution principals, not tenant owners. A worker may execute a job only through an active lease for that job. A lease is bound to one job and therefore inherits that job's tenant owner. A worker credential must not grant access to other jobs, logs, events, or artifacts.

## 2. Source-backed inventory at baseline

The following inventory was derived from the current source tree. It describes existing storage shape, not proof of route-level tenant isolation.

| Resource family | Current source / store | Current key / relationship | Tenant ownership status | Required enforcement |
|---|---|---|---|---|
| Gateway runner lifecycle | `tools/cloud_gateway/store.py` / `RunnerStore` | runner ID; idempotency key; audit rows reference runner ID | No tenant column in visible schema | Add owner tenant to runner record; scope get/list/idempotency/audit/cleanup |
| Jobs | `tools/cloud_gateway/job_control.py` / `JobStore` | job ID; repository/commit/target; worker and lease fields | No tenant column in visible schema | Tenant on job root; scope create/get/list/cancel/retry/claim/complete |
| Job events | `job_events` in `job_control.py` | event rows reference job ID | Indirect via job; no direct tenant key | Every event read/write must join through tenant-owned job |
| Job logs | `job_logs` in `job_control.py` | log rows reference job ID | Indirect via job; no direct tenant key | Read/write must verify job tenant and active worker lease as applicable |
| Artifacts | `tools/cloud_gateway/artifacts.py` / `ArtifactStore` | artifact ID, job ID, worker ID; files stored under job-ID directory | Indirect via job; metadata has no tenant key | Resolve artifact → job → tenant; enforce owner on list/get/open/download and worker upload |
| Worker registry | `tools/cloud_gateway/runner_registry.py` / `RunnerRegistry` | worker ID, host OS, capabilities, state | Global worker inventory; no tenant relation | Keep registry global only if explicitly platform-owned; tenant access via job lease, not worker listing |
| Scheduler / leases | `tools/cloud_gateway/scheduler.py` + `JobStore.claim` | worker claims eligible job; job stores worker and lease expiry | Lease has no explicit tenant binding | Claim must be tenant-aware and bind lease to job owner; worker cannot choose arbitrary tenant |
| Infrastructure resources | `tools/cloud_gateway/infrastructure.py` / `InfrastructureStore` | resource ID, provider resource ID, idempotency key; audit by resource ID | No tenant column in visible schema | Add tenant owner and scope inspect/start/stop/delete/list/audit/idempotency |
| OIDC sessions | `tools/cloud_gateway/oidc_session_store.py` / `OIDCSessionStore` | subject and role in session row | No tenant binding in session row | Resolve verified issuer+subject to principal; tenant membership is checked separately per request |
| Document workflow | `tools/document_workflow/gateway.py` / `DocumentWorkflowStore` | project ID, grant, proposal, actor | Project-scoped; no canonical tenant owner shown in inspected schema | Resolve project owner tenant and require it on grants/proposals/events/writes |
| Local project registry | `tools/local_runner_agent/local_project.py` | project ID and registered path | Tenant ownership not established by inspected schema | Assign project tenant before multi-account exposure; prevent path lookup bypass |

## 3. Ownership model

Canonical ownership is the `tenant_id` on the resource root, never inferred from a request parameter or mutable display metadata.

- `jobs.tenant_id` owns the job and is immutable after creation.
- `job_events` and `job_logs` inherit ownership only through a verified job join. Denormalized tenant IDs may be added for indexing only if a composite foreign key guarantees consistency.
- `artifacts.tenant_id` may be denormalized for efficient lookup, but must have a composite foreign key to the owning job (or use a strict join). Artifact storage paths remain opaque IDs and must not be tenant-controlled path fragments.
- `runners` and `infrastructure_resources` are tenant-owned when created for a tenant. Platform-owned shared resources require an explicit owner-kind discriminator and separate platform authorization; NULL must never mean shared.
- `local_runners` remain platform worker inventory. Worker access to tenant data is granted only by a currently valid job lease.
- OIDC sessions identify a principal; they do not silently pin a tenant. A request selects a tenant and authorization resolves active membership from canonical tables on every protected operation.
- Projects must acquire an explicit tenant owner before document workflow or job creation can be exposed to multiple accounts.

## 4. Migration sequence — additive, resumable, fail closed

### Phase A — schema preparation

1. Confirm WSP-01A–01C.5 are merged and their exact schemas/table names are stable.
2. Add tenant ownership columns to root tables using nullable columns only for the transitional backfill phase.
3. Add indexes on `(tenant_id, id)`, `(tenant_id, state, created_at)`, and lease lookup keys where justified by query plans.
4. Add composite uniqueness / foreign keys so child records cannot reference a parent under a different tenant.
5. Record migration ID, checksum, source schema version, row counts, and completion state in the migration ledger.

### Phase B — classify legacy rows

1. Inventory every pre-existing row and its owning principal/project using authoritative records.
2. Backfill only when exactly one tenant can be proven from authoritative evidence.
3. Place unresolved, conflicting, or orphaned rows in a quarantine report/table; do not assign them to the first user, an owner account, or a synthetic default tenant.
4. Verify counts, uniqueness, foreign-key integrity, and per-tenant aggregates before enforcement.
5. Keep writes blocked for unclassified rows; retain rollback evidence and a recoverable backup.

### Phase C — enforce and switch reads

1. Make tenant ownership NOT NULL for tenant-owned resource classes after backfill acceptance.
2. Replace unscoped reads and writes with tenant-scoped repository methods.
3. Use one transaction for fresh membership authorization and the protected resource operation.
4. Reject cross-tenant IDs with non-disclosing not-found/denied behavior; never reveal whether another tenant's resource exists.
5. Ensure pagination, aggregate counts, exports, cleanup, retries, and background tasks carry the same tenant scope.
6. Enable tenant-aware worker claim and artifact upload only after the lease checks are bound to the job's tenant owner.

### Phase D — acceptance and rollout

1. Run migration on a disposable copy and verify deterministic checksum/replay behavior.
2. Run old-schema, partially migrated, interrupted migration, duplicate, orphan, and conflicting-owner fixtures.
3. Run two-tenant adversarial HTTP tests for every route and background operation.
4. Verify audit records are tenant-scoped without leaking secrets or cross-tenant identifiers.
5. Keep multi-account exposure disabled until all required checks and target-environment acceptance pass.

## 5. Cross-tenant adversarial acceptance matrix

Use Tenant A and Tenant B with distinct principals, projects, jobs, workers, artifacts, and infrastructure records. Each negative case must assert no data disclosure and no mutation.

| Surface | Positive control | Cross-tenant negative tests |
|---|---|---|
| Gateway routes | A can operate on A-owned resource | B substitutes A's resource ID, tenant selector, query filter, or pagination cursor; expect deny/not-found |
| Jobs | A can create/read/cancel/retry A job | B get/list/cancel/retry A job; forged tenant field; idempotency-key collision across tenants |
| Logs | A reads logs for A job | B reads A job logs by job ID, log cursor, or export endpoint |
| Events | A reads event stream for A job | B reads/replays A events or uses event ID without authorized parent job |
| Artifacts | A worker uploads under active A lease; A downloads | B lists/gets/downloads A artifact; worker without lease, wrong worker, expired/reassigned lease uploads |
| Worker leases | A job claimed by eligible worker with a valid lease | Worker claims across tenant selector, stale lease, duplicate claim, heartbeat/complete using another job ID, old worker after reassignment |
| Infrastructure | A inspects/mutates A resource | B inspect/start/stop/delete/list/audit by resource ID or idempotency key |
| Document workflow | A project grant and proposal are usable by A | B reuses A project/grant/proposal IDs or path; revoked/expired grant remains usable |

Required concurrency cases: membership revocation racing a protected write; lease expiry racing artifact upload; lease reassignment racing completion; duplicate idempotency keys across tenants; tenant suspension during list/download; migration interruption between backfill and enforcement.

## 6. Required evidence before production acceptance

- Exact main and PR head SHAs for every test run.
- Migration checksum ledger and before/after row-count reconciliation.
- Quarantine report for unresolved legacy ownership (must be empty before any affected resource class is enabled).
- Query audit showing every resource access path is tenant-scoped.
- HTTP-level positive and negative test results for all surfaces above.
- Worker lease race tests and artifact integrity checks.
- Independent review of authorization boundaries and database constraints.
- Target-host acceptance and post-deployment verification.

## 7. Explicit non-claims / current blockers

This document is an inventory and design boundary only. It does not add tenant columns, migrate any live database, wire authorization into Gateway routes, change worker behavior, or prove cross-tenant isolation. Existing stores are separate SQLite databases and the inspected schemas do not yet establish a canonical tenant owner for their resource rows. WSP-01D implementation must follow the identity dependency chain and must not invent ownership for legacy data.

**Acceptance state: HOLD.** No multi-account production enablement until all required evidence above is complete.
