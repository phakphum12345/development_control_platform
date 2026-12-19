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

### Cross-tenant idempotency race — PR #384 candidate (`16450e029fd7e33d477f147f61e1a9683468f2ce`)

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

Verified current-main baseline for the merged race slices: `main@2a0952fa6f0d3ad81baf099c70e0ee6c301541be`. The new `tests/test_cloud_gateway_job_concurrency.py` adds two deterministic barrier/latch tests:

- **In-flight artifact upload vs lease expiry/reassignment:** the stream blocks after the initial lease guard; the test expires the lease, recovers the job from a verified `ready-to-finish` checkpoint, makes the retry due, and claims a higher generation with a second worker. Releasing the stream must cause the old generation's final `lease_guard` to reject publication. Assert no artifact metadata, `.tmp` or `.blob` remains.
- **Cancellation vs successful completion:** two workers race `cancel()` and `finish(..., 'succeeded')` from the same active generation behind a barrier. Exactly one terminal outcome wins: `succeeded` without a `cancel_requested` event, or `cancel_requested` with successful completion rejected. The state/event log must never contain both outcomes.

These are bounded JobStore/ArtifactStore race slices. PR #384 is still awaiting exact-head CI and merge; its review finding about shared instance locks is addressed and resolved. They do not close membership revocation vs protected write, heartbeat/expiry interleavings, document grant revocation, session/environment crossover or migration/restart races. #236 remains OPEN until every applicable row in the race matrix has current source, deterministic tests, exact-head CI and recorded acceptance.


## Current-main submission follow-up — 2026-12-19

Current main baseline at this update: `2e2cf0b1356a0c528c4da400d4a89ebbbdc94430`.

PR #387 is an in-flight implementation, not merged acceptance. Its current candidate adds:
- Tenant submissions first create an inert, non-claimable `authorization_pending` JobStore row.
- Completion revalidates the verified issuer/subject against the canonical active tenant membership inside the identity-store `BEGIN IMMEDIATE` transaction.
- A same-key replay journals its own reservation; the `authorization_accepted` event is attributed to the reservation whose transaction commits. A failed sibling request cannot cancel or downgrade a shared accepted job.
- The deterministic HTTP race verifies that an accepted replay remains queued after the creator request later loses authorization.

The latest PR branch restores the merged #385 heartbeat-vs-expired-lease test and excludes stale VRAM document snapshots. Exact-head CI is being rerun after those corrections. The P2 review thread remains open until current-head evidence passes.

Bounded, restart-safe expiry/reconciliation for orphan `authorization_pending` rows remains a separate implementation under #370; PR #387 alone does not close it. #234–#236 remain open for the broader route/revocation matrix.

## Current-main reconciliation after PR #387 and #415 — 2026-12-19

**Current main:** `501693dbea995ef22628609585f291cd656a2d79`  
**Merged submission hardening:** PR #387 at `2ae03a2652084aed4208bd7af9006db8af460f01`.

The earlier paragraphs describing PR #387 as an open/in-flight candidate are historical and superseded. PR #387 is MERGED. Its current-main implementation revalidates the verified issuer/subject against active tenant membership inside the grant-store completion transaction and includes a deterministic test for a same-key replay remaining accepted when the creator request subsequently loses authorization. Post-merge push workflows on the PR #387 merge commit completed 4/4 SUCCESS.

This is one bounded submission/replay serialization slice. It does not close the full #234–#236 route/revocation matrix, does not prove all resource families, and does not make authorization-pending rows self-expire or recover after process loss.

PR #390 (`feat(authz): durable tenant submission intent expiry and recovery`) is a distinct open draft. At its last observed status it was 37 commits behind current main, so its earlier green checks are stale and are not acceptance evidence. It remains held for current-main reconciliation, exact-head CI and independent security review. Do not describe PR #390 as merged or accepted.

PR #415 subsequently merged DCP-CEEP v2.0 adoption-reference changes at current main SHA `501693dbea995ef22628609585f291cd656a2d79`; this does not change the authorization conclusions above. The #236 race matrix remains OPEN until its remaining membership/revocation, lease, document, session/environment, artifact and restart/migration races have exact-source tests, independent review where required, required CI and post-merge verification.
