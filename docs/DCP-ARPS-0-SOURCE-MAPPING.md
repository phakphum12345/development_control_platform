# DCP ARPS-0 Source Mapping

**Status:** ARPS-0 source inspection completed for the files listed below; full repository-wide AI integration audit remains IN_PROGRESS.
**Canonical source baseline:** `main` at `249560f1b8a63c1c7f50609149898453afe43eb5`.
**Design branch:** `docs/apdcs-arps-adaptive-reasoning-design`.
**Purpose:** Identify reusable implementation and test foundations before ARPS runtime changes. This is a source map, not an implementation or acceptance claim.

## 1. Executive finding

DCP already contains useful foundations for safe project discovery, deterministic task planning, durable job retries, checkpoints, idempotency and audit events. These must be reused.

The most important gap is that the current architecture planner is a deterministic keyword classifier that emits one fixed five-step plan. It does not yet implement root-cause reasoning, materially different strategy generation, strategy comparison, goal/constraint preservation across a workaround, bounded experiments, reasoning anti-loop detection, or engineering lessons.

The existing Job Control retry/checkpoint mechanism is for safe job lifecycle recovery after lease expiry. It is not an adaptive reasoning engine and must not be repurposed as one. ARPS should sit above the existing job lifecycle and use it for approved execution only.

## 2. Source-to-capability map

| Capability | Existing source | Existing tests | Finding |
|---|---|---|---|
| Bounded read-only project discovery | `tools/project_intelligence.py` | `tests/test_project_intelligence.py` | Reusable. Scans bounded workspace/manifests, avoids symlink traversal, ignores secret/private paths, never executes project code. Inventory truncation is UNKNOWN rather than PASS. |
| Task classification and implementation plan | `tools/architecture_planner.py` | `tests/test_architecture_planner.py` | Partial foundation only. Keyword matching selects topics; emits one fixed five-step plan. No alternative strategies or evaluation. |
| CLI integration | `tools/dcp_project_intelligence.py` | CLI behavior is not covered by the planner unit test file reviewed | Invokes discovery then planner when task supplied. No strategy state or decision record lifecycle. |
| Durable job attempts and retry | `tools/cloud_gateway/job_control.py` | `tests/test_cloud_gateway_job_control.py` | Reusable for bounded execution retries, lease fencing and retry delay. It handles execution lifecycle, not reasoning-path selection. |
| Checkpoint integrity and safe resume | `tools/cloud_gateway/job_control.py` | `tests/test_cloud_gateway_job_control.py` | Reusable. Checkpoints are bounded, versioned, digest-checked and lease-bound; unsafe/missing/tampered checkpoints remain UNKNOWN rather than replayed. |
| Public repository reconnaissance | `tools/cloud_gateway/recon_api.py` | `tests/test_recon_api.py` | Narrow fixed-source public GitHub metadata adapter; not a general documentation research/provenance subsystem. |
| Read-only local file inspect/diff/copy preview | `tools/mcp_engine/engine.py` | `tests/test_native_mcp_engine.py` | Reusable as constrained inspection primitives; copy apply is explicit and does not provide autonomous reasoning. |
| Proposal → explicit approval → scoped apply | `tools/document_workflow/gateway.py`, `tools/document_workflow/writer.py` | `tests/test_document_workflow_gateway.py`, `tests/test_document_workflow_writer.py` | Reusable governance pattern: immutable proposal digest, scoped grant, approval, idempotency and read-back. This is a document writer, not a general code patch engine. |
| Runner profile generation | `tools/universal_runner_factory.py` | `tests/test_project_intelligence.py` | Deterministic profile proposal from detected evidence; not a strategy generator or permission grant. |
| Feature/backlog authority | `docs/DCP-MASTER-FEATURE-BACKLOG.md`, AI-01 | Documentation | AI-01 is already the correct integration home; do not add a parallel AI execution feature or scheduler. |
| Safety and authority | `docs/DCP-SECURITY-AND-SAFETY-POLICY.md`, DCP-CEEP | Documentation | Existing safety/approval and merge gates remain authoritative. |

