# DCP Unified Execution Coordinator — Architecture & Delivery Specification

**Repository:** `phakphum12345/development_control_platform`  
**Document status:** PROPOSED — architecture and delivery plan; not an authorization to enable execution  
**Operating protocol:** DCP-CEEP v2.0 (Active from 2026-12-19); v1.0 retained as historical record  
**Related interaction protocol:** DCP Runner Collaboration & Execution Protocol (RCEP)  
**Baseline reviewed:** `main` at `249560f1b8a63c1c7f50609149898453afe43eb5`  
**Last reviewed:** 2026-12-02

> This document defines how existing DCP scheduling, Job Control, Runner Registry, Local Runner, workspace, artifact, policy and Dashboard components are to work together. It is not evidence that every behavior below is implemented or accepted. Source, tests and exact-head evidence remain authoritative.

---

## 1. Purpose and outcome

Provide one governed execution-coordination model for the whole DCP repository. Operators may select a Runner manually or allow DCP to select one automatically, while both paths use the same authorization, eligibility, capacity, lease, isolation, cancellation, recovery, audit and acceptance controls.

The desired user journey is:

`Project → Plan → Jobs → Queue → Eligible Runner → Isolated Execution → Evidence → Review → Acceptance`

The Coordinator must make multi-job and multi-project work predictable without creating duplicate Runner agents, duplicate queues, duplicate authorization systems or a second cloud-provisioning path.

### 1.1 Required outcomes

- Manual and Automatic are dispatch strategies, not separate execution engines.
- A job has at most one valid active lease owner at a time.
- Runner, project, tenant (where tenant authority is implemented), and global concurrency limits are enforced server-side.
- Every job uses a distinct, ownership-bound workspace and bounded resources.
- Heartbeat, lease renewal, cancellation and fencing apply throughout the job lifecycle, not only during the build subprocess.
- Retries and recovery are bounded, idempotent and checkpoint-aware.
- Project workflows support explicit dependencies and bounded parallelism.
- Completion is evidence-based at Task, Job, Project, Work Package and Release levels.
- UI status is derived from backend state and never grants authority.
- Unknown, stale, skipped, unconfirmed or missing evidence never becomes PASS by inference.

## 2. Scope and architecture decisions

### 2.1 Reuse the existing control plane

The Coordinator is a logical capability within the existing DCP control plane. It is not a third Runner or a parallel service.

| Responsibility | Existing subsystem to reuse | Design responsibility |
|---|---|---|
| Durable job state and idempotency | Job Control Plane / `JobStore` | Canonical job identity, state transitions, attempts, checkpoints and events |
| Worker identity and liveness | Runner Registry and dedicated Runner credentials | Authenticated worker identity, capabilities, online/draining/offline state |
| Eligibility and dispatch | Runner Scheduler and `POST /v1/runner/claim` | One authoritative server-side eligibility decision |
| Local execution | `tools.local_runner_agent` and its service/supervisor | Execute only a claimed, authorized job |
| Workspace safety | `WorkspaceManager` and platform isolation adapters | Per-job workspace ownership, quota, cleanup and verified isolation boundary |
| Artifacts | Gateway Artifact Store and Artifact Center | Bounded upload, ownership, provenance and digest verification |
| User interaction | Runner Management, Job/Project Dashboard | Manual selection, Automatic selection, status, approval and evidence |
| Operating governance | DCP-CEEP v2.0 and RCEP | Work sequencing, authority, audit, evidence and merge gates |

Do not create a second JobStore, Runner Registry, scheduler, token store, policy engine, artifact store or cloud provisioning manager.

### 2.2 Execution mode versus authority

The following concepts must remain separate:

- **Dispatch mode:** Manual or Automatic.
- **Connection state:** disconnected, connecting, connected, error or unknown.
- **Enrollment state:** enrolled, not enrolled, expired or unknown.
- **Availability:** online, busy, draining, offline or unknown.
- **Authorization:** no grant, pending, approved, expired, revoked or unknown.
- **Execution state:** disabled, enabled for a bounded scope, running or stopped.

Selecting Automatic must never authorize execution. Selecting a Runner manually must never bypass capability matching, trust policy, approval, lease or resource limits.

RCEP actions remain distinct:

