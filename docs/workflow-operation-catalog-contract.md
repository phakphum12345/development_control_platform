# FLOW-02 — Server-owned workflow operation catalog

**Baseline:** `main@f519deb4fe1b80b9a80f540fe7a672520f208963` (FLOW-01 schema/validator merged in PR #482).  
**Status:** static catalog contract and validator candidate; no operations are currently enabled for workflow execution.

## 1. Relationship to FLOW-01

FLOW-01 (#444 / PR #482) validates the declarative DAG shape, ports, typed artifact edges, resource limits, cancellation and retry. FLOW-02 (#445) adds the server-owned operation catalog: operation identity, handler provenance, typed port contracts, runtime eligibility, risk class, owner scope, required capabilities, approval class, audit and evidence.

The graph's `operation_id` is still an identifier, not executable text. The catalog is server-owned; a node or user cannot supply a handler, role, tenant, principal, capability, approval, credential, lease, shell or path. Catalog presence alone never enables an operation.

## 2. Current source audit

The inventory is intentionally conservative and bounded to existing handlers:
- `project.intelligence.discover`: `tools/project_intelligence.py::discover_project` exists as a read-only library/CLI operation. It is not yet an accepted tenant-bound Gateway workflow handler and the source snapshot digest binding belongs to #241/#496. Status: DISABLED.
- `runner.status.read`: Gateway GET `/api/runners` and RunnerRegistry exist. Global worker identity/tenant assignment and complete route-level ownership/capability acceptance remain open (#233/#234/#414/#506). Status: UNKNOWN and non-callable.
- `artifact.content.read`: Gateway artifact download and ArtifactStore exist. Parent-job/tenant ownership and full route-method Range/HEAD/read acceptance remain open (#233–#236/#519). Status: UNKNOWN and non-callable.
- `terminal.job.submit`: typed Terminal job route and grants exist, but built-in templates remain disabled pending isolation and target-host acceptance (#237–#240). Status: DISABLED.

No workflow operation is marked enabled. This is deliberate: route existence or a unit test is not evidence of an accepted authorization contract. Exact server handler/owner/capability mapping must pass the WSP gates before any entry can become enabled.

## 3. Contract and validation

- `schemas/workflow-operation-catalog.schema.json` is a closed Draft 2020-12 schema.
- `docs/workflow-operation-catalog.json` is the current evidence-bound candidate catalog.
- `tools/cloud_gateway/workflow_operation_catalog.py` validates the catalog, unique operation IDs, canonical digest and graph-to-catalog identity/runtime/typed port binding.
- `tests/test_cloud_gateway_workflow_operation_catalog.py` proves unknown/disabled operations cannot be bound, identity/execution fields are rejected, and an enabled entry requires server-enforced capability policy, runtime and test/review evidence.

This validator is pure. It does not authenticate a caller, resolve current tenant membership, grant capabilities, create a Job/lease, contact a provider or execute any operation. Returned capability/approval metadata is descriptive, not an authorization decision.

## 4. Enablement gate

An operation may become `enabled` only when all of the following exist on the exact tested revision:
1. existing canonical handler and immutable input/output schema references;
2. accepted owner/resource scope from #232/#233 and route authorization from #234;
3. server-owned capability IDs and approval class enforced on every invocation;
4. explicit runtime allowlist and resource budgets compatible with #239/#240/#241;
5. audit and revocation semantics, with zero-side-effect denial tests;
6. exact-SHA required CI, independent review, and post-merge verification; current tested SHA and evidence references are stored in the catalog record.

Until then, operation remains DISABLED or UNKNOWN; no default enablement occurs.

## 5. Safety boundaries

FLOW-02 does not create a parallel permission system, scheduler, queue, executor, provider router or approval service. Job creation, lease ownership, tenant identity, artifact ownership and Runner isolation remain owned by existing DCP components. Terminal and cloud mutation remain disabled. No secrets, live providers, host changes, production migrations or cloud spend are introduced.