## 3. Confirmed implementation details

### 3.1 Project discovery

At source SHA `ede60838d77f54a6dfbb2661904cc3e9895dd459`, `discover_project`:
- inspects project structure and common manifests without importing or executing project code;
- does not follow symlinks;
- bounds file count and manifest size;
- excludes common credential, private-key, database and secret paths;
- reports framework/toolchain evidence from static manifests;
- explicitly reports `toolchain_readiness=NOT_CHECKED` and `execution_performed=false`.

ARPS should consume this as evidence with stated limits, not treat inferred stack/framework as proof of installed toolchain readiness.

### 3.2 Current planner limitation

At source SHA `a54dbb0e0234961742da9e41816e2629fd6a6c2c`, `plan_implementation`:
- validates schema version, task length, inventory, runner profile and list shapes;
- classifies task topics using keyword substring matching;
- emits a single fixed sequence: inspect → design → implement → verify → handoff;
- appends topic-specific actions;
- returns assumptions and approval boundaries.

It does not currently:
- create a task contract with immutable goal, acceptance criteria and constraints;
- distinguish observed facts from hypotheses;
- identify or rank root-cause hypotheses;
- generate materially different implementation strategies;
- compare options on evidence, risk, reversibility, cost or maintainability;
- run bounded experiments or record their results;
- detect reasoning loops or repeated failed strategies;
- verify that a workaround preserves the original acceptance contract;
- retain reusable engineering lessons.

The current tests assert task-specific topic classification, a review gate and invalid-task rejection. They do not test multi-path strategy generation, goal preservation, anti-loop behavior or dead-end recovery.

### 3.3 Job retry and checkpoints are not reasoning retries

At source SHA `c89f0e233ab62586f7846523290218310502e3dd`, Job Control contains:
- bounded `attempt_count` / `max_attempts`;
- deterministic bounded retry delay with jitter;
- lease expiry recovery;
- checkpoint sequence and SHA-256 integrity;
- safe-to-resume gating;
- UNKNOWN outcome when a safe checkpoint is absent or invalid.

Tests at `tests/test_cloud_gateway_job_control.py` cover bounded attempts, checkpoint monotonicity/idempotency, lease binding, tampering and malformed/oversized checkpoints.

ARPS must not conflate “retry the same job after safe checkpoint” with “choose a different reasoning strategy.” A reasoning strategy change needs its own decision record and experiment identity, while execution remains a typed, approved job.

### 3.4 Recon and research boundary

The reviewed Recon adapter is intentionally restricted to fixed public repository endpoints and allowlisted config names. It does not provide general web research, official-document version tracking, citation provenance or conflicting-source reconciliation. ARPS research integration should reuse approved web/research capabilities where available and store source URL, publisher, version/date checked, claim supported and confidence. Do not expand the Recon endpoint into arbitrary URL fetching.

## 3.5 Existing target design and explicit non-implementation

At source SHA `a591f31adb55742694980ce435839464920c4c07`, `docs/self-learning-runner-platform.md` describes the intended project intelligence, architecture planner, runner factory, tool/adapter factory, workflow orchestrator, self-development pipeline and learning/evidence architecture. It explicitly states that the initial slice does not implement an LLM-based design engine, automatic patch generation, durable learning storage, or live provider acceptance. This confirms that ARPS is a missing implementation capability, not a reason to create a second platform.

At source SHA `18fedf37cb0399189015acea55648c7570787fcb`, `docs/DCP-MASTER-PROJECT-PLAN.md` defines assisted development as Analyze → Propose → user-approved Apply → Verify, with a diff and audit record for every edit. ARPS must fit this lifecycle.

The existing Document Workflow provides a useful approval pattern: proposal content is immutable/digest-bound, a scoped grant is checked server-side, approval is explicit, writes are idempotent and read-back verified. Reuse its governance principles, but do not misuse the Markdown/TXT writer as a code patch engine.