1. Connect Only — read-only status and inspection.
2. Collaborative Development — proposal first; each write requires a separate scoped grant.
3. Backend Execution — typed approved jobs through the existing Job Control Plane.
4. Disconnect / Disable — stop admission and revoke/cancel according to the existing lifecycle.

Auto-Connect is not Auto-Execute. Installed is not Enrolled; Enrolled is not Connected; Connected is not Authorized.

## 3. Dispatch contract

### 3.1 Manual mode

1. The operator selects a specific enrolled Runner.
2. The Gateway independently verifies freshness, online state, non-draining state, host OS, detected capabilities, trust allowlists, authorization and capacity.
3. If the selected Runner is ineligible, the job remains queued with a typed reason; DCP must not silently substitute another Runner.
4. The operator may explicitly change the selected Runner or switch to Automatic mode.
5. The final claim is still an atomic server-side claim. A UI selection is a preference, not a lease.

### 3.2 Automatic mode

The Scheduler selects only from eligible registered Runners. Eligibility is a hard filter; scoring happens only after policy checks.

Hard filters:
- authenticated and enrolled worker identity;
- fresh heartbeat and online/non-draining state;
- matching host OS and verified capability set;
- authorized repository/project and immutable source identity;
- required execution grant and policy version;
- available Runner, project and global capacity;
- acceptable workspace and disk/resource preflight;
- no conflicting active lease or prohibited project lock.

After filtering, a deterministic policy may rank candidates using:
1. exact capability fit (avoid unnecessary over-capable hosts);
2. available capacity and measured resource headroom;
3. active queue depth and current concurrency;
4. locality/affinity only when explicitly configured and safe;
5. recent failure/cooldown state;
6. fairness/aging to prevent starvation.

Tie-breaking must be deterministic and auditable. Do not rely on unverified self-reported CPU/RAM or invent resource metrics when a Runner cannot provide trustworthy measurements. If no candidate is eligible, retain the job in Queue with a reason and next eligibility check; do not auto-provision a VM or enable cloud fallback.

### 3.3 Common dispatch path

Both modes converge on the same path:

`Validate → Authorize → Filter → Select → Atomic Claim → Lease → Workspace → Execute → Verify → Finish → Release`

The Gateway/JobStore is authoritative. A Runner may not declare a job claimed merely because it received a UI assignment or saw the job in a list.

## 4. Concurrency, leases and conflict prevention

### 4.1 Required limits

Support independently configurable and server-enforced limits:

- maximum active jobs per Runner;
- maximum active jobs per project/workspace;
- maximum active jobs per tenant, only where trusted tenant identity and isolation are implemented;
- global maximum active jobs;
- maximum active workspaces and bytes per workspace;
- per-job CPU, memory, disk, process, output, network and wall-clock limits where the platform can enforce them.

Initial safe defaults should be conservative and documented. A limit may be raised only through an authorized configuration change with audit evidence.

### 4.2 Atomic claim and fencing

- Job claim and lease ownership must be atomic under concurrent requests.
- Enforce one current lease owner per job; reject stale, expired, wrong-worker and wrong-generation operations.
- **Historical finding (superseded by §16):** the 2026-12-02 source review found no persisted lease generation. That finding is retained as historical context only and is not a statement about current `main`. Current `JobStore` persists `lease_generation`, increments it atomically on claim, and checks the generation together with worker identity and lease expiry for lease-bound mutations. Artifact publication uses `JobStore.lease_guard`; retain this single fencing authority and do not add a parallel lease ledger.
- A requeued job must not accept writes from its previous worker.
- Artifact publication and terminal success must be fenced by the current lease.
- Never assume that fencing can undo external side effects. Job operations must be idempotent or explicitly marked unsafe to retry.

### 4.3 Conflict classes

| Conflict | Required behavior |
|---|---|
| Same Job claimed concurrently | Exactly one valid lease owner |
| Same idempotency key and same request | Return the existing job/result without duplicate execution |
| Same idempotency key with different request | Reject as conflict |
| Multiple jobs for one project | Apply configured project concurrency/lock policy |
| Shared mutable resource | Require an explicit resource lock or serialize the conflicting operations |
| Same workspace requested twice | Reject; allocate one unique workspace per job |
| Old worker returns after lease loss | Fence every state/artifact write |
| Runner draining | No new claims; active job follows bounded drain policy |

A project-level lock must not be used as a blanket substitute for job-level isolation. Parallel work is allowed only when the dependency graph and resource-conflict policy prove it safe.

