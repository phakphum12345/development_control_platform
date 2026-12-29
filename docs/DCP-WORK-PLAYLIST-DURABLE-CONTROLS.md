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


## 2026-12-20 — Work Playlist lifecycle projection and readiness payload (#288)

This slice deliberately reuses the existing durable worker lifecycle being delivered by [PR #374](https://github.com/phakphum12345/development_control_platform/pull/374) under the Autonomous Repository Worker workstream. It does not introduce another task state machine, retry policy, dead-letter implementation, checkpoint format or audit journal.

### Changes in this Work Playlist slice

- The Play request now includes the server-verifier's required `hasAcceptanceCriteria` value for each candidate. The Gateway continues to independently re-fetch the Issue and verify measurable Acceptance Criteria; the browser field is not trusted as readiness authority.
- The Owner-only task status projection adds only bounded lifecycle fields from the existing WorkerTaskStore: `attempt_count`, `max_attempts`, `retry_after`, `last_error_code`, `dead_lettered_at` and `cancel_requested_at`.
- The projection still omits worker identity, active lease expiry, internal fingerprints and checkpoint content.
- The Work Playlist displays the existing lifecycle states `RETRY_WAIT`, `DEAD_LETTER`, `UNKNOWN`, `CANCEL_REQUESTED`, `CANCELLED`, and terminal `BLOCKED`/`FAILED` states with bounded reason/timing/attempt metadata.
- `UNKNOWN` is shown as requiring explicit operator recovery; `CANCEL_REQUESTED` is shown as awaiting acknowledgement by the current fenced worker. The UI does not resume, cancel, retry or dispatch work.

### Dependency and acceptance

- PR #374 remains the source of truth for bounded retries, checkpoint-gated lease recovery, UNKNOWN/manual resume, cancellation acknowledgement, dead-lettering, audit-chain integrity and restart/concurrency tests.
- This UI projection PR is safe to merge independently: before #374 is merged, the new response fields are null and no new task states are generated; after #374 is merged, the same response fields populate from the canonical WorkerTaskStore.
- #288 remains OPEN until its original Work Playlist acceptance, exact-head CI, applicable security review, adversarial end-to-end tests and post-merge verification are completed.
- Nothing in this slice enables event ingress, repository code execution, branch/PR writes, merge, deployment, Runner or Terminal actions.
