# Work Playlist — Durable Planning Controls

**Status:** Current-main implementation slice verified; planning-only  
**Merged implementation stack:** #283 → #286 → #287 (merged 2026-12-07)

## Play behavior

The Work Playlist's Play action now submits an Owner-authorized request to the Gateway:
- reads the current public `main` commit SHA from GitHub
- obtains a server-issued CSRF token from `/api/auth/session`
- sends only Issues classified `READY` by the live dependency-aware planner
- includes the explicit `dcp:automation-ready` label, revision, dependencies, unresolved/missing dependency lists and linked PR state
- calls `POST /api/automation/tasks/plan`

The Gateway requires an authenticated Owner, same-origin request, valid CSRF token, exact request fields, a valid source SHA, the known read-only policy, consistent ready count, explicit readiness label, READY status, no open or missing dependencies, and no linked PR. Idempotency is derived from repository, Issue, revision, source SHA and policy version.

## Status behavior

`GET /api/automation/tasks` returns durable planning task state to Owner only. Public responses omit worker identities, internal fingerprints and checkpoint payloads.

Play creates `ELIGIBLE` durable planning records. It does **not** claim or run a task. Pause, Resume, Stop and Next remain local playlist-selection controls; they do not pause, resume, cancel or dispatch a worker lease.

## Current safety gate

The current GitHub queue snapshot has 0 Issues carrying `dcp:automation-ready`, so Play must remain disabled and create zero records. PLANNABLE Issues are available for human review but are not silently promoted to automation-ready. Applying the label remains a deliberate Owner action.

## Current-main verification evidence — 2026-12-11

The original PR #287 audit gap is closed by the current-main server verifier; the earlier statement that enqueue does not re-fetch GitHub is superseded.

- `tools/cloud_gateway/playlist_verifier.py::verify_playlist_queue` reads the fixed repository's current `main` ref, rejects a stale source SHA, validates the exact read-only queue contract and re-fetches each candidate Issue from GitHub.
- It independently checks repository/Issue identity, open state, exact canonical URL, explicit `dcp:automation-ready` label, measurable acceptance section, dependency state, and linked PRs (including closed PR references).
- It rechecks the main SHA, candidate revision/labels/acceptance/dependencies, dependencies and PR inventory before returning the verified queue. GitHub errors, malformed responses, timeouts, oversized responses, redirects, stale data and verification races fail closed before enqueue.
- `tools/cloud_gateway/server.py` enforces authenticated Owner, same-origin and CSRF, exact request keys and invokes the verifier before `WorkerTaskStore.enqueue`.
- `WorkerTaskStore` persists planning state with idempotency keys bound to repository, Issue, revision, source SHA and policy version, a unique constraint and transactional enqueue.
- `tests/test_playlist_verifier.py` covers stale main, fabricated Issue, forged readiness label, incomplete acceptance, stale revision, missing/open/reopened dependencies, linked open/closed PRs, GitHub outage, main changing during verification, interrupted enqueue rollback and ten sequential plus ten concurrent Play requests reusing one plan.
- The current live GitHub query returned zero open Issues with the `dcp:automation-ready` label. Empty Play remains a valid no-op and must create zero plans.

## Remaining boundary

This is still planning-only. It does not implement a continuously running repository worker, code execution, branch/commit/PR authoring, GitHub App write credentials, review/approval automation, merge, deployment, Runner or Terminal authority. Lease/checkpoint primitives in the durable store are not proof that an execution worker is enabled or accepted.

Before any write-capable execution, #274 must pass its separate event authentication, idempotency, fenced lease, sandbox, audit, budget, kill-switch and explicit human-approval gates. #288 remains open until its full acceptance checklist, including Dashboard state/recovery behavior and exact-head independent review/post-merge verification, is reconciled against current source and evidence. A browser-provided snapshot is never authority to execute code.


## 2026-12-20 — Dashboard planning lifecycle clarity (#288)