## 5. Job and project orchestration

### 5.1 Job state machine

Use the existing Job Control Plane states and extend only through reviewed schema/API changes. At minimum, the user-facing lifecycle must distinguish:

`queued → running → cancel_requested → succeeded | failed | cancelled | unknown/unconfirmed`

Retry scheduling and lease expiry must be represented as explicit events/attempt metadata, not disguised as success or a fresh unrelated job.

### 5.2 Project workflow graph

A Project may contain a directed acyclic graph (DAG) of typed Tasks. Each Task references:
- stable task ID and project ID;
- immutable source revision/fingerprint;
- typed operation/target and required capabilities;
- dependency task IDs;
- approval and policy references;
- resource/time/output limits;
- expected outputs and acceptance criteria;
- idempotency key and retry policy.

Rules:
- reject cycles and unknown dependency IDs before scheduling;
- schedule a task only after all required dependencies reach acceptable terminal states;
- allow independent tasks to run in parallel within configured limits;
- failure blocks only dependent tasks unless the project policy declares a wider stop condition;
- cancellation propagates to dependent/running work according to explicit policy;
- partial results remain visible and are never reported as full Project success;
- a project is complete only when every required task and project-level gate passes.

Do not accept arbitrary shell strings or browser-supplied command payloads. Tasks must resolve to typed operations supported by an authorized executor.

### 5.3 Retry and resume

- Classify errors as permanent, transient, policy-denied, cancelled, resource-exhausted or unconfirmed.
- Retry only transient and explicitly retry-safe operations.
- Apply maximum attempts, exponential backoff with jitter and a maximum delay.
- Check idempotency and lease state before every retry.
- Resume only from integrity-verified checkpoints marked safe-to-resume.
- Re-run preflight, authorization, source SHA and capability checks before resume.
- Never replay a non-idempotent side effect based only on a checkpoint label.
- If final state cannot be confirmed, report UNCONFIRMED and require reconciliation rather than claiming success.

## 6. Lifecycle, recovery and resource safety

### 6.1 Heartbeat coverage

Heartbeat/lease renewal and cancellation checks must cover every potentially long-running stage, including:
- queue claim and workspace allocation;
- source checkout/materialization;
- dependency or tool preparation when separately approved;
- build/test/typed execution;
- artifact packaging and upload;
- final verification and finish.

A long-running stage must not outlive its lease silently. Use one reviewed lease-renewal mechanism with bounded request timeouts and a clear failure policy. If lease renewal fails, stop or quarantine work safely and fence subsequent writes.

### 6.2 Cancellation and draining

- Cancellation is cooperative first, then bounded process-tree termination through the verified platform adapter.
- Do not report cleanup PASS without independent evidence.
- Runner Drain prevents new claims while allowing only the configured bounded active-job policy.
- Disconnect/disable revokes pending authority and blocks new work; it must not silently erase enrollment or user data.
- Cancel during checkout, execution, packaging or upload must not publish an invalid success artifact.

### 6.3 Workspace lifecycle

- One private workspace per Job, bound to Job ID and authenticated Worker ID.
- Enforce canonical paths, no symlink/reparse-point escape, quotas, file-count and archive limits.
- Reconciliation may remove only a workspace whose ownership marker and terminal job/lease state are independently verified.
- Preserve unknown, active, lease-expired, mismatched and retained workspaces for investigation.
- Crash cleanup and retention must be bounded, auditable and idempotent.
- Workspace isolation is not an OS sandbox. Untrusted code execution remains blocked until the platform-specific isolation acceptance gate passes.

### 6.4 Artifact integrity and provenance

Each artifact must be bound to Job, Project, source revision, Runner, current lease, operation, timestamp, size and SHA-256 digest. Verify digest on upload and download; prevent publication from stale leases; retain bounded metadata and audit history. Retention pruning must be scheduled and observable, not silently assumed to occur.

## 7. Authorization, secrets and infrastructure boundaries

