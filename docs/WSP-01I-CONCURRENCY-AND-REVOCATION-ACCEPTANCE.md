# WSP-01I — Concurrency and Revocation Acceptance

**Status:** TEST PLAN / NOT RUN — race safety is not yet accepted  
**Baseline:** `main@a9407522c8ad9a92411868d9c431d93a94bf1e0e`

## 1. Required serialization guarantees

- Membership revocation and protected tenant operations have a defined transaction/serialization point.
- Lease expiry/reassignment fences every write from older generations.
- Idempotency records are tenant- and operation-scoped and bind to canonical request digest.
- Job state transitions use atomic compare-and-set or equivalent transactional guards.
- Audit events cannot silently diverge from committed protected mutations.

## 2. Race matrix

| Race | Required outcome |
|---|---|
| Membership revoke vs protected write | Operation either commits before revocation serialization point or is denied; no stale authorization |
| Membership revoke vs artifact download | New access denied after revocation boundary; existing stream behavior explicitly bounded |
| Two workers claim one job | Exactly one active lease generation |
| Heartbeat vs lease expiry | Expired generation cannot be revived |
| Lease expiry vs artifact upload | Upload denied unless lease is valid at commit boundary |
| Lease reassignment vs old completion | Old generation fenced; no stale completion |
| Cancellation vs success | One terminal transition wins; cleanup state is explicit |
| Duplicate idempotency across tenants | Separate namespaces; no result/data crossover |
| Session DB shared across environments | Distinct trusted environment IDs isolate transaction/session digests; no handle crossover |
| Document grant revoke vs proposal write | Revocation and write serialize; no stale grant |
| Migration vs service restart | Checkpoint resumes safely or system fails closed |

## Current-main idempotency race test slice — 2026-12-19

The current implementation uses a tenant-scoped idempotency namespace in JobStore. The concurrent regression test `test_concurrent_cross_tenant_idempotency_keys_are_isolated` starts two tenants at the same barrier with the same caller-supplied idempotency key but different repository/source payloads. Both tenants must create distinct jobs; each owner-scoped lookup must return only its own request payload and job ID. A second same-tenant two-thread replay proves exactly one create and one idempotent replay return the same job ID without an additional row.

This test proves the JobStore namespace/transaction behavior in a disposable SQLite database. It does not by itself prove all Gateway/API idempotency paths, revocation interaction, or cross-store idempotency.

## 3. Test method

Use deterministic barriers/latches and independent database connections/processes where practical. Avoid sleep-only tests. Force interleavings around membership lookup, resource read, transaction begin/commit, lease compare-and-set, artifact finalization and audit write. Repeat high-contention tests and preserve failing seeds.

## 4. Invariants to assert

- At most one current lease generation per job.
- No write from expired/revoked/reassigned generation.
- No protected mutation commits using membership revoked before its serialization point.
- No duplicate request causes duplicate side effects.
- No cross-tenant idempotency collision.
- No session or one-time transaction handle crossover when test environments share a database but use distinct environment IDs.
- No orphan audit or missing mandatory audit for committed protected changes.
- No data loss or ownership reassignment after interrupted migration.

## 5. Acceptance evidence

Record database engine/isolation level, transaction boundaries, barriers/interleavings, test repetitions, race seeds, exact SHA and all failures. If the storage engine cannot provide the required serialization, redesign before enabling the affected operation.