## 3.6 Dashboard, authenticated proxy and provider integration

Current source baseline was rechecked against `main` at `249560f1b8a63c1c7f50609149898453afe43eb5`.

| Surface | Source | Tests / contract | Finding |
|---|---|---|---|
| Dashboard navigation and assisted-development UI | `dashboard/index.html` | `tests/test_dashboard_contract.py`, `tests/test_dashboard_document_lifecycle_contract.py` | Dashboard includes repository/project inspection, build jobs, evidence/gates, and Document Generator. No end-to-end AI Analyze → multi-strategy Propose → code Apply → Verify workflow is present in the reviewed UI. Overview explicitly says write/modify is unavailable; Document Generator is a separate, narrowly scoped document workflow. |
| Owner-approved document proposal UI | `dashboard/index.html` (Document Generator section and `docWorkflow*` handlers) | `tests/test_dashboard_document_lifecycle_contract.py`, `tests/browser_smoke.mjs` | Reusable UX/governance example: grant scope, create proposal bound to target/content SHA-256, exact-content checkbox, approve, read-back and lost-response reconciliation without blind retry. This writes Markdown/text documents only, not arbitrary source-code patches. |
| Local Auth Proxy | `tools/local_auth_proxy.py` | `tests/test_local_auth_proxy_project_routes.py`, `docs/local-auth-proxy-dashboard-routes.md` | Browser uses same-origin authenticated allowlisted routes, CSRF and session checks; Gateway credentials remain server-side. The Document Workflow routes are specifically proxied; do not add a general-purpose Gateway tunnel for ARPS. |
| Gateway Document Workflow API | `tools/cloud_gateway/server.py`, `tools/document_workflow/gateway.py` | `tests/test_document_workflow_gateway.py`, `tests/test_document_workflow_writer.py` | Gateway repeats authenticated Owner authorization; persisted scope grant and proposal are checked server-side. The existing writer is intentionally restricted to .md/.txt. |
| Provider selection/routing | `tools/cloud_gateway/provider_router.py`, `tools/cloud_gateway/service.py` | `tests/test_cloud_gateway_provider_router.py`, `tests/test_cloud_gateway_provider_budget.py`, `tests/test_cloud_gateway_azure_provider_runtime.py` | Provider Router routes approved OS profiles to configured providers, checks readiness, namespaces IDs and preserves routing across restart. This is infrastructure lifecycle routing, not AI model/provider selection. ARPS must not take over Research OS Friend model selection or create another runner/provider router. |
| Job/runner execution boundary | `tools/cloud_gateway/job_control.py`, `tools/local_runner_agent/pipeline.py`, `tools/local_runner_agent/execution.py`, `tools/runner_agent/agent.py` | `tests/test_cloud_gateway_job_control.py`, `tests/test_runner_agent.py`, runner E2E tests | Execution is an explicit typed job through registered/trusted runners; terminal path has a narrow read-only grant. ARPS may propose work but must delegate only after existing authorization and scoped approval. |

### Dashboard-to-backend finding

The existing Document Generator proves that DCP has a working pattern for a human-reviewed, digest-bound document write. It does **not** prove that AI can modify application source code, create patches, run arbitrary commands, or autonomously recover a failed implementation. The AI-assisted engineering lifecycle described in the master project plan remains a target integration contract, not a completed user-facing capability.

The current dashboard's Document Generator must not be expanded into an implicit code editor. ARPS code changes need a separate typed proposal/patch contract, exact source baseline, file/path scope, diff, test plan, explicit approval, execution evidence, rollback strategy and post-apply verification. All commands remain governed by the existing Runner and Job Control plane.

### Provider separation

The infrastructure `ProviderRouter` selects execution infrastructure from an approved OS profile. It is not the AI provider/model router. ARPS should consume model output through the already-authorized AI integration boundary and remain agnostic to which model Research OS Friend selected. No new provider-selection UI or secret handling is in ARPS scope.

## 4. ARPS implementation gaps