- Enforce authorization at the Gateway/server, never only in the UI.
- Bind every write or execution approval to actor, project/workspace, exact source SHA/fingerprint, Runner identity, typed operation, paths where relevant, policy version, expiry and resource limits.
- Project write and job execution are distinct grants.
- Runner credentials are dedicated, unique, revocable and never placed in command-line arguments, job payloads or logs.
- Secrets are injected only through approved host-side secret handling and never inherited by untrusted build processes unless explicitly required and separately approved.
- Cloud Provisioning, VM Creation, deployment, provider activation, external network access and budget changes remain OFF unless separately authorized through their existing governance.
- No automatic install, provisioning, cloud fallback, push, merge or production deployment is introduced by this specification.

## 8. Observability and operator experience

Runner Management and Project/Job views should display backend-confirmed:
- selected dispatch mode and selection reason;
- eligible/ineligible Runner list with reason codes and capability freshness;
- queue age, priority, dependencies and estimated resource class (only when evidence exists);
- active jobs, concurrency usage and workspace quota;
- lease expiry/renewal, heartbeat age and attempt count;
- cancellation/drain/recovery state;
- stage timeline, bounded/redacted logs and error classification;
- artifact metadata, digest verification and provenance;
- approval actor/scope/expiry and audit references.

Every scheduler decision must emit a structured event with a policy version, candidate set, rejected-candidate reason codes, selected Runner and decision timestamp. Never expose secrets or unrestricted environment data.

## 9. Existing implementation map and evidence boundary

The following paths were inspected on the reviewed baseline. Their presence is not a claim that all requirements in this specification have passed:

| Area | Source/document anchor | Initial assessment |
|---|---|---|
| Launcher and explicit service modes | `Start-DCP-Gateway-Runner.ps1`, `tools/local_runner_agent/__main__.py` | Existing modes include enroll-only, once and serve; validate exact behavior in tests and supported host |
| One-job pipeline | `tools/local_runner_agent/pipeline.py` | Existing one-job pipeline; lifecycle-wide lease coverage and race behavior require focused audit |
| Durable Job state | `tools/cloud_gateway/job_control.py` | Existing idempotency, attempts, retry metadata, checkpoints and lease-bound lifecycle; adversarial concurrency/recovery acceptance remains |
| Runner scheduling | `docs/runner-scheduler.md` and Gateway claim route | Capability/host matching documented; exact scheduler source and concurrency integration must be mapped |
| Workspace | `tools/local_runner_agent/workspace.py` | Existing ownership/quota/cleanup foundations; target-host ACL and crash acceptance remain distinct |
| Checkout | `tools/local_runner_agent/checkout.py` | Existing bounded immutable source checkout; adversarial archive/host acceptance must remain linked |
| Artifact store | `tools/cloud_gateway/artifacts.py` | Existing SHA-256 upload/download foundations; complete user-journey provenance remains |
| RCEP interaction | `docs/DCP-RUNNER-COLLABORATION-EXECUTION-PROTOCOL.md` | Adopted design boundary; implementation phases and target-host acceptance are separate |
| Whole-project ordering | `docs/DCP-MASTER-PROJECT-PLAN.md`, `docs/DCP-MASTER-FEATURE-BACKLOG.md`, `docs/DCP-REMAINING-WORK-INVENTORY.md` | Existing canonical plans; this document adds Runner coordination dependencies and must not replace their registers |

Before implementation, update this table with exact source symbols, tests, workflows and SHA. Mark every claim PASS, FAIL, SKIPPED, UNKNOWN or IN_PROGRESS under DCP-CEEP; do not use a generic “done” label.

## 10. Repository-wide delivery order

This specification does not replace the Master Project Plan, Master Feature Backlog or Remaining Work Inventory. The following is the recommended dependency order for executing those existing work packages. Work may proceed in parallel only where the dependency and safety conditions below are satisfied.

### Stage A — Governance and source truth

1. **WP-00A — Baseline and tree capture:** record exact main SHA, branches, open PRs, workflow state and source inventory.
2. **WP-00B — Module/API/Dashboard/workflow mapping:** trace source entry points, route handlers, schemas, UI actions and configuration.
3. **WP-00C — Test traceability:** map test functions, fixtures, workflow jobs and skipped tests to requirements.
4. **WP-00D — Documentation reconciliation:** align Index, roadmap, backlog, implementation status, traceability and continuity ledger without rewriting historical evidence.
5. **WP-00E / WP-01–WP-17 — Atomic acceptance closure:** use the current atomic acceptance map and close security/API gaps in dependency order. No broad “all green” claim substitutes for requirement-level evidence.

