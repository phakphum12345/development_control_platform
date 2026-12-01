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