| Gap ID | Missing capability | Proposed ARPS component | Required verification |
|---|---|---|---|
| ARPS-G01 | Goal/constraint/acceptance task contract | Task Contract model | Reject missing goal/criteria; prove immutable constraints survive strategy changes |
| ARPS-G02 | Facts vs hypotheses and root-cause record | Diagnosis model | Fixtures with misleading symptoms and contradictory evidence |
| ARPS-G03 | Materially different candidate strategies | Strategy generator | At least two distinct viable paths when available; no fabricated alternatives |
| ARPS-G04 | Evidence/risk/trade-off comparison | Strategy evaluator | Deterministic scoring/rationale; reject unsafe or unsupported candidate |
| ARPS-G05 | Bounded reversible experiment | Experiment controller | Attempt/time/resource limits, checkpoint and rollback evidence |
| ARPS-G06 | Reasoning anti-loop behavior | Loop detector | Same failure does not trigger identical blind retry; new hypothesis or escalation |
| ARPS-G07 | Goal-preservation verification | Contract verifier | Workaround cannot silently weaken acceptance/security/platform constraints |
| ARPS-G08 | Decision and lessons provenance | Decision record / lessons | Trace task → evidence → strategy → experiment → commit → tests |
| ARPS-G09 | Authoritative external documentation | Research provenance adapter | Primary-source URL/version/date and uncertainty handling |
| ARPS-G10 | Independent criticism | Reviewer pass/interface | Reviewer challenges assumptions and checks evidence independently |
| ARPS-G11 | DCP AI-01 integration | Existing AI lifecycle integration | No parallel scheduler, permission engine, job system or merge authority |

## 5. Recommended implementation sequence

1. **ARPS-1 — Task Contract and schemas:** define typed, versioned models for goal, acceptance criteria, immutable constraints, authority, evidence, assumptions and prohibited actions.
2. **ARPS-2 — Diagnosis and Strategy Proposal:** add root-cause hypotheses and candidate strategies. Keep generation separate from evaluation.
3. **ARPS-3 — Evaluation and Goal Preservation:** evaluate alternatives; reject candidates that violate constraints or weaken acceptance criteria.
4. **ARPS-4 — Bounded Experiment and Anti-loop:** orchestrate only reversible, scoped experiments; link execution to existing Job Control; detect repeated failures and require a materially changed hypothesis/strategy.
5. **ARPS-5 — Research provenance and independent criticism:** add source provenance and reviewer challenge records.
6. **ARPS-6 — AI-01 integration and E2E acceptance:** integrate into the existing Analyze/Propose/Apply/Verify path and test seeded dead ends end-to-end.

## 6. Required seeded dead-end scenarios

- Existing API contract is incompatible with a supported platform: propose repair, adapter or platform-specific backend; preserve the same acceptance criteria.
- First implementation fails the same regression twice: do not rerun unchanged; update diagnosis or escalate.
- Dependency is unavailable or deprecated: compare supported alternatives and document compatibility/license/security evidence.
- Tests pass but the required user workflow fails: treat acceptance as FAIL and diagnose integration gap.
- A candidate workaround requires disabling authorization, isolation or required checks: reject it.
- A task requires a secret, production mutation, live migration, deployment or billable cloud resource: stop at the approval boundary.
- Evidence conflicts or official documentation is ambiguous: mark uncertainty and propose a discriminating safe test.

## 7. Audit limitations and next action

This mapping reviewed the exact source files and tests listed above on main SHA `249560f1b8a63c1c7f50609149898453afe43eb5`. It is not a complete repository-wide search of every AI/provider integration, dashboard surface, plugin or external connector. Before ARPS runtime implementation, complete targeted route/UI/provider mapping and inspect current PRs affecting these same source paths.

No runtime code was changed in ARPS-0. No tests are claimed as newly executed by this source-mapping pass. The next authorized engineering slice is ARPS-1 schema and contract tests on a feature branch, after the mapping review.


## 8. HISTORICAL — ARPS-2 implementation checkpoint (2026-12-18; superseded by section 9)