**Exit:** current source-to-requirement map and exact-head baseline are reviewable. Unknown mappings remain explicitly open.

### Stage B — Isolation and supported-host trust gates

6. **WP-18A — Linux isolation acceptance.**
7. **WP-18B — Windows PSEC isolation acceptance.**
8. **WP-18C — Process-tree and workspace cleanup acceptance.**
9. **WP-18D — Adversarial security and target-host tests.**
10. **WP-18E — Exact-head CI, independent security review and evidence reconciliation.**
11. **WP-19 — Supported Windows host and Dashboard → Local Auth Proxy → Gateway → Runner acceptance.**

WP-18 platform acceptance is a hard prerequisite for enabling the corresponding untrusted-code/Terminal execution path. A platform may remain unsupported/blocked; do not mark it VERIFIED from unit tests or hosted CI alone.

**Exit:** each supported platform has independent evidence for filesystem, network, process-tree, cancellation, lease-loss and cleanup behavior; unsupported platforms remain fail-closed.

### Stage C — Runner coordination and job lifecycle

12. **UEC-00 — Source and contract reconciliation:** complete source/test/API crosswalk for Runner Registry, JobStore, Scheduler, RCEP, Runner launcher, pipeline, workspace and artifact paths. Reuse RCEP-0 work; do not duplicate it.
13. **UEC-01 — Canonical dispatch and policy contract:** specify Manual/Automatic semantics, eligibility reason codes, authorization boundaries, deterministic selection and no-fallback behavior.
14. **UEC-02 — Atomic scheduling and concurrency:** verify or implement atomic claim, per-Runner/project/global capacity, resource locks, fairness and deterministic tie-breaking.
15. **UEC-03 — Lease fencing and lifecycle-wide heartbeat:** verify or implement generation/token fencing and heartbeat/cancellation across checkout, execution, packaging, upload and finish.
16. **UEC-04 — Retry, checkpoint and recovery:** verify attempt limits, retry classification, backoff, safe resume, stale-worker rejection, restart recovery and orphan reconciliation.
17. **UEC-05 — Workspace and artifact provenance:** verify per-job isolation, quotas, artifact lease binding, SHA-256 and retention evidence.
18. **UEC-06 — Project DAG orchestration:** add typed tasks, dependency validation, bounded parallelism, failure propagation and project completion gates only after job-level guarantees are accepted.
19. **UEC-07 — Runner/Project UI integration:** connect Manual/Automatic selection and status views to backend-confirmed decisions; UI selection never grants authority.
20. **UEC-08 — Multi-runner adversarial acceptance:** concurrent claim, duplicate request, capacity, starvation, cancellation, lease expiry, restart, mixed OS/capability and artifact race matrix.

**Exit:** one authoritative Coordinator path serves both dispatch modes; no duplicate Runner service or queue exists.

### Stage D — Complete the initial product journey

21. **WP-20 — Artifact provenance and end-to-end SHA-256:** verify Dashboard-to-download provenance and stale-lease rejection.
22. **WP-21 — Local Folder dependency-managed targets:** define explicit install/network approval, immutable snapshot and dependency cache policy before adding package installation.
23. **WP-22 — Runner interruption recovery and workspace lifecycle:** close real host interruption, process cleanup, checkpoint and reconciliation evidence.
24. **WP-23 — Framework build/runtime adapters:** expand only with typed target contracts, preflight, resource limits and supported-host evidence.
25. **WP-24 — Import → Build → Preview → Test:** integrate the complete authenticated user journey and prove source-to-artifact provenance.
26. **WP-25 — Browser traces, visual regression and accessibility:** add retained traces, deterministic baselines, WCAG/axe and cross-browser acceptance.
27. **WP-26 — Security scanners and supply-chain evidence:** dependency, secret, license, SBOM and provenance policies with machine-readable reports.

**Exit:** supported project types can be imported, built, previewed and tested end-to-end with evidence. Unsupported frameworks remain explicitly unsupported.

### Stage E — Advanced workspace and operations

28. **WP-27 — Developer Workspace and Visual Workflow Builder:** deliver editor/Git/workflow capabilities with diff-first, approval-bound writes and typed nodes.
29. **WP-28 — Operations, monitoring, backup/restore and disaster recovery:** implement observable health, resource limits, verified backup/restore drills and recovery evidence.
30. **WP-29 — AI Analyze/Propose/Apply/Verify and plugin ecosystem:** integrate only with explicit approval, provenance, scoped permissions and reversible changes.
31. **WP-30 — DCP self-test, controlled upgrade and rollback:** signed/versioned packages, pre-upgrade recovery point, compatibility checks and rollback rehearsal.

