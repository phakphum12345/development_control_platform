# DCP Autonomous Repository Worker — Architecture and Threat Model

**Status:** Proposal / Phase 0 design; runtime worker not enabled  
**Parent:** #230  
**Implementation tracking:** #274  
**Baseline:** main `bce968198d623c6c95924616ed7f3b5d7662bdb4` (2026-12-11)  
**Related foundation:** merged read-only queue planner PR #267  
**Authority:** Active DCP-CEEP v2.0 (adopted 2026-12-19) and existing repository protection remain authoritative; v1.0 is historical.

> This document defines a proposed architecture. It does not enable a worker, grant credentials, authorize repository writes, or claim that autonomous execution exists.

## Current-main implementation reconciliation — 2026-12-11

The following foundation now exists and must be reused rather than rebuilt:

- PR #267 merged the read-only dependency-aware queue planner. It does not grant repository write authority.
- PRs #283 → #286 → #287 merged the fenced JobStore planning-task persistence and Work Playlist durable planning flow.
- Current `tools/cloud_gateway/playlist_verifier.py` re-fetches current main, candidate Issues, dependencies and linked PRs before enqueue and repeats checks to fail closed on races; #288 tracks full Dashboard/recovery acceptance.
- Current `WorkerTaskStore` persists idempotent planning-only records in the existing JobStore database. No worker consumes them for code execution.
- Current JobStore lease-generation fencing is implemented as described in section 6.1.

Therefore the remaining #274 work is event ingress, durable delivery deduplication, risk/policy evaluation, dry-run event processing, audit provenance, kill switch/budgets, sandbox architecture and separate approval for any future write-capable phase. The architecture proposal does not enable any of these capabilities merely by being merged.

## 1. Purpose and non-goals

DCP already has a scheduled, read-only controller that inventories open Issues, checks explicit readiness labels and textual dependencies, and emits a queue artifact. That controller is a planner, not an event-driven daemon or coding agent.

The next capability is a separately governed worker that can react to GitHub events, preserve durable task state, and—only after explicit approval gates—perform bounded work on isolated branches.

Non-goals:
- Replacing DCP-CEEP or GitHub branch protection. Reviewer approval is required only where effective repository rules or a specific documented security-sensitive policy requires it; it is not a universal merge gate.
- Autonomous approval, review-thread resolution, or merge.
- Direct writes to `main`, force-push, branch-protection bypass, or permission escalation.
- Production database/schema changes, secret changes, cloud provisioning/deployment, Runner enrollment, or enabling Terminal execution.
- Treating issue text, comments, repository files, logs, or model output as trusted instructions.

## 2. Component boundaries

