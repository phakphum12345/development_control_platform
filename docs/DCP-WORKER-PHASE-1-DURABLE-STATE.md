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
- Expired lease recovery: a verified checkpoint explicitly marked `safe_to_resume=true` may enter bounded `RETRY_WAIT`; without a verified safe checkpoint the task enters `UNKNOWN` and requires an auditable operator resume. Exhausted attempts enter `DEAD_LETTER` with a stable `LEASE_EXPIRED_RETRY_BUDGET_EXHAUSTED` reason.
- Cancellation: unclaimed tasks become `CANCELLED`; active tasks enter `CANCEL_REQUESTED` and require acknowledgement by the current fenced worker, or are finalized on lease expiry. Repeated cancellation requests are idempotent.
- Release/resume: preserves planning state and rotates lease generation on the next claim while attempts remain. Releasing the final allowed attempt immediately enters `DEAD_LETTER`; it cannot strand an unleased `CLAIMED`/`PLANNING` task.
- Audit: enqueue, claim, heartbeat, transition, checkpoint, release, retry, recovery, cancellation and dead-letter decisions are persisted in the same JobStore database. Event-originated tasks retain the verified delivery ID and actor; every lifecycle audit record binds those values to policy version, source SHA, task ID and lease generation in a hash-chained `automation_task_audit` journal. Reads and appends verify the complete chain.

The lifecycle is fail-closed: expired or ambiguous work is never silently reclaimed unless a verified safe checkpoint permits retry. Every claim consumes one bounded attempt, and stale lease generations cannot commit transitions or checkpoints. The local hash chain detects in-place row tampering, interior deletion, and terminal suffix truncation: an independently persisted `head_id`/`head_hash` in `automation_task_audit_meta` must match the verified final audit row. Legacy stores receive a one-time anchor at migration; this detects future truncation but cannot retroactively prove that a pre-migration database was never truncated. A durable initialization marker prevents an empty chain from being silently rebuilt from the legacy event table on later restarts. The marker, chain and head anchor remain in the same SQLite database: this is not an externally signed attestation and cannot prevent a privileged database administrator from rewriting the entire database and recomputing the chain.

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

1. Validate PR #346 on its latest exact head across all required workflows; remediate any failure before review/merge.
2. Complete the Issue #327 adversarial, property/concurrency, restart/recovery and negative-authority evidence. The new tests are part of the required DCP Automation Controller workflow.
3. Obtain the independent security review explicitly required by Issue #327 and resolve every actionable review thread. This is a work-package-specific security acceptance, not a universal merge gate.
4. Keep event ingress disabled by default. The design/runbook must document secret custody, request authentication, trusted queue provenance, rate limits, network exposure, observability and a kill switch before a separately authorized implementation can expose any listener or endpoint.
5. Keep Dashboard/Play controls in read-only/dry-run mode until the separately reviewed server-side integration exists; do not accept browser-supplied queue artifacts as authoritative.
6. Any future branch-authoring or execution phase requires its own security review and explicit Owner authorization. Routine PR merge follows effective repository protection and the standing delivery protocol; the worker itself has no approval or merge authority.