### Stage F — Final repository acceptance

32. **WP-31 — Final repository-wide regression and release gate:** close the source/requirement/test/workflow matrix, verify all required CI on exact heads, reconcile open PRs and blockers, inspect security and operational acceptance, and publish a final evidence-backed completion report.

**Exit:** no P0/P1 requirement is silently skipped; all remaining limitations are documented; every merged change is verified on main; final completion is not claimed while any required gate is FAIL, UNKNOWN, SKIPPED or IN_PROGRESS.

## 11. Parallel work policy and critical dependencies

Parallelize only independent tasks:
- WP-00B and WP-00C may proceed in parallel if they share a pinned baseline.
- WP-18 platform work may proceed in parallel by OS, but shared process/cleanup contracts must remain consistent.
- WP-20 artifact provenance and WP-22 recovery can proceed in parallel after their shared lease/artifact interfaces are frozen.
- WP-23 adapter work may proceed by framework after the typed job, capability and artifact contracts are stable.
- WP-25 scanners may proceed independently where they do not execute imported code or bypass approval.
- UI work may proceed against contract tests, but cannot imply backend authority or completion.

Hard dependencies:
- UEC-00 before UEC implementation changes.
- UEC-01 before UI behavior is wired.
- UEC-02/03 before bounded multi-runner execution is enabled.
- WP-18 host acceptance before the affected untrusted execution capability is enabled.
- UEC-03/04 before reliable retry/resume or project DAG execution.
- UEC-05 before artifact-backed Project completion.
- UEC-08 and WP-19 before declaring supported multi-runner host acceptance.
- WP-20–WP-26 before claiming the complete initial import/build/preview/test quality journey.
- WP-28 and WP-30 before release/upgrade readiness.
- WP-31 after all required upstream work and merge gates.

If a prerequisite is blocked, continue only independent documentation, test design, read-only inventory or safe implementation work. Do not bypass the blocked gate.

## 12. Definition of Done

### Task
- Exact scope and source revision recorded.
- Typed operation and required authority verified.
- Tests and failure behavior pass.
- Logs/output are bounded and redacted.
- Result and artifacts are verified.

### Job
- Current lease owner is verified.
- Terminal state is confirmed by Gateway.
- Workspace cleanup/reconciliation result is evidenced.
- Artifact hashes and provenance pass where applicable.
- No stale worker can publish or mutate state.

### Project
- All required DAG nodes and dependencies reach acceptable terminal states.
- Required integration, security and quality gates pass.
- All expected outputs are linked to immutable source and evidence.
- Partial/blocked tasks are visible and prevent false completion.

### Work Package / Release
- Requirements map to source, tests, workflows and acceptance evidence on exact SHA.
- CI, independent review, applicable target-host checks and operational limitations are recorded.
- Required approvals are complete.
- Merge and post-merge verification follow DCP-CEEP.
- No unresolved P0/P1 blocker is hidden or relabelled PASS.

## 13. DCP-CEEP execution and reporting rules

Every implementation increment must follow the adopted sequence:

1. Recon
2. Inventory
3. Gap Analysis
4. Planning
5. Implementation
6. Testing
7. Evidence
8. Review
9. PR
10. Merge Gate
11. Post-Merge
12. Next Work

For each increment, record repository/branch/base/head SHA, changed files, tests and exact workflow/job results, review threads, FAIL/UNKNOWN/SKIPPED items, blockers, corrective actions, merge authorization and next exact action.

Required documentation updates are append-only where historical evidence exists:
- relevant architecture/API document;
- Master Project Plan or Master Feature Backlog when scope/status/dependencies change;
- Remaining Work Inventory and Requirements Traceability;
- Test and Acceptance Matrix;
- Documentation Index;
- CEEP Continuity Ledger.

Do not rewrite old audit snapshots to look current. Add a dated exact-SHA reconciliation.

## 14. Immediate next work

