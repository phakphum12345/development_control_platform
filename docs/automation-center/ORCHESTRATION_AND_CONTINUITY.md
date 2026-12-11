# Orchestration, Jobs and Continuity

## 1. Reuse before build

The Automation Center must use existing DCP job, lease, checkpoint, event/log and scheduler components after source-level verification. Do not introduce a second queue, global scheduler, retry engine or job store. The existing tenant ownership work (#312 and parent #233) is a prerequisite for protected job/event/log operations.

## 2. Job model

A job has:
- immutable job ID and explicit owner scope;
- initiating principal and tenant resolved by DCP;
- requested goal and versioned plan;
- runtime mode and per-step runtime;
- plugin IDs/versions and connection references (never secret values);
- idempotency key and creation revision;
- dependency graph and artifact transfer declarations;
- approval requirements and decision evidence;
- current state, attempt, lease and checkpoint references;
- source/input/output digests and evidence records;
- timestamps, retention and cancellation policy.

## 3. State machine

```text
DRAFT -> VALIDATING -> PREVIEW_READY -> AWAITING_APPROVAL
      -> QUEUED -> DISPATCHING -> RUNNING -> VERIFYING
      -> SUCCEEDED

Any active state may transition to:
BLOCKED | FAILED | CANCEL_REQUESTED | CANCELLED | EXPIRED | QUARANTINED
```

Transitions are server-owned, validated and audited. A worker may report an outcome but cannot set an arbitrary terminal state or change owner scope. State changes use optimistic concurrency and append-only transition evidence.

## 4. DAG execution

- Validate acyclic graph, unique step IDs and declared dependencies.
- A step is ready only when all predecessors succeeded and required evidence passed verification.
- A failed step blocks downstream steps unless a reviewed recovery policy explicitly permits an alternate path.
- Parallelism is bounded by tenant quota, runtime capacity and provider limits.
- Hybrid edges declare artifact schema, size, sensitivity, storage, retention and transfer authorization.
- No secret material may be passed through ordinary artifacts or job input/output fields.

## 5. Leases and fencing

- Lease is short-lived, job/attempt-specific and scoped to one runtime.
- Renewal requires a valid current worker identity and lease fencing token.
- Revoked or expired lease cannot write job state or artifacts.
- Concurrent workers cannot both commit the same attempt.
- A late worker response is rejected if its lease generation is stale.
- Runtime disconnect causes lease expiry; it does not prove process termination.

## 6. Retry and idempotency

Retry only transient, classified failures. Use bounded exponential backoff with jitter and provider Retry-After where appropriate. Do not retry non-idempotent writes unless provider idempotency or a reconciliation operation proves safe. Persist attempt count, previous error class and next retry time. Detect repeated identical failures and require a changed hypothesis before another attempt.

## 7. Cancellation

Cancellation is a request, not proof that execution stopped. The dispatcher marks CANCEL_REQUESTED, signals the worker/provider where supported, waits for terminal acknowledgement or lease expiry, and records cleanup evidence separately. A provider may continue work after DCP cancellation; report that uncertainty honestly.

## 8. Checkpoints and recovery

A checkpoint records:
- job/step/attempt and lease generation;
- exact plan and plugin/runtime versions;
- completed dependencies and verified artifact digests;
- last durable event sequence;
- retry/cancel state and timestamps;
- recovery decision and reason.

Checkpoint writes must be atomic and integrity-protected. On restart, reconcile persisted job state with provider run state before dispatching again. Never blindly re-dispatch a possibly completed external write.

## 9. CEEP integration

Follow the adopted DCP-CEEP protocol for repository delivery, evidence, failure triage, documentation and merge gates. Automation Center jobs are product jobs; repository engineering delivery remains governed by CEEP and GitHub protections. The Automation Center cannot self-approve its own code PR or bypass the repository's independent review and required checks.

Every engineering job should record repository, branch, base SHA, head SHA, workflow run IDs, check results, review evidence, unresolved thread count, merge commit and post-merge verification where applicable.

## 10. Continuity and disconnect recovery

The UI and API must distinguish:
- worker disconnected;
- provider unavailable;
- job state unknown;
- cancellation requested;
- process cleanup unverified;
- checkpoint stale;
- evidence missing.

On service restart, read the latest checkpoint, inspect active leases and provider state, reconcile idempotency records, then resume only steps whose authorization, inputs, runtime and evidence are still fresh.

## 11. Observability

Use correlation IDs across API, planner, queue, worker, provider call and audit. Metrics include queue age, job duration, success/failure, retry count, lease expiry, provider latency/rate-limit responses, runtime availability and evidence verification failures. Logs must be structured, bounded and secret-redacted.
