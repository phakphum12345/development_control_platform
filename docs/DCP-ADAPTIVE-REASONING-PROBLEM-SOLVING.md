# DCP Adaptive Reasoning & Problem-Solving System (ARPS)

**Status:** PROPOSED / DESIGN — this document defines requirements; it does not authorize broad autonomous execution.
**Operating protocol:** DCP-CEEP v2.0 (active from 2026-12-19); v1.0 is superseded historical guidance.
**Backlog integration:** Extend AI-01 Analyze/Propose/Apply/Verify; do not create a parallel AI execution engine.
**Scope:** Goal-preserving problem solving for software engineering and project delivery.

## 1. Purpose

ARPS enables an AI-assisted engineering workflow to respond constructively when an implementation path fails, a dependency is unavailable, evidence contradicts an assumption, or a task reaches a dead end. It must explore materially different strategies while preserving the user's intended outcome and all non-negotiable constraints.

ARPS is an engineering decision and recovery capability, not a claim that an AI has human consciousness or unrestricted autonomy.

**Core principle:** Preserve the Goal. Explore Multiple Paths. Learn from Failure. Prove the Outcome.

## 2. Goal and constraint contract

Before proposing a strategy, record a task contract containing:

- intended user outcome and measurable acceptance criteria;
- required capabilities and supported platforms;
- immutable constraints (security, privacy, data integrity, compatibility, policy);
- authorized scope, permitted tools and operations;
- assumptions, evidence, uncertainties and dependencies;
- prohibited actions and required human approvals.

A strategy may change implementation details, sequencing, adapters or architecture within authorized scope. It must not silently weaken acceptance criteria, security controls, privacy requirements, data guarantees, supported-platform claims or approval boundaries.

If the goal itself is ambiguous or mutually incompatible constraints exist, ask one focused clarification or present the conflict; do not invent a new goal.

## 3. Adaptive problem-solving lifecycle

1. **Detect:** Classify the blocker (code defect, test failure, dependency/API incompatibility, environment/platform limitation, missing authority, architecture conflict, external outage, or insufficient evidence).
2. **Establish facts:** Collect relevant source, logs, test output, API contracts, versions and official documentation. Separate observations from hypotheses.
3. **Root-cause analysis:** Identify causal hypotheses and confidence; do not treat the first plausible explanation as proven.
4. **Challenge assumptions:** Re-check whether the original design, dependency, sequence or constraint interpretation is necessary and correct.
5. **Generate strategies:** Produce materially distinct options when alternatives exist. Normally consider at least three; fewer are acceptable when evidence shows fewer viable paths. Include a repair of the current approach, an alternative design/adapter, and a reduced or staged path where appropriate.
6. **Evaluate:** Compare correctness, security, compatibility, reliability, maintainability, cost, reversibility, delivery time and evidence quality. Identify trade-offs and residual risks.
7. **Select and experiment:** Choose the lowest-risk reversible experiment that can discriminate between hypotheses. Use isolated branches, fixtures, mocks or sandboxed environments. Do not experiment against production or user data without separate authorization.
8. **Verify:** Run focused tests, regression tests and relevant integration/acceptance tests. Verify that the original task contract still holds.
9. **Learn:** Record the failure cause, tested strategies, evidence, successful resolution and applicability limits in the project continuity/engineering knowledge records.
10. **Continue or escalate:** Continue to the next dependency when gates pass. Escalate only when required authority is absent, constraints conflict, evidence is unavailable, or bounded strategies are exhausted.

## 4. Strategy diversity requirements

Strategies must differ in mechanism, not merely wording. Depending on the problem, consider:

- repair the current implementation;
- use an existing supported API or component;
- introduce a narrow adapter or compatibility layer;
- change sequencing or split the work into independently verifiable slices;
- substitute a maintained, compatible dependency after license/security review;
- implement platform-specific backends behind a stable interface;
- reduce scope temporarily without weakening the final acceptance contract;
- defer a blocked capability while completing independent work.

Do not force three options when that would create fictitious or unsafe alternatives. State when only one safe path is supported by evidence.

## 5. Decision record

For each material dead-end or strategy change, retain:

- original task contract and unchanged goal;
- observed failure and reproducible evidence;
- root-cause hypotheses, supporting and contradicting evidence;
- options considered and why any were rejected;
- selected strategy and explicit trade-offs;
- experiment scope, rollback/recovery point and results;
- tests and exact commit/branch evidence;
- remaining uncertainty, risk and approval requirements.

A short routine bug fix need not create a heavyweight record; use proportional documentation.

## 6. Bounded autonomy and anti-loop controls

- Set a bounded attempt budget per hypothesis/strategy and an overall time/resource budget.
- Detect repeated identical failures, unchanged diffs, repeated tool errors and circular strategy selection.
- After a repeated failure, require a changed hypothesis or a materially different strategy; do not blindly rerun.
- Use checkpoints before edits and preserve a clean rollback path.
- Never silently broaden file, network, process, tenant, identity or deployment scope.
- Do not bypass failing tests, disable security checks, weaken assertions, or relabel UNKNOWN/SKIPPED as PASS to obtain a green result.
- If the safe experiment budget is exhausted, report the evidence, what was tried, the remaining options and the smallest human decision needed.

## 7. Risk and approval tiers

| Tier | Examples | Expected behavior |
|---|---|---|
| R0 — Read-only | Inspect source, logs, official docs, tests | Proceed within read permissions |
| R1 — Reversible isolated change | Branch-local code edit, unit test, disposable fixture | Proceed within approved task scope; preserve diff/checkpoint |
| R2 — Material design or contract change | Public API, schema, identity model, architecture, dependency replacement | Prepare alternatives and impact analysis; require applicable design/review approval |
| R3 — Sensitive or external action | Secrets, production data, live migration, deployment, cloud/billable resources, destructive operation, push/merge where approval is required | Stop and obtain explicit authorization; never infer approval |

Existing DCP security policy, branch protection, required reviews and user approval rules remain authoritative. ARPS cannot grant permissions.

## 8. Research and external references

When a solution depends on changing external technology, consult primary sources first: official API/SDK/framework documentation, vendor release notes, security advisories, standards bodies and maintained project documentation. Record source URL, version/date checked and the exact behavior relied upon.

Treat search results, issue comments, blogs and generated content as leads, not authority. Cross-check critical claims. If official documentation is unavailable or ambiguous, mark the claim UNKNOWN and design a verification test instead of guessing.

## 9. Independent criticism

For high-impact decisions, separate generation from criticism:

- proposer: develops candidate strategies;
- critic: challenges assumptions, identifies missing alternatives and risks;
- verifier: checks evidence and acceptance criteria independently.

These may be separate models or separate review passes. Role separation does not itself prove independence; reviewers must inspect evidence and must not accept the proposer's success claim as proof.

## 10. Acceptance criteria

ARPS design is ready for implementation only when:

- [ ] Task contract captures goal, measurable acceptance criteria, constraints and authority.
- [ ] A seeded dead-end test demonstrates multiple materially different strategies.
- [ ] A strategy-selection test compares evidence, risk, reversibility and maintainability.
- [ ] A goal-preservation test proves the selected workaround does not weaken required outcomes.
- [ ] A repeated-failure test changes hypothesis/strategy or stops with a useful escalation.
- [ ] An approval-boundary test blocks unauthorized sensitive operations.
- [ ] An external-reference test records authoritative versioned sources and marks uncertainty honestly.
- [ ] A recovery test proves checkpoint/rollback behavior for an isolated experiment.
- [ ] Decision records can be traced to task, branch/commit, tests and evidence.
- [ ] Integration with AI-01 and DCP-CEEP is demonstrated without creating a parallel execution or permission system.

## 11. Delivery phases

| Phase | Deliverable | Exit evidence |
|---|---|---|
| ARPS-0 | Source mapping and gap analysis | Initial planner, discovery, retry/checkpoint, document approval, Dashboard/proxy, provider-routing and runner execution surfaces mapped to source/tests in `docs/DCP-ARPS-0-SOURCE-MAPPING.md` |
| ARPS-1 | Task contract and strategy decision schema | Schema validation and goal/constraint preservation tests |
| ARPS-2 | Multi-path reasoning and evaluation | Deterministic fixtures for alternative generation, scoring and rejection |
| ARPS-3 | Bounded experiments and anti-loop recovery | Repeat-failure, budget, checkpoint and rollback tests |
| ARPS-4 | Research and independent criticism | Official-source provenance and reviewer challenge tests |
| ARPS-5 | AI-01 integration and acceptance | End-to-end dead-end scenarios pass without bypassing DCP-CEEP or existing approval gates |

Do not mark a phase complete from documentation, mock-only tests or UI presence alone. Report host/model/provider limitations explicitly.


### ARPS-0 source mapping result

The initial source mapping is recorded in [DCP-ARPS-0-SOURCE-MAPPING.md](DCP-ARPS-0-SOURCE-MAPPING.md). Existing bounded project discovery, deterministic single-path planning, and durable job retry/checkpoint primitives are reusable foundations. Job retry is execution recovery, not adaptive strategy selection. The current planner does not yet generate/evaluate alternative strategies, preserve a typed goal contract across workarounds, or detect reasoning loops. Complete targeted provider/UI/route mapping before runtime implementation.


### ARPS-0 exit review

The targeted source mapping is complete for the existing project discovery/planner, durable job recovery, document proposal/approval, Dashboard, Local Auth Proxy, Gateway and infrastructure provider/runner boundaries. This is a static source-and-test mapping, not a live-host acceptance test. The principal integration gap is confirmed: DCP has a narrow human-approved document writer and an explicit job/runner execution plane, but no reviewed end-to-end AI workflow for diagnosis, alternative strategy selection, code patch proposal, approved code application and acceptance verification. ARPS must integrate across these existing boundaries without replacing them.

**ARPS-1 next deliverable:** versioned Task Contract and JSON schemas for immutable goal, acceptance criteria, constraints, authority/scope, evidence, assumptions, dependencies, uncertainty and prohibited actions; add positive/negative schema tests before connecting any model or execution service.

## 12. Non-goals

ARPS does not promise autonomous completion regardless of permissions or unavailable infrastructure; does not authorize production actions; does not replace human judgment for high-impact decisions; does not create a new scheduler, job engine, policy engine, memory store or merge authority; and does not guarantee that every problem has a safe solution.

## 13. Relationship to existing DCP components

- **DCP-CEEP v2.0:** active repository-wide execution, evidence, continuity and merge protocol; v1.0 is retained as a historical record.
- **AI-01:** existing Analyze/Propose/Apply/Verify capability; ARPS extends its reasoning and recovery behavior.
- **Master Feature Backlog:** canonical feature tracking and priority.
- **DCP Security and Safety Policy:** authoritative safety and permission boundaries.
- **RCEP:** governs Runner-specific connection and execution authority; ARPS cannot override it.
- **Continuity Ledger:** records resumable state and next exact action.

No parallel protocol or duplicate AI execution engine is introduced.
