# DCP Worker Phase 1 — Durable Read-Only Task State

**Status:** Draft implementation; exact-head validation and independent review required  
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
- Claim: atomic SQLite `BEGIN IMMEDIATE`, worker identity, expiry, incremented task lease generation and version.
- Transition: current lease generation plus expected version required; only `CLAIMED → PLANNING` is allowed for the dry-run path.
- Heartbeat: extends only the current, unexpired lease.
- Checkpoint: 32 KiB cap, SHA-256 integrity, monotonic sequence, sensitive-key rejection.
- Release/resume: preserves task state and rotates lease generation on the next claim.
- Audit: enqueue, claim, heartbeat, transition, checkpoint and release events.

Expired claims can be reclaimed atomically; old generations are rejected. The implementation never treats an expired or ambiguous task as completed.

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