- The Dashboard now reports the post-Play local mode as `PLANNING`, not `PLAYING`, because Play persists planning records and does not start a worker.
- Pause and Resume messages explicitly describe local playlist state only. Stop explicitly states that existing durable plans are not cancelled or modified.
- The UI regression suite now verifies that a paused selection survives page reload and that recovery/Resume do not enqueue or dispatch work.
- This is a bounded #288 UI-state clarity/recovery slice. It does not close the full #288 acceptance checklist: server-side lifecycle/retry/quarantine evidence, broader adversarial E2E and post-merge verification remain separate gates.


## 2026-12-20 — Durable planning lifecycle and recovery (#288)

The existing `WorkerTaskStore` remains the sole DCP planning-task store and continues to share the existing Gateway `JobStore` database. This change adds bounded recovery metadata and state transitions to that store; it does not create a second queue, DAG, scheduler, worker runtime, or execution authority.

### Planning lifecycle

- `ELIGIBLE`: a server-verified candidate was accepted into the durable planning store.
- `CLAIMED` / `PLANNING`: an existing planning worker has a current fenced lease. This is not permission to execute repository code.
- `RETRY_WAIT`: a known transient failure occurred. The lease is released and a retry is scheduled using exponential backoff (5 seconds, doubling to a maximum of 300 seconds).
- `FAILED`: a non-retryable failure was recorded with a safe stable error code.
- `QUARANTINED`: the bounded retry budget (3 attempts by default) was exhausted, or an expired lease had already exhausted that budget. A quarantined task is never claimed automatically.
- `BLOCKED`: a policy/dependency/source condition requires intervention and a bounded reason code is recorded.
- `NEEDS_REVIEW`: a planning result is ready for review only after a verified checkpoint named `plan-created` contains a SHA-256 plan digest and non-empty evidence references.
- `SUPERSEDED`: a newer server-verified Issue revision, source SHA or policy version replaced an older unclaimed plan. An active worker must revalidate the current source and call the fenced supersede operation itself.

The retryable error-code allowlist is deliberately narrow. Provider, GitHub and transient transport failures may retry; authorization/policy failures do not. Failure details are stored as stable codes, not raw exception messages, tokens, request bodies or provider diagnostics.

### Fencing and recovery

- Every claim increments the lease generation and task version. Stale workers cannot transition, checkpoint, fail or supersede a task after another worker has reclaimed it.
- Voluntary release/reclaim preserves planning checkpoint state and does not count as a failed attempt.
- Retry attempts are counted at claim/reclaim boundaries and bounded by the stored maximum.
- Quarantine and supersession are append-only evented transitions. Enqueue of a new verified revision supersedes only older plans that are not actively leased; active workers must revalidate before superseding.
- Owner-visible task responses expose only bounded lifecycle metadata (attempt counts, retry time, stable reason codes and replacement source revision). They continue to omit worker identity, internal fingerprint, lease expiry and checkpoint payload.
- Dashboard displays `RETRY_WAIT`, `FAILED`, `BLOCKED`, `QUARANTINED`, `NEEDS_REVIEW` and `SUPERSEDED` with issue number/reason/attempts where present. It does not convert these into success states.

### Readiness contract correction

The existing server-side `verify_playlist_queue` requires the exact candidate field `hasAcceptanceCriteria`, but the Dashboard's Play payload previously omitted it. The Dashboard now transmits the value it derives from the same bounded Issue body; the server independently re-fetches and verifies the actual Acceptance Criteria before enqueue. Browser-provided readiness is still not an authority.

### Explicit non-goals

- No code execution, branch creation, commits, PR authoring, GitHub writes, merge, deployment, Runner or Terminal activation.
- No task state is marked `COMPLETED` or `VERIFIED` merely because a plan was persisted or an Agent response exists.
- No automatic addition of `dcp:automation-ready` labels.
- No retry of ambiguous side effects; this store currently owns planning state only.

### Validation added

- Retry/backoff and retry-budget quarantine tests.
- Expired-lease quarantine and fencing tests.
- Verified-revision supersession and stale-worker rejection tests.
- Plan-created checkpoint digest/evidence requirements and `NEEDS_REVIEW` tests.
- Safe owner response projection and Dashboard recovery-state rendering tests.
- Acceptance Criteria payload regression for the existing server verifier contract.

This is a bounded implementation slice of #288. The full issue remains OPEN until exact-head CI, security review, all original adversarial cases, required branch governance and post-merge verification are complete.
