# DCP Repository Worker — Phase 0/1 Dry-Run Contract

**Status:** Initial implementation candidate; dry-run only  
**Source baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`  
**Related work:** #267 (read-only queue producer), #274 (worker governance), #276 (traceability), #283 (lease fencing candidate)

## Purpose

Add the first executable worker slice without creating another queue, scheduler, database, authorization plane, or repository executor. The existing #267 controller remains the sole producer of the dependency-aware queue. This component consumes its JSON artifact and produces deterministic task proposals.

## Implemented in this tranche

- Stable SHA-256 idempotency key bound to repository, issue, revision, source SHA, and policy version.
- Explicit task lifecycle transition allowlist and optimistic version check.
- Fail-closed validation of queue mode, read-only policy, duplicate Issue IDs, and malformed queue entries.
- Dry-run task proposals stop at `PLANNING`.
- Explicitly rejects transitions into `PATCHING` and later execution states while dry-run is enabled.
- Output records zero execution and zero repository mutation.

## State model

`DISCOVERED → ELIGIBLE → CLAIMED → PLANNING → PATCHING → TESTING → REVIEW_REQUIRED → APPROVED_TO_MERGE → MERGED → VERIFIED`

Terminal outcomes: `BLOCKED`, `FAILED`, `CANCELLED`. Invalid transitions, stale versions, missing prerequisites, and ambiguous policy must fail closed.

This tranche only simulates the first three transitions through `PLANNING`. The later states are contracts, not enabled behavior.

## Authority boundaries

| Capability | Phase 0/1 behavior |
|---|---|
| Read #267 queue artifact | Allowed |
| Calculate idempotency key | Allowed |
| Produce dry-run JSON proposals | Allowed |
| Persist durable worker state / acquire real lease | Not enabled |
| Read arbitrary issue comments or execute repository instructions | Not enabled |
| Write code, branches, commits, Issues, or PRs | Not enabled |
| Access secrets or GitHub App credentials | Not enabled |
| Enroll runners, provision cloud, deploy, run Terminal | Not enabled |
| Approve, resolve reviews, or merge | Never delegated to worker |

## Lease and persistence integration

Do not introduce a second job database. Before durable claims are implemented, reconcile the canonical JobStore and the monotonic lease-generation work in #283. A durable task record must bind repository, Issue, task revision, source SHA, policy version, lease generation, and checkpoint. A stale generation or task version must reject every state mutation.

## Dashboard controls

The existing Work Playlist Play/Pause/Resume/Stop/Next controls are currently planner controls: they select and checkpoint an eligible Issue locally. They do not dispatch a worker. The UI must continue to say this explicitly until a separately approved worker endpoint is implemented and tested. Do not relabel planner state as execution state.

## Next acceptance gates

1. Independent review of this state/policy contract and its tests.
2. Run the new unit tests plus existing queue-planner and Work Playlist suites on the exact PR head.
3. Add adversarial tests for duplicate delivery, stale source SHA, dependency changes after planning, replayed task revision, and cancellation races.
4. Integrate a durable state store only after JobStore/#283 reconciliation and migration review.
5. Add an authenticated, Owner-visible dry-run dispatch endpoint and UI status only after API/CSRF/tenant authorization tests.
6. Any write-capable branch authoring requires a separate explicit Owner approval, dedicated least-privilege GitHub App installation, sandbox isolation, budgets, audit provenance, and security acceptance.
7. Human review and exact-head H3 evidence remain mandatory; no self-approval or autonomous merge.

## Verification status

Not yet run in this PR. A passing test suite or merged code must not be inferred from source presence. The PR must record exact head SHA, workflow/job results, test counts, skipped tests, and review state before acceptance.