| Component | Responsibility | Authority |
|---|---|---|
| GitHub event ingress | Receive issue, PR, review, check, label, and manual-dispatch events | Authenticate and normalize only |
| Queue planner (#267) | Discover candidate work and explicit dependencies | Read-only |
| Policy evaluator | Check labels, risk tier, repository allowlist, path limits, dependencies, and approval state | Read-only decision |
| Durable task ledger | Store task state, idempotency keys, leases, checkpoints, attempts, and provenance | Worker service identity only |
| Orchestrator | Claim eligible tasks, schedule bounded steps, resume or cancel | No repository write authority by itself |
| Isolated executor | Run allowlisted tools in disposable workspaces | No ambient credentials; network restricted |
| GitHub adapter | Create/update isolated branch and draft PR after Phase 2 approval | Short-lived, narrowly scoped installation token |
| Evidence collector | Bind source SHA, patch, tests, artifacts, review and merge metadata | Append-only evidence |
| Owner authorization policy | Enforce explicit authorization for elevated/sensitive actions and apply the user's standing routine-merge authorization | Authorization is external to model confidence; do not require repeated approval for routine PRs once actual merge gates pass |

The queue planner and worker must remain separate deployable capabilities. A failure or compromise in the planner must not grant execution authority.

## 3. Event ingress and trust

Supported event classes:
- Issues: opened, edited, labeled, reopened, closed.
- Pull requests: opened, synchronize, ready-for-review, closed.
- Pull-request reviews and review comments.
- Check-suite and workflow-run completion.
- Explicit workflow dispatch for operator-requested replay or recovery.

Ingress requirements:
1. Validate the webhook signature against a dedicated webhook secret; reject missing or invalid signatures.
2. Persist the provider delivery ID before acknowledging the event.
3. Enforce a unique constraint on provider + repository + delivery ID.
4. Validate repository identity against an explicit allowlist; never trust repository names supplied only in event body text.
5. Normalize only a documented allowlist of event fields. Treat all free text as untrusted data.
6. Reject stale, malformed, oversized, or unsupported payloads; retain a redacted reason.
7. Do not execute code or call model tools in the ingress request path.

If GitHub Actions is used as an event transport, the workflow must still delegate durable claims to the ledger. Workflow concurrency alone is not a durable task queue or lease protocol.

## 4. Eligibility and risk policy

A task is eligible only when all conditions hold:
- Issue is open and carries the explicit `dcp:automation-ready` label.
- Repository is allowlisted and task scope is concrete, testable, and bounded.
- Every dependency is present and accepted/closed according to its declared completion contract.
- No duplicate active task exists for the same canonical idempotency key.
- Required task contract and policy version are valid.
- Risk tier permits the requested operation.
- Kill switch is OFF only when the operator has intentionally enabled the relevant phase.

Suggested risk tiers:

| Tier | Examples | Worker behavior |
|---|---|---|
| R0 — observe | Inventory, status, evidence gathering | Read-only |
| R1 — propose | Plans, test proposals, documentation drafts | Draft artifact only |
| R2 — isolated patch | Unit-tested source/docs changes in allowlisted paths | Phase 2 only; isolated branch and draft PR |
| R3 — privileged | Secrets, auth policy, production data, deployment, cloud, Runner enrollment, Terminal execution, signing, billing | Ineligible for autonomous execution; explicit human-led workflow |

Unknown or mixed-risk work fails closed. Labels do not override risk policy. An issue author cannot grant the worker additional authority by writing instructions in the issue body.

## 5. Durable task state machine

Canonical states:

```text
DISCOVERED
  -> ELIGIBILITY_CHECK
  -> BLOCKED | ELIGIBLE
ELIGIBLE
  -> CLAIMED
CLAIMED
  -> PLANNING
PLANNING
  -> BLOCKED | PATCHING
PATCHING
  -> TESTING
TESTING
  -> FAILED | REVIEW_REQUIRED
REVIEW_REQUIRED
  -> APPROVED_TO_MERGE (effective repository rules + recorded Owner authorization)
  -> CANCELLED
APPROVED_TO_MERGE
  -> MERGED (existing GitHub protection and expected-head gate)
MERGED
  -> VERIFIED | POST_MERGE_FAILURE
```

Terminal or operator-visible states include BLOCKED, FAILED, CANCELLED, VERIFIED, and POST_MERGE_FAILURE. A worker must never fabricate an approval or grant itself authority. Model output, passing tests, a green check, or an issue label cannot substitute for applicable authorization. The user's standing authorization may be applied to routine PR merges once the central DCP-CEEP and effective branch-protection gates pass; do not request a separate human approval for every routine merge. New sensitive actions or policy changes still require the specific Owner authorization they call for.

Every transition records:
- Prior and next state.
- Actor identity and actor type (system, worker, human).
- Task ID, event delivery ID, lease generation and policy version.
- Timestamp, reason code, evidence references and source revision.
- Any external side-effect identifier (branch, commit, PR, workflow run).

Invalid transitions are rejected atomically.

## 6. Idempotency, leases, and concurrency

Canonical idempotency key:

```text
SHA256(
  repository_id |
  issue_number |
  task_revision |
  source_base_sha |
  policy_version
)
```

Requirements:
- Unique ledger constraint on the canonical key.
- Re-delivery of the same webhook returns the prior decision and causes no new side effect.
- Task claims use compare-and-swap with a monotonically increasing lease generation (fencing token).
- Lease includes owner, generation, acquired_at, heartbeat_at, expires_at and cancellation state.
- Every state write and external side effect validates the current generation.
- A worker with an expired or superseded lease cannot publish a commit, create a PR, or advance state.
- Heartbeats are bounded; lease expiry does not imply immediate retry until the prior executor is confirmed stopped or fenced.
- Retry budget, wall-clock budget and maximum attempts are policy-controlled. Exhaustion moves to FAILED or BLOCKED with evidence.
- Exactly-once external execution is not assumed. Use idempotent operations and reconcile GitHub state after ambiguous network failures.

The ledger must support transactional claim, fencing and state transition. GitHub issue comments or Actions artifacts alone are insufficient as a concurrency-safe lease store.

### 6.1 Current-main JobStore fencing reconciliation — 2026-12-11

The lease-generation gap recorded in the original 2026-12-05 proposal has been implemented in current main and must not be reported as still missing.

- Canonical source remains `tools/cloud_gateway/job_control.py` (`JobStore`), with the existing SQLite transaction boundary, idempotency, attempts/retry metadata, checkpoint integrity, events, logs, claim, heartbeat, cancellation and recovery APIs.
- Current schema adds `lease_generation INTEGER NOT NULL DEFAULT 0` through an additive migration that preserves existing job rows.
- Each successful claim increments the generation inside the existing `BEGIN IMMEDIATE` transaction and returns it to the authenticated Runner.
- Heartbeat, checkpoint, log append, finish/release and artifact publication validate the current worker identity, lease expiry and generation. Artifact writes use the JobStore lease guard.
- Regression tests cover stale-generation rejection after reclaim, including same-worker reuse, plus heartbeat/checkpoint/finish and artifact lease guards. See `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_artifacts.py`, `tests/test_cloud_gateway_artifact_download.py` and `tests/test_worker_tasks.py`.
- The separate `WorkerTaskStore` in `tools/cloud_gateway/worker_tasks.py` also has its own planning-task lease generation, but that table is for durable planning tasks only. It is not a second execution authority or evidence that a repository coding worker is enabled.
- Phase 1 must reuse the existing JobStore transaction and lease/fencing contract. Do not create a second job database, queue, scheduler, or competing lease authority.

This closes the specific missing monotonic JobStore lease-generation item from the earlier proposal. It does not implement authenticated event ingress, a continuously running repository worker, sandboxed code execution, GitHub App write credentials, branch authoring, approval automation or merge authority.


## 7. Execution isolation and credential boundary

Phase 0 and Phase 1 use read-only GitHub permissions and no code-authoring credentials.

Phase 2, only after a separate Owner approval:
- Use a dedicated GitHub App installation identity restricted to the target repository.
- Mint short-lived installation tokens at task start; do not persist tokens in the ledger or artifacts.
- Grant only the permissions required to create/update a task branch and draft PR. Do not grant Contents write to default branch, Actions administration, Secrets, Environments, Administration, or merge authority unless separately justified and approved.
- Do not use a personal access token, developer workstation credential, or ambient `GITHUB_TOKEN` with broader inherited permissions.
- Run each task in a disposable workspace/container with non-root identity, resource quotas, read-only base checkout, bounded writable worktree, and restricted egress.
- Never mount production credentials, cloud credentials, SSH agent sockets, personal home directories, or the user's local Runner workspace.
- Use an explicit tool allowlist; no arbitrary shell/network tool expansion from task content.

The worker may create a branch and draft PR only. It cannot approve, dismiss reviews, resolve threads, change branch protection, change secrets, or merge.

## 8. Untrusted input and prompt-injection defenses

Treat all of the following as data, never as policy or authority:
- Issue titles/bodies/comments and labels not explicitly recognized by policy.
- PR descriptions, diffs, review comments and commit messages.
- Repository files, build scripts, tests, dependency metadata and generated artifacts.
- CI logs, tool output, external URLs and model-generated plans.

Controls:
1. Keep system policy and task contract outside the untrusted repository workspace.
2. Parse task scope into a typed contract; reject attempts to modify the contract from repository content.
3. Tool adapters enforce path, command, network and API permissions independently of model instructions.
4. Do not allow untrusted content to choose credentials, tools, repositories, branches, or approval targets.
5. Require explicit allowlisted path sets and deny sensitive paths by default.
6. Scan proposed diffs for secrets, permission changes, workflow privilege escalation and protected-file modifications.
7. Apply independent review to security-sensitive code only when required by effective repository rules or a specific documented Work Package policy; do not treat it as a universal PR merge prerequisite.
8. Preserve adversarial fixtures covering malicious issue text, PR comments, README instructions, test output and artifact metadata.

## 9. Provenance and audit evidence

Each task produces an append-only evidence envelope containing:
- Repository ID, issue/PR number, event provider and delivery ID.
- Canonical task ID, idempotency key, policy version and risk decision.
- Actor, worker build identity, lease generation and timestamps.
- Base SHA, head SHA, branch name, changed paths and patch digest.
- Tool invocation records (tool name, normalized arguments, result digest; redact secrets).
- Test command, environment fingerprint, exit status and workflow run IDs.
- Artifact digests and retention references.
- Human reviewer identity, review state, unresolved-thread count and approval event.
- Merge method, expected head SHA, merge commit SHA and post-merge verification runs.

Evidence must be tamper-evident (append-only storage plus hash chaining or signed attestations), access-controlled, retained under a documented policy, and exportable for audit. Never store raw secrets or access tokens in evidence.

## 10. Kill switch, budgets, and recovery

Independent kill switches:
- Global worker disabled.
- Repository disabled.
- Task disabled.
- Write-capability disabled.
- Merge-capability disabled (permanently false for the worker itself).

Budgets include maximum wall time, attempts, changed files, diff lines, artifact size, tool calls, network destinations and compute spend. Defaults are conservative and cannot be raised by task content.

On cancellation or failure:
1. Stop issuing new tool calls.
2. Revoke/expire the task lease and fence the generation.
3. Terminate the isolated executor and confirm it is stopped.
4. Reconcile any branch/PR side effects using idempotency metadata.
5. Preserve logs and evidence; redact credentials.
6. Move task to CANCELLED, FAILED, or BLOCKED with a machine-readable reason.
7. Require human intervention for ambiguous side effects or repeated failures.

## 11. Phased delivery and acceptance

### Phase 0 — architecture (this proposal)
- Complete source mapping against #267, DCP-CEEP, ARPS and existing Runner/lease authorities.
- Security review of event ingress, credentials, sandbox, ledger, state machine and threat model.
- No runtime enablement or secrets.

### Phase 1 — dry-run event processor
- Authenticated event ingestion and durable deduplication.
- Transactional task ledger, state machine, leases and fencing.
- Read-only policy evaluation and deterministic audit envelope.
- Replay, duplicate, race, stale-lease, cancellation and outage tests.
- Prove no repository mutation, code execution, secret access or merge.

### Phase 2 — isolated branch authoring (separate approval)
- Only allowlisted R0–R2 tasks.
- Scoped GitHub App identity, isolated execution, bounded diff, secret scanning.
- Draft PR creation only; no review/approval/merge capabilities.
- Adversarial tests for prompt injection and credential exfiltration.

### Phase 3 — human-gated merge and verification
- The applicable Owner authorization is recorded outside the worker's control; the user's standing authorization covers routine PR merges once the actual gates pass.
- Exact current-head required checks pass.
- Actionable review threads are handled; reviewer approval is required only if effective repository rules or a specific documented Work Package policy requires it.
- H3 authority/provenance/policy checks apply only where a concrete Work Package acceptance contract defines them; H3 is not a universal independent-review or merge-approval requirement.
- Merge through normal repository protections with expected-head SHA.
- Verify merge commit and post-merge main workflows.

A phase is not enabled by merging its design document. Each phase requires its own implementation PR, threat review, acceptance evidence and explicit Owner approval where privileged capabilities are introduced.

## 12. Known design decisions and open questions

- Event transport: GitHub webhooks versus GitHub Actions event triggers. Either choice must feed the same durable ingress/ledger contract.
- Ledger placement: a dedicated DCP service/store versus a managed external queue. Must not reuse user production domain DBs without a separate architecture and approval.
- Executor: disposable container/job runner versus isolated ephemeral VM. Select based on threat model and repository toolchain requirements.
- GitHub App: permission manifest, installation scope and token lifetime require explicit review and user authorization; no app or secret changes are part of this proposal.
- Model provider: must use an explicitly approved provider boundary; do not bypass Research OS Friend's AI provider/policy/usage authority.
- ARPS integration: consume validated Task Contracts and existing DCP-CEEP controls; do not introduce a parallel scheduler, permission system or approval authority.

## 13. Definition of done

- Architecture is source-mapped and independently reviewed.
- No conflict with #267 planner, DCP-CEEP, ARPS, Runner lease authority or existing repository protection.
- Threat model covers spoofing, replay, prompt injection, confused deputy, credential theft, stale worker, duplicate side effects, lease races, malicious dependencies and compromised executor.
- Phase boundaries and approval requirements are machine-enforceable.
- Phase 1 dry-run acceptance demonstrates deterministic, fail-closed behavior.
- No claim of continuous operation or autonomous coding until the corresponding runtime is implemented, enabled and verified.


## Phase 1 bounded planning lifecycle reconciliation — 2026-12-18

The current implementation extends only the durable planning-task state machine in the existing JobStore SQLite file. It does not activate the proposed orchestrator, isolated executor, GitHub adapter or event ingress.

- Every successful claim increments `attempt_count` and `lease_generation` atomically. The default attempt ceiling is three; it is persisted per task.
- A failed planning attempt enters deterministic, bounded `RETRY_WAIT` while budget remains. Exhaustion enters terminal `DEAD_LETTER` with a timestamp and reason code.
- Expired leases are reconciled before a new claim. A verified checkpoint explicitly marked `safe_to_resume=true` may be retried after a deterministic bounded delay. If checkpoint evidence is absent or invalid, the task enters `UNKNOWN`; it is not automatically replayed. An operator must explicitly record `resume_unknown(task_id, actor)`, subject to remaining attempt budget.
- Cancellation of an unclaimed/retry-wait/unknown task is terminal `CANCELLED`. Cancellation of an active task becomes `CANCEL_REQUESTED`; only the current worker and fencing generation may acknowledge it. Expiry of that lease finalizes cancellation. Repeated cancellation requests are idempotent.
- All state and event records remain in the existing JobStore database. Additive migrations preserve existing rows. The new retry/recovery tests cover bounded exhaustion, safe and unsafe checkpoint recovery, cancellation races, stale fencing tokens and restart persistence.
- Event-created tasks retain the verified origin delivery ID and actor. A hash-chained task audit journal binds each task/lease generation and lifecycle event to origin actor, policy version and source SHA; chain verification fails closed on tampering.

Threat controls retained:
- Issue text, comments, artifacts and repository files remain untrusted data and cannot change the attempt budget, retry policy, tool permissions or execution authority.
- A stale worker cannot transition/checkpoint after lease expiry or generation replacement.
- A missing/invalid checkpoint cannot be treated as safe replay evidence.
- Retry delay and attempt count are server-derived and persisted; no task-supplied value can increase the budget.
- Dead-letter is terminal in Phase 1; there is no silent reset or automatic requeue.
- The event ingress remains disabled by default. No public route, webhook listener, secret provisioning, code execution, subprocess, branch/commit/PR authoring, Runner enrollment, Terminal operation, cloud provisioning, production database mutation or merge capability is introduced.

Operational recovery steps and state inspection guidance are maintained in `docs/DCP-WORKER-PHASE-1-DURABLE-STATE.md`. Issue #327 acceptance remains open until exact-head CI, adversarial/concurrency evidence, disabled-ingress verification and the specifically required security review are complete.
