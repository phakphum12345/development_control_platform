# Work Playlist — Durable Planning Controls

**Status:** Draft implementation; planning-only  
**Stack:** #283 → #286 → #287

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

## Not implemented

- server-side GitHub re-fetch or artifact signature verification at enqueue time
- a continuously running worker or automatic issue execution
- PATCHING, tests/build execution, branch/commit/PR creation
- GitHub App credentials or write-capable token
- approval, review resolution, merge, deployment, Runner or Terminal authority

Before any future write-capable execution, the server must re-fetch current Issue state, dependencies, labels, linked PRs and source SHA from a trusted GitHub integration, verify provenance and policy, and pass a separate explicit Owner/security gate. A browser-provided snapshot is never sufficient authority to execute code.