1. Re-read current main and open PR heads before implementation; the baseline in this document is the reviewed planning baseline, not a permanent lock.
2. Reconcile the open RCEP source-mapping and Runner UI work with this document; do not duplicate their changes.
3. Complete UEC-00 source/test/API crosswalk, including the exact Scheduler implementation path and lifecycle-wide heartbeat boundaries.
4. Convert only verified gaps into scoped implementation PRs, in UEC-01 through UEC-08 dependency order.
5. Preserve the existing local worktree and uncommitted files; use a separate feature branch/worktree for implementation.
6. Do not merge or enable new execution authority without explicit approval and all DCP-CEEP gates.

---

## Appendix A — reviewed source and document references

- `docs/DCP-CEEP-PROTOCOL.md`
- `docs/DCP-MASTER-PROJECT-PLAN.md`
- `docs/DCP-MASTER-FEATURE-BACKLOG.md`
- `docs/DCP-REMAINING-WORK-INVENTORY.md`
- `docs/runner-scheduler.md`
- `docs/local-job-control-plane.md`
- `docs/local-runner-manager.md`
- `docs/DCP-RUNNER-COLLABORATION-EXECUTION-PROTOCOL.md`
- `Start-DCP-Gateway-Runner.ps1`
- `tools/local_runner_agent/__main__.py`
- `tools/local_runner_agent/pipeline.py`
- `tools/local_runner_agent/workspace.py`
- `tools/local_runner_agent/checkout.py`
- `tools/cloud_gateway/job_control.py`
- `tools/cloud_gateway/artifacts.py`


## 15. Historical current-main reconciliation — 2026-12-11 (superseded by §16)

The original source review baseline (main@249560f1b8a63c1c7f50609149898453afe43eb5, reviewed 2026-12-02) is retained as historical evidence. Current main at reconciliation is c3da7d84ec448ee23d5e72de0836a40ba06e9a4b.

Current execution-control foundation and dependencies:
- WP00-A inventory #231 is closed; the source-of-truth register must still be refreshed for each implementation slice.
- The dependency-aware read-only queue planner #267 is merged and remains the sole planning queue producer.
- Existing JobStore fencing, durable WorkerTaskStore and Work Playlist planning controls are present through merged PRs #283, #286 and #287. This document does not authorize a second queue, lease service or worker.
- The autonomous repository worker architecture was reconciled and merged through PR #325 with independent approval. The Phase 1 dry-run event processor is tracked separately under #327 / PR #335 and remains non-executing.
- The separate repository worker implementation must continue to reuse the existing Scheduler, JobStore, Runner Registry, workspace and artifact contracts described here.
- #214 remains open for UEC source/API/test traceability and dependency-order acceptance. #276 traceability-engine work must align to this coordinator rather than creating another orchestrator.
- No production execution authority, new worker daemon, public webhook endpoint, GitHub write authority, automatic approval/merge, cloud provisioning or Terminal execution is enabled by this reconciliation.

Before implementation, re-read current source and exact PR heads; this reconciliation is not proof of target-host isolation, tenant authorization, production readiness or end-to-end execution acceptance.

## 16. Current-main reconciliation — 2026-12-13

Current DCP main inspected for this reconciliation: `dbf38c3b77f6422dce0cf716f4039f1f14e59d1b`.

The historical §4.2 gap is closed in source on this main:
- `jobs.lease_generation` is persisted with an additive migration-safe column.
- `JobStore.claim` increments the generation when a job is claimed.
- Lease-bound mutations validate the current worker, unexpired lease and exact generation; a reclaimed job cannot accept a stale generation from the same worker identity.
- `JobStore.lease_guard` holds the JobStore write boundary for protected side effects. `ArtifactStore.store` checks the lease before writing and again while publishing the artifact.
- The JobStore test suite includes generation migration and generation-bound worker operations.

The DCP main SHA has four successful workflow runs at this observation. This is exact-SHA CI evidence, not proof of production multi-host deployment or all external Runner profiles.

The read-only Repository Assurance Bridge v1 is specified separately in `docs/architecture/repository-assurance-bridge-v1.md`. It consumes external GitHub Actions evidence; it does not create a Job, bypass typed Runner authorization, or replace JobStore. Flutter typed execution remains the current Runner boundary. Laravel/Pest SQLite and MySQL profiles are not claimed implemented.

This reconciliation corrects documentation drift only. It does not claim distributed production lease qualification, target-host isolation, live Laravel acceptance, or end-to-end product completion.
