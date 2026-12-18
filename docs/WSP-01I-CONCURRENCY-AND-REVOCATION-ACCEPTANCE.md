# WSP-01I — Concurrency and Revocation Acceptance

**Status:** Partial revocation-boundary implementation; exact-head CI pending; full race matrix not accepted  
**Baseline:** `main@a9407522c8ad9a92411868d9c431d93a94bf1e0e`

## 1. Required serialization guarantees

- Membership revocation and protected tenant operations have a defined transaction/serialization point.

### Artifact download revocation boundary

For OIDC tenant artifact downloads, the session and canonical membership binding is re-read after artifact metadata and parent-job ownership have been resolved and immediately before the allow audit plus ArtifactStore.open(). This second read is the download authorization linearization point:

- If the session is revoked, the membership/principal/tenant is inactive, or the canonical principal/tenant/membership/role binding changed before that read, the request is denied and the blob is not opened.
- If revocation commits after that revalidation read, the already-authorized stream is treated as in flight and may finish; all subsequent requests must pass a fresh session/membership lookup.
- If the canonical session store cannot be read or returns malformed data, the request fails closed and the blob is not opened.

The focused regression tests simulate membership revocation during metadata resolution, role downgrade during metadata resolution, and session-store unavailability. Each case requires that ArtifactStore.open() is never called and that a deny audit is recorded. This does not claim mid-stream cancellation after bytes have been opened; that remains a separate stream-lifecycle policy.

### Artifact download revocation boundary

For OIDC tenant artifact downloads, the session and canonical membership binding is re-read after artifact metadata and parent-job ownership have been resolved and immediately before the allow audit plus ArtifactStore.open(). This second read is the download authorization linearization point:

- If the session is revoked, the membership/principal/tenant is inactive, or the canonical principal/tenant/membership/role binding changed before that read, the request is denied and the blob is not opened.
- If revocation commits after that revalidation read, the already-authorized stream is treated as in flight and may finish; all subsequent requests must pass a fresh session/membership lookup.
- If the canonical session store cannot be read or returns malformed data, the request fails closed and the blob is not opened.

This boundary prevents a request whose authorization snapshot was valid at ingress but whose membership was revoked during metadata resolution from opening the artifact. It does not claim mid-stream cancellation after bytes have been opened; that remains an explicit separate stream-lifecycle policy.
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