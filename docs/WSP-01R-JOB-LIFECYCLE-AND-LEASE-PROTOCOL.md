# WSP-01R — Job Lifecycle and Lease Protocol

**Status:** DESIGN / IN_PROGRESS — must be reconciled with current JobStore and Scheduler implementation  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Objectives

Define deterministic job transitions, idempotency, worker leases, cancellation, retry and recovery while preserving tenant ownership. A job's tenant owner is immutable after creation. A worker lease is temporary authority for a specific job and is never a tenant-wide credential.

## 2. Conceptual job states

| State | Meaning | Permitted next states |
|---|---|---|
| QUEUED | Accepted and waiting for eligible worker | LEASED, CANCELLED |
| LEASED | Worker owns a current lease | RUNNING, QUEUED (safe release), FAILED, CANCELLED |
| RUNNING | Execution in progress under current lease | SUCCEEDED, FAILED, CANCEL_REQUESTED |
| CANCEL_REQUESTED | Cancellation accepted | CANCELLED, FAILED |
| SUCCEEDED | Completed and evidence finalized | Terminal |
| FAILED | Failed with bounded diagnostic evidence | RETRY_QUEUED only by authorized policy |
| CANCELLED | Cancellation completed and cleanup reconciled | Terminal |
| QUARANTINED | Integrity, ownership or recovery ambiguity | Explicit reviewed recovery only |

The state machine is conceptual; implementation must enumerate actual states and reject all unspecified transitions.

## 3. Lease envelope

A lease should bind:
- immutable `job_id`;
- canonical `tenant_id` inherited from the job;
- `worker_id` and authenticated worker identity;
- opaque unguessable lease token or equivalent proof;
- monotonically increasing lease generation/fencing token;
- issued-at, expiry and last heartbeat timestamps;
- scheduler policy/version and capability snapshot;
- revocation/reassignment state.

Never trust a tenant ID supplied by the worker. Resolve it from the job record inside the lease transaction.

## 4. Claim, heartbeat, completion

### Claim
1. Authenticate worker and verify ENROLLED/READY state.
2. Select only eligible queued jobs under scheduler policy.
3. Atomically compare-and-set job state and lease generation.
4. Bind lease to the job's immutable tenant owner and worker identity.
5. Return only the minimum job payload and lease capability required.

### Heartbeat / renewal
1. Validate worker, job, lease token, generation and current expiry.
2. Reject renewal after expiry or reassignment; do not resurrect an old generation.
3. Extend expiry under bounded maximum duration and heartbeat policy.
4. Record lease transitions and failure reasons.

### Completion / log / artifact
1. Validate current lease at the protected write boundary.
2. Compare generation and expiry in the same transaction as the state/evidence write.
3. Reject late completion, log append or artifact upload after lease loss.
4. Verify artifact ownership via job→tenant relationship and content digest.
5. Make completion idempotent for the same lease generation and request identity.

## 5. Idempotency and retries

- Scope idempotency keys by tenant and operation class; never use a globally colliding key namespace for tenant operations.
- Bind the idempotency record to a canonical request digest and actor/tenant.
- Reusing a key with a different body must return conflict, not replay a prior result.
- A retry creates a new attempt identity while retaining parent job lineage and ownership.
- Only authorized actors/policies can retry; workers cannot self-retry or change tenant.
- Side effects must be idempotent or have explicit compensation/reconciliation.

## 6. Cancellation and interruption

- Cancellation is an authorized request, not proof that execution has stopped.
- Worker must acknowledge cancellation and terminate descendants; timeout escalates to a fail-closed failure state.
- On worker loss, mark lease stale/expired and prevent further writes from that generation.
- Preserve checkpoints and logs; reconcile uncertain filesystem state without deleting unverified data.
- Requeue only when the task is safe to replay and idempotency/side-effect policy allows it.
- Ambiguous ownership or integrity state transitions to QUARANTINED.

## 7. Concurrency requirements

The implementation must define a single serialization strategy for:
- two workers claiming the same queued job;
- heartbeat racing lease expiry;
- lease expiry racing artifact upload or job completion;
- lease reassignment racing old-worker writes;
- cancellation racing success/failure;
- membership revocation racing user cancellation/retry/download;
- duplicate idempotency keys across tenants;
- scheduler restart while a lease is active.

Use transactional compare-and-set or an equivalent database primitive. Wall-clock expiry alone is insufficient without fencing against an old lease generation.

## 8. Required tests

- Exactly one worker wins a concurrent claim.
- Wrong worker, wrong job, wrong tenant, expired token and stale generation are rejected.
- Expired or reassigned workers cannot append logs, upload artifacts or complete jobs.
- Heartbeat cannot revive an expired/revoked lease.
- Cancellation terminates the process tree and does not report success before cleanup is verified.
- Retry preserves tenant owner and creates a distinct attempt.
- Idempotency key replay with same body is safe; changed body conflicts; cross-tenant reuse is isolated.
- Scheduler restart and migration interruption preserve safe lease state.

## 9. Acceptance evidence

Publish actual state transition implementation, schema/constraints, transaction boundaries, race-test results, worker-host acceptance, recovery evidence and exact SHA. This protocol is not proof that current JobStore/Scheduler already satisfies it.