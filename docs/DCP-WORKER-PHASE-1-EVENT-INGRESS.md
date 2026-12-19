# DCP Worker Phase 1 — Authenticated Event Intake

**Status:** Implementation slice; exact-head CI, independent security review and acceptance remain required  
**Parent:** #274  
**Work item:** #327  
**Baseline:** current main at implementation start fe53f64149b7d8860035bbfce7fd62ec5a83d37b  
**Authority:** read-only; no worker runtime or public webhook endpoint is enabled

## 1. Reuse and boundary

This slice extends the existing planning foundation. It does not create another queue, scheduler, job database or execution authority.

- #267 remains the read-only issue/PR/dependency queue producer.
- WorkerTaskStore remains the canonical durable planning-task table in the existing Gateway JobStore SQLite database.
- JobStore and its existing lease-generation fencing remain authoritative for job leases.
- The event delivery journal uses the same JobStore connection, lock and database file.
- Existing verify_playlist_queue remains the source-of-truth verifier for current main, Issue readiness, acceptance criteria, dependencies and linked PRs.

## 2. Signed webhook verification

tools/cloud_gateway/worker_events.py exposes a pure verification boundary:

- Verify GitHub's X-Hub-Signature-256 HMAC-SHA256 over the exact raw request body using a caller-supplied secret.
- Reject missing/short secrets, malformed signatures, invalid JSON, oversized bodies, repository mismatch, unknown event/action pairs and malformed actor/object metadata.
- Normalize only bounded metadata; never persist the raw payload or webhook secret.
- Bind the event to a trusted current-main SHA supplied by the server-side caller. The SHA is not accepted from the browser or issue body.
- Enforce a 24-hour event-object timestamp window and five-minute future-skew limit.

GitHub's HMAC signature authenticates the body, not the X-GitHub-Delivery header, and GitHub does not provide a signed timestamp header in this webhook contract. Therefore the implementation combines:
1. HMAC verification of the exact payload bytes;
2. UUID validation and delivery-ID uniqueness;
3. a repository/event/action/payload-digest replay key, so replaying the same signed body with a different delivery ID is still detected;
4. comparison of the event object's updated_at with the current Issue revision returned by the trusted queue verifier.

A native workflow_dispatch event is not treated as a GitHub webhook event type. A workflow_run event whose provider event is workflow_dispatch is observed as a workflow event only; it does not gain execution authority.

## 3. Deterministic processing

WorkerEventProcessor is deliberately narrow:

- Issue opened, edited, labeled and reopened events may be considered for planning.
- The processor requires a queue snapshot and revalidates it through verify_playlist_queue.
- The event's Issue number and normalized updated_at must match a currently verified ready candidate.
- Only that single verified candidate is passed to the existing idempotent WorkerTaskStore.enqueue.
- Stale revisions, missing readiness, unresolved dependencies, linked PRs and queue verification conflicts fail closed.
- Pull request, PR conversation comments, review, check-suite and workflow-run events are durably observed but do not enqueue planning tasks in this slice.
- Duplicate delivery returns the original decision. A replay with a different delivery ID cannot acknowledge a still-pending original delivery.

The task lifecycle remains planning-only. Claims consume a bounded attempt budget; failed planning transitions enter deterministic RETRY_WAIT and exhaust into DEAD_LETTER. Expired leases resume only from a verified checkpoint marked safe_to_resume; otherwise the task enters UNKNOWN and requires an auditable operator resume. Cancellation of an active lease enters CANCEL_REQUESTED and can be acknowledged only by the current worker/generation, or finalized after lease expiry. No PATCHING, TESTING, branch authoring or repository mutation is introduced.

## 4. Durable delivery and provenance

The automation_event_deliveries table is added to the existing JobStore database. It records delivery metadata, actor, event/action, trusted source SHA, payload digest, received time, normalized object reference, processing state and decision digest.

- Event rows are appended under the existing JobStore lock and SQLite transaction.
- A hash chain binds each event row to its predecessor.
- The final decision is separately hashed against the event hash; the decision includes the created task IDs.
- Each event-created task stores the verified delivery ID, actor ID/login, policy version and source SHA as origin provenance.
- Task lifecycle events (including lease generation, retry, recovery, cancellation and dead-letter) are appended to a second hash-chained journal in the same JobStore database. Its chain is verified before audit reads and appends.
- Integrity is checked before reads and writes; detected tampering fails closed.
- Transient source-verification failures leave a delivery in RECEIVED so the same delivery can be retried.
- Permanent policy/source conflicts are recorded as BLOCKED decisions.
- Raw issue/PR text, raw webhook payloads, secrets and tokens are not stored.

The hash chain is tamper-evident within the application store; it is not a signed external attestation and does not claim protection against an administrator who can rewrite the entire database and recompute the chain.

## 5. Tests and validation

tests/test_worker_events.py covers:
- valid and invalid HMAC signatures;
- repository/action validation and event timestamp freshness;
- issue readiness and exact revision matching;
- idempotent delivery and payload replay with a changed delivery ID;
- pending-delivery retry behavior;
- non-Issue event observation without task creation;
- queue-verification conflicts and transient failures;
- delivery-ID reuse with different payload content;
- event hash-chain tamper detection;
- event-to-task/lease provenance binding and task audit hash-chain tamper detection;
- reuse of the existing JobStore database.

`tests/test_worker_task_lifecycle.py` covers bounded retry exhaustion/dead-letter, safe-checkpoint recovery, UNKNOWN/manual recovery, cancellation races/acknowledgement, lease-expiry cancellation and restart persistence.

The existing task-store suite continues to cover idempotent enqueue, concurrent claims, lease-generation fencing, version fencing and checkpoint integrity.

The DCP Automation Controller workflow runs these suites alongside the existing queue planner, readiness verifier and Work Playlist tests.

## 6. Explicitly not enabled

This slice does not add or enable:
- a public HTTP webhook route, reverse-proxy mapping or continuous event listener;
- webhook secret creation, provisioning, rotation or storage;
- GitHub App installation, tokens or repository write permissions;
- a background worker daemon or automatic event dispatch;
- repository code execution, subprocess execution, branch/commit/PR creation, Issue mutation, approval or merge;
- production database migration, cloud resources, Runner enrollment, Terminal execution or deployment.

The feature remains disabled by default. A separate server-side ingress integration must establish the trusted secret source, request-size limits, network exposure policy, current-main resolver, queue-artifact provenance, authentication, rate limits and operational kill switch before any live endpoint is enabled. Any later branch-authoring phase requires separate explicit Owner authorization. Routine PR merges follow the central DCP-CEEP Merge Safety Gate and effective repository branch protection; do not add a universal independent-review or H3 approval gate. Independent review applies only where an effective repository rule or a specific documented security-sensitive Work Package policy actually requires it.
