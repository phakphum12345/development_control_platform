# DCP Worker Phase 1 — Durable Read-Only Task State

**Status:** Bounded dry-run lifecycle implementation; exact-head validation and the Issue #327 security review/acceptance remain required  
**Depends on:** #283 JobStore lease fencing; #267 read-only queue planner  
**Parent:** #274 Autonomous Repository Worker

## Design

The worker task ledger is stored in the existing Gateway JobStore SQLite database through the existing JobStore connection and lock. This adds task tables to the same durable store; it does not create a second queue database or scheduler.

Each task is bound to:
- repository and Issue number
- task revision (Issue updated_at/revision)
- source commit SHA
- worker policy version
- dependency IDs
- idempotency key and canonical fingerprint

## Input contract

Only the #267 read-only planner artifact shape is accepted:
- `mode=read-only-planning`
- exact readiness label `dcp:automation-ready`
- `mutations_enabled=false`, `code_execution_enabled=false`, `merge_enabled=false`
- `summary.ready_candidates` must equal the number of ready queue entries
- unique positive Issue IDs, HTTPS GitHub Issue URLs, and positive integer dependency IDs

The artifact is still treated as untrusted input. This validator does not independently re-query GitHub or verify artifact provenance; the future authenticated dispatch layer must obtain the artifact from the trusted workflow/artifact source and bind its workflow run, repository, source SHA and digest. Never accept a browser-supplied queue object as authoritative.

## Durable lifecycle

- Enqueue: `ELIGIBLE`, idempotent on repository + Issue + revision + source SHA + policy version.
- Claim: atomic SQLite `BEGIN IMMEDIATE`, worker identity, expiry, incremented task lease generation/version, and a bounded attempt counter (default maximum: 3).
- Transition: current lease generation plus expected version required. A failed planning attempt enters deterministic bounded `RETRY_WAIT`; exhaustion enters `DEAD_LETTER`.
- Heartbeat: extends only the current, unexpired lease.
- Checkpoint: 32 KiB cap, SHA-256 integrity, monotonic sequence, sensitive-key rejection.
- Expired lease recovery: a verified checkpoint explicitly marked `safe_to_resume=true` may enter bounded `RETRY_WAIT`; without a verified safe checkpoint the task enters `UNKNOWN` and requires an auditable operator resume. Exhausted attempts enter `DEAD_LETTER`.
- Cancellation: unclaimed tasks become `CANCELLED`; active tasks enter `CANCEL_REQUESTED` and require acknowledgement by the current fenced worker, or are finalized on lease expiry. Repeated cancellation requests are idempotent.
- Release/resume: preserves planning state and rotates lease generation on the next claim.
- Audit: enqueue, claim, heartbeat, transition, checkpoint, release, retry, recovery, cancellation and dead-letter decisions are persisted in the same JobStore database. Event-originated tasks retain the verified delivery ID and actor; every lifecycle audit record binds those values to policy version, source SHA, task ID and lease generation in a hash-chained `automation_task_audit` journal. Reads and appends verify the complete chain.

The lifecycle is fail-closed: expired or ambiguous work is never silently reclaimed unless a verified safe checkpoint permits retry. Every claim consumes one bounded attempt, and stale lease generations cannot commit transitions or checkpoints. The local hash chain detects in-place or partial audit tampering but is not an externally signed attestation and cannot prevent a privileged database administrator from rewriting the entire database and recomputing the chain.

## Authority boundary

This is durable **planning state**, not an autonomous coding worker. It does not:
- run repository scripts, tests or builds
- patch source files or execute commands
- create branches, commits, Issues or PRs
- access credentials or secrets
- enroll or operate Runners
- invoke Terminal, provision cloud resources or deploy
- approve, dismiss reviews, or merge

The only executable transition exposed by this tranche is into `PLANNING`; the next phases require independent security review and explicit Owner authorization.

## Current queue observation

The exact-head #267 workflow artifact from run `47770383234` reports 38 open Issues, 0 ready candidates, 0 blocked-ready Issues, and 38 untriaged Issues. Therefore enqueueing that snapshot must produce zero tasks. The worker must not infer readiness or auto-apply the `dcp:automation-ready` label.

## Next gates

1. Review #283 lease fencing independently and merge it only after its own acceptance.
2. Validate this PR on its exact head across all required workflows and review all test output.
3. Add authenticated Owner-only, same-origin/CSRF-protected server dispatch that fetches trusted planner artifacts itself; never accept queue JSON from the browser.
4. Add Dashboard read/status and explicit dry-run controls with auditable state.
5. Keep Play visibly in dry-run/planning mode until the server dispatch endpoint and negative authorization tests pass.
6. Separate explicit Owner authorization for any write-capable branch authoring. Merge follows the repository's effective branch-protection rules and the central DCP-CEEP Merge Safety Gate; do not impose a universal Fresh Independent Review or H3 approval requirement. A reviewer approval is required only when the effective repository rules or a specific, documented Work Package policy requires it.


## Retry, recovery and cancellation runbook

1. Inspect the task state, attempt counter, maximum attempts, lease generation, checkpoint integrity and ordered task events before taking action.
2. A task in `RETRY_WAIT` is eligible only after its persisted `retry_after` timestamp. The claim operation checks that timestamp and increments the attempt counter atomically.
3. A task in `UNKNOWN` has no verified safe-to-resume checkpoint. An operator must inspect the evidence and explicitly call the owner-authorized `resume_unknown(task_id, actor)` operation. This records the actor and checkpoint sequence; it does not increase the maximum attempt budget.
4. A task in `DEAD_LETTER` is terminal for this Phase 1 implementation. Do not silently reset its attempt budget or requeue it. Create a separately reviewed recovery decision if policy later permits one.
5. To cancel an unclaimed task, call `cancel(task_id, actor)`; it becomes `CANCELLED`. For an active lease it becomes `CANCEL_REQUESTED`; only the same current worker and lease generation may acknowledge cancellation. If the lease expires first, recovery finalizes it as `CANCELLED`.
6. If checkpoint integrity is invalid, do not resume from it. The task remains `UNKNOWN` after lease expiry and requires explicit operator disposition.
7. Preserve the JobStore database and task event history during restart. Schema changes are additive only; the existing task rows and shared JobStore file remain authoritative.

## Disabled ingress / execution boundary

This lifecycle is a local durable planning primitive only. It does not expose an HTTP endpoint, start a listener/daemon, fetch webhook secrets, invoke GitHub write APIs, execute repository content, run subprocesses, create branches/commits/PRs, enroll Runners, invoke Terminal, provision cloud resources or merge. Any future ingress must remain disabled by default until a separate security/operational acceptance establishes secret custody, request authentication, trusted queue provenance, rate limits, network exposure, kill switch and observability.