# ARPS-5 — Research provenance and independent criticism

Status: implementation candidate on a feature branch. This document specifies the contract and validation boundary; it does not assert that source publishers, live pages, or critic identities are cryptographically authenticated by these validators.

## 1. Reuse existing ARPS foundations

ARPS-1 through ARPS-4 remain canonical:
- Task intent, acceptance criteria, immutable constraints, authority and evidence: `schemas/arps-task-contract.schema.json` and `tools/arps/task_contract.py`.
- Diagnosis and strategy claims: `schemas/arps-strategy-proposal.schema.json` and `tools/arps/strategy_proposal.py`.
- Advisory strategy evaluation: `schemas/arps-strategy-evaluation.schema.json` and `tools/arps/strategy_evaluation.py`.
- Bounded experiment proposal/outcome validation: `schemas/arps-experiment.schema.json` and `tools/arps/experiment.py`.

ARPS-5 extends source-backed evidence. It does not replace the Task Contract or introduce a new search client, crawler, model router, scheduler, evidence database, approval authority or executor.

## 2. Research evidence bundle

`schemas/arps-research-evidence.schema.json` defines a strict versioned bundle bound to:
- immutable `task_id` and canonical Task Contract SHA-256;
- canonical Strategy Proposal SHA-256;
- record time and a bounded collection of source records.

Each source binds to an existing Task Contract evidence ID and its source URI. It adds:
- publisher label and asserted authority class (`official_primary`, `standards_body`, `vendor_official`, `peer_reviewed`, `secondary_reporting`, `community_discussion`, `repository_source`, or `local_artifact`);
- title, publication date and/or source version/content digest, language;
- retrieval time and explicit freshness-check time;
- freshness result (`current`, `stale`, `superseded`, `conflicting`, `inaccessible`, `unknown`);
- claim-to-source mapping with relationship (`supports`, `contradicts`, `context_only`, `uncertain`) and limitations;
- trust boundary fixed to `untrusted_data`.

The validator checks structural provenance and exact contract/proposal/source bindings. It makes no network request and cannot establish that the publisher label or authority class is true. The adapter or human research process that records those fields must retain its own retrieval evidence. Publisher authority must be judged for the particular claim; a vendor document may be authoritative for that vendor's API but not for an independent security or legal conclusion.

A non-current source cannot assert a current `supports` relationship. Stale, superseded, conflicting, inaccessible or unknown evidence remains visible as non-current; callers must keep materially affected conclusions UNKNOWN/BLOCKED rather than promote them to PASS. Both a source version and a content digest may be supplied together.

## 3. Independent critique record

`schemas/arps-independent-critique.schema.json` defines a critic record bound to:
- Task Contract digest;
- Strategy Proposal digest;
- Research Evidence Bundle digest;
- proposer, evaluator and critic actor IDs;
- typed challenges with target, category, severity, evidence references and resolution;
- explicit unresolved/deferred dissent.

The validator requires the critic ID to differ from both proposer and evaluator. Every challenge target/evidence reference must exist in the supplied immutable input snapshot. Every unresolved/deferred challenge must appear exactly once in the dissent list. A `no_blocking_findings` status cannot hide unresolved dissent, and a `blocked` status requires unresolved high/critical evidence.

Actor separation is an input invariant, not identity authentication. Persisted or user-facing records must obtain actor IDs from the canonical authenticated identity path (#232/#234), not from caller-controlled text. Where an independent model is used, its distinct identity and provider/run provenance must be supplied by the already-approved Research OS integration; ARPS-5 does not provision credentials or select a model.

The schema fixes `approval_granted=false` and `execution_authorized=false`. A positive critique is not approval. A critique does not authorize a patch, command, job, merge or deployment.

## 4. Threat boundaries and tests

The validators treat retrieved source text as untrusted data, including strings that resemble instructions. They:
- reject unknown fields and malformed IDs, dates, URIs and SHA-256 values;
- bind bundle/critique to exact task, proposal and evidence digests;
- reject fabricated or changed source URI/digest bindings and unknown evidence/claim IDs;
- preserve stale/non-current source status without allowing it to assert current support;
- reject critic self-review and proposer/evaluator identity reuse;
- preserve every unresolved challenge and prevent positive status from suppressing dissent;
- cannot grant approval or execution authority.

The tests use synthetic sources and identities. They validate contracts, not live-web freshness, official-source authenticity, actual model independence, the quality of a human critique, or a two-tenant authenticated persistence API. Those remain downstream integration gates.

## 5. Dependency and delivery boundaries

- Research evidence metadata can be validated without persisting it. Persistence and access must use #232/#234 canonical identity, tenant ownership, route authorization and audit.
- Dependency/security source assertions must align with #244 supply-chain and provenance policy.
- The scoped approval/apply adapter remains #491. ARPS-5 cannot turn an advisory score or critique into permission.
- Full Analyze → Propose → Critique → Approve → Apply → Verify lifecycle and seeded dead-end journeys remain #504.
- No source crawler, arbitrary URL fetch, direct shell, generic source-write endpoint, second job scheduler, parallel provider router or merge authority is added.

## 6. Acceptance evidence required beyond this contract PR

A future integration must prove:
1. exact source retrieval/version and freshness evidence for each claim;
2. official/primary-source appropriateness for the claim type and visible contradictory sources;
3. critic identity from canonical authentication, distinct from proposer/evaluator;
4. tenant isolation, revocation and audit for any persisted critique;
5. high-risk dissent blocks the next state transition until explicitly dispositioned by an authorized reviewer;
6. proposal changes invalidate source/critique digests;
7. no job/Runner/provider/host side effect occurs without the separate scoped approval path.

This contract PR is not production acceptance or authorization to connect external accounts.
