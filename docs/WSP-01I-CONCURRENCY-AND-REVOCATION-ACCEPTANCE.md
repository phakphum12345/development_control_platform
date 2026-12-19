# WSP-01I — Concurrency and Revocation Acceptance

**Status:** Partial revocation/concurrency slices implemented; full race matrix not accepted  
**Historical baseline:** `main@a9407522c8ad9a92411868d9c431d93a94bf1e0e`  
**Reconciliation baseline:** `main@31c1a813776bc2f57a72d5f4fe60f95874808bdc`

## 1. Required serialization guarantees

- Membership revocation and protected tenant operations have a defined transaction/serialization point.

### Artifact download revocation boundary — merged PR #382

For OIDC tenant artifact downloads, the session and canonical principal/tenant/membership/role binding is re-read after artifact metadata and parent-job ownership are resolved and immediately before the allow audit plus ArtifactStore.open(). This second read is the download authorization linearization point:

- If the session is revoked, membership is inactive, or the canonical principal/tenant/membership/role binding changed before that read, the request is denied and the blob is not opened.
- If revocation commits after that revalidation read, the already-authorized stream is treated as in flight and may finish; subsequent requests must pass a fresh session/membership lookup.
- If the session store is unavailable or returns malformed data, the request fails closed (503) and the blob is not opened.

Merged tests in `tests/test_cloud_gateway_proxy_authorization.py` cover revocation during metadata resolution, tenant-role downgrade, session-store exception and malformed session response. Each requires no `ArtifactStore.open()`, no job-state mutation, and a deny audit. This is the authorization linearization point before opening the blob; it does not claim mid-stream cancellation after bytes have been opened.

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

### Cross-tenant idempotency race — merged PR #384 (`d99a0f4a9dca1a2dbdd011794a2a563ebb956468`)

The candidate test `test_concurrent_cross_tenant_idempotency_keys_are_isolated` starts two tenant owners at the same barrier with the same caller-supplied Idempotency-Key but different source/repository payloads. Both creates must succeed with distinct job IDs; each owner-scoped lookup must return only its own payload and job ID. The two contenders use distinct `JobStore` instances sharing the same SQLite file, so independent process-local locks cannot serialize them before SQLite. A second same-tenant replay also uses two distinct instances and proves exactly one create and one idempotent replay return the same job ID without another row.

This proves the JobStore SQLite namespace/transaction behavior against disposable data only. It does not prove every Gateway/API idempotency path, idempotency-vs-membership-revocation, or cross-store idempotency.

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
## 2026-12-19 current-main race test slice — PR candidate

Verified current-main baseline for the merged race slices: `main@d99a0f4a9dca1a2dbdd011794a2a563ebb956468`. The new `tests/test_cloud_gateway_job_concurrency.py` adds two deterministic barrier/latch tests:

- **In-flight artifact upload vs lease expiry/reassignment:** the stream blocks after the initial lease guard; the test expires the lease, recovers the job from a verified `ready-to-finish` checkpoint, makes the retry due, and claims a higher generation with a second worker. Releasing the stream must cause the old generation's final `lease_guard` to reject publication. Assert no artifact metadata, `.tmp` or `.blob` remains.
- **Cancellation vs successful completion:** two workers race `cancel()` and `finish(..., 'succeeded')` from the same active generation behind a barrier. Exactly one terminal outcome wins: `succeeded` without a `cancel_requested` event, or `cancel_requested` with successful completion rejected. The state/event log must never contain both outcomes.

These are bounded JobStore/ArtifactStore race slices. PR #384 is merged after all seven required checks passed. PR #385 adds the separate heartbeat/expiry interleaving; PR #387 adds membership-revocation-at-submission-finish serialization; PR #386 adds a separate tenant Preview-stop session-revalidation boundary. These remain narrow slices and do not close the entire #236 matrix. #236 remains OPEN until every applicable row in the race matrix has current source, deterministic tests, exact-head CI and recorded acceptance.

## Current-main follow-up slices — 2026-12-19

- **Merged #384 — idempotency across independent JobStore instances:** same-key requests from two tenants remain isolated, and same-tenant replay produces one job row. This is a store-level test, not full HTTP/API idempotency acceptance.
- **PR #385 — heartbeat vs expiry recovery:** `test_heartbeat_cannot_revive_lease_recovered_by_concurrent_expiry` blocks a heartbeat after capturing a pre-expiry clock value, commits expiry recovery from a separate JobStore connection, then proves the stale heartbeat cannot restore the lease. Exact-head CI and merge remain required.
- **Merged #386 (`e8f66584f4d32c578d22dd77b2c8e973c76a650e`) — tenant Preview stop:** OIDC DELETE resolves parent-job ownership from the signed identity, checks `previews.stop`, revalidates the durable session before stop, and audits allow/deny before side effects. Required checks passed 7/7 and the current-head Codex review found no major issues.
- **PR #387 — membership revocation vs job submission completion:** `TenantRepositoryGrantStore.finish_submission` now re-authorizes the verified issuer/subject against current principal, tenant and membership inside the same SQLite `BEGIN IMMEDIATE` transaction that marks the reservation completed. If revocation or a role downgrade commits first, completion is denied, the reservation is released with a denial audit, and Gateway compensates by cancelling the pending tenant job. Tests cover revoked membership and a deterministic two-connection revocation-vs-finish ordering, plus a loopback HTTP test that revokes membership after job-row insertion but before reservation completion and asserts the new job is cancelled. Exact-head CI/security review/merge remain required.

The submission boundary is explicit: whichever transaction obtains the canonical identity database write lock and commits first defines the order. A reservation alone is not final acceptance. The separate JobStore job row remains non-runnable for tenant Runner execution under the current fail-closed #378 boundary; the Gateway cancellation is a compensating terminal transition if final reservation authorization is denied.


### Tenant job submission and idempotent replay — PR #387 follow-up

Tenant OIDC submissions now create a tenant-owned `authorization_pending` JobStore row. It is not claimable because only accepted `queued` platform jobs can enter the current Runner claim path. The request completes the grant reservation first, then atomically transitions the JobStore row to `queued`. A concurrent same-key replay can perform that activation once; later activations are no-ops for already accepted jobs.

If a reservation loses membership/grant revalidation, the request returns 503 and leaves an unaccepted row in `authorization_pending`; it does not cancel the shared idempotent job. A later replay can activate the row only after its own reservation commits. Owners can explicitly cancel a pending row. This avoids the prior split-store race where a creator-side failure could cancel a job another replay had already accepted.

Regression anchors added on PR #387:
- `tests/test_cloud_gateway_job_control.py::test_tenant_job_waits_for_authorization_before_activation`
- `tests/test_cloud_gateway_proxy_authorization.py::test_membership_revocation_after_job_insert_keeps_job_non_runnable_pending`
- `tests/test_cloud_gateway_proxy_authorization.py::test_idempotent_replay_acceptance_is_not_cancelled_by_creator_revocation`

The concurrency test uses two real HTTP submissions with a shared idempotency key, pauses the creator after the pending insert, lets the replay commit acceptance, revokes membership, then releases the creator. The expected result is replay 200, creator 503, and the accepted job remains queued. The losing-only case remains pending and non-runnable. Exact-head CI and independent review are still required; no target host or live database is involved.