**Historical note:** The statements in this section were accurate only at the 2026-12-18 checkpoint. PRs #207, #208 and #209 are now merged; ARPS-1 through ARPS-4 are complete on main. Section 9 is the authoritative current-main status.

**Historical main baseline:** `cf8a314b9fc41d7353d4ba67d5efe774733d1b99` (includes WSP-01C design/index PR #190).

ARPS-1 Task Contract is now present on current main:
- `schemas/arps-task-contract.schema.json`
- `tools/arps/task_contract.py`
- `tests/test_arps_task_contract.py`

ARPS-2 is being added as a separate proposal-only layer:
- `schemas/arps-strategy-proposal.schema.json`
- `tools/arps/strategy_proposal.py`
- `tests/test_arps_strategy_proposal.py`

The validator binds each proposal to the exact task ID and canonical SHA-256 digest of the complete Task Contract, validates evidence references, requires every required acceptance criterion to remain covered, and requires every immutable constraint to be preserved. A proposal cannot be silently revalidated against a changed goal, source identity, evidence set or constraint set while reusing the same task ID. Candidate strategies must have distinct approach types when multiple strategies are proposed. The module validates proposals only; it does not rank, approve, execute, or grant authority.

PR #207 was reconciled onto current main on 2026-12-18 without force-push. The branch was updated with a merge commit whose tree preserves current main and only the three ARPS-2 files not already present. Stale workflow, dashboard and worker-document copies from the old stacked base were intentionally discarded in favor of current main. The PR now targets main directly; exact-head CI and a fresh review are pending.

Remaining ARPS-2/ARPS program gates are unchanged: ARPS-3 evidence-based evaluation, ARPS-4 bounded experiment/anti-loop safeguards, ARPS-5 research provenance and independent criticism, and ARPS-6 AI-01 integration. Integration with tenant authorization, Runner authority and project import/build/test remains governed by #234, #239 and #241. No autonomous execution, approval, merge, deployment, secret access or policy override is enabled.


## 9. Current-main reconciliation — 2026-12-19

**Verified source baseline:** `main@501693dbea995ef22628609585f291cd656a2d79`. Sections 1–7 above remain useful historical source/design context but were written against `main@249560f1b8a63c1c7f50609149898453afe43eb5`; the status in this section supersedes earlier "next action" and "remaining ARPS-1–4" statements.

### 9.1 Candidate PR disposition and exact merge evidence

| PR | Capability delivered | Merge commit | Merged on | Exact original PR-head CI | Review disposition |
|---|---|---|---|---|---|
| #205 | ARPS design and source map | `cfa34998924027227af811e693ea84b37fe70075` | 2026-12-05 | 3/3 required workflows SUCCESS | Independent APPROVED; 0 unresolved threads |
| #206 | ARPS-1 Task Contract schema and validator | `8838becb03666e848403af41566c656984cdfcfa` | 2026-12-14 | 5/5 required workflows SUCCESS | Independent APPROVED review observed; 0 unresolved threads |
| #207 | ARPS-2 diagnosis and strategy proposals | `86933315cfe7c0cd54304cfed5e186fd274cae67` | 2026-12-18 | 5/5 required workflows SUCCESS | Independent APPROVED reviews observed; 0 unresolved threads |
| #208 | ARPS-3 evidence-based strategy evaluation | `9de84dec858a23791bde57a404e4ecf937c51dba` | 2026-12-18 | 5/5 required workflows SUCCESS | Independent APPROVED reviews observed; 0 unresolved threads |
| #209 | ARPS-4 bounded experiment records and anti-loop validation | `5037e573c6431d23b18c93ba08bb7b82f43a0c30` | 2026-12-18 | 5/5 required workflows SUCCESS | Independent APPROVED reviews observed; 0 unresolved threads |

The CI observations above were retrieved from the exact original PR head SHAs, not inferred from the current main branch. They prove those changes passed the listed repository gates at merge time; they do not prove the end-to-end ARPS user workflow or target-host execution.

### 9.2 Current source and test inventory

| Layer | Current-main source | Tests | Accepted capability and boundary |
|---|---|---|---|
| ARPS-1 Task Contract | `schemas/arps-task-contract.schema.json`; `tools/arps/task_contract.py` | `tests/test_arps_task_contract.py` | Versioned, closed task intent/constraint/authority/evidence contract. Validation records authority but does not grant it. |
| ARPS-2 Diagnosis and proposal | `schemas/arps-strategy-proposal.schema.json`; `tools/arps/strategy_proposal.py` | `tests/test_arps_strategy_proposal.py` | Task-digest-bound diagnosis and candidate strategies; evidence references and preservation of acceptance criteria/immutable constraints. It does not rank, approve or execute. |
| ARPS-3 Evaluation | `schemas/arps-strategy-evaluation.schema.json`; `tools/arps/strategy_evaluation.py` | `tests/test_arps_strategy_evaluation.py` | Deterministic advisory comparison and evidence-coverage validation. Scores are assessor judgments; evaluation is not objective truth or approval. |
| ARPS-4 Experiments | `schemas/arps-experiment.schema.json`; `tools/arps/experiment.py` | `tests/test_arps_experiment.py` | Bounded experiment proposal/outcome validation, canonical fingerprints, attempt/time/cost budget, isolation, history/scope and retry/anti-loop rules. It records/validates plans and outcomes; it does not run commands or write files. |

### 9.3 Completed versus still missing

- **COMPLETE on main:** ARPS-1 task contract (#206), ARPS-2 diagnosis/strategy proposal (#207), ARPS-3 evidence-linked evaluation (#208), and ARPS-4 bounded experiment/anti-loop validation (#209). Do not recreate their schemas, validators, planners or schedulers in new PRs.
- **NOT IMPLEMENTED / NOT ACCEPTED:** authoritative research-source provenance, freshness/conflict/supersession handling, a separately identified independent critic, and preservation of unresolved dissent. Tracked by #503.
- **NOT IMPLEMENTED / NOT ACCEPTED:** proposal-digest-bound scoped approval and an apply adapter through existing identity/Gateway/Job/Runner authority. Tracked by #491; blocked on #232–#234/#236/#239/#241 and #503 as applicable.
- **NOT IMPLEMENTED / NOT ACCEPTED:** user-facing AI-01 orchestration from Analyze → Propose → approved Apply → Verify, durable end-to-end state/evidence, recovery and seeded dead-end acceptance. Tracked by #504 and downstream of #444/#445 and existing control-plane gates.

### 9.4 Architecture and authority guardrails

- ARPS is an advisory reasoning layer over DCP's existing AI-01 and job lifecycle. It does not create a parallel scheduler, queue, Runner registry, job executor, model-provider router, permission system or merge authority.
- The existing Job Control retry/checkpoint lifecycle is execution recovery; ARPS experiment history/anti-loop state is reasoning-path validation. These are distinct records and must not be conflated.
- Proposal and evaluation outputs, tool results, external pages and repository content are untrusted data. They cannot change the original goal, acceptance criteria, immutable constraints, capability set or authority.
- Any approved work must use existing Gateway and Runner capability checks, tenant ownership, leases, artifact provenance, audit and cancellation/recovery paths. No arbitrary shell or generic source-write API is authorized.
- No autonomous merge/deploy, secret access, production migration, provider mutation, cloud spend or host operation is enabled by this source map.

### 9.5 Work-item disposition

- #488 tracks this current-main reconciliation and source-map correction.
- #489 and #490 were identified as duplicate implementation work already delivered by #207/#208 and #209, respectively, and were closed as complete after exact-head CI/review evidence was checked.
- #503 is ARPS-5 research provenance and independent criticism.
- #491 is ARPS-6 scoped approval/apply adapter.
- #504 is ARPS-7 AI-01 end-to-end integration and goal-preservation acceptance.

This section is a source/status reconciliation. It does not claim ARPS production readiness or end-to-end execution acceptance.
