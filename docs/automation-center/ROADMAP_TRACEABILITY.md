# Roadmap and Requirements Traceability

## 1. Parent and related work

- Parent program: [#230](https://github.com/phakphum12345/development_control_platform/issues/230).
- Existing DCP identity, tenant, Gateway, store, job, runner, Dashboard, operations and Research OS work remains authoritative.
- VRAM product parent: [#298](https://github.com/phakphum12345/development_control_platform/issues/298); VRAM-specific work is not replaced by this roadmap.
- Existing docs-only autonomous repository worker proposal PR #275 is a related design source, not proof of an accepted implementation.
- PR #313 proposes CEEP failure remediation/web research/documentation quality gates; until merged and verified, it must not be treated as adopted main behavior.

## 2. Dependency-aware work packages

| Proposed package | Scope | Dependencies / gates |
|---|---|---|
| UAC-00 | Source inventory, route collision map, component reuse decision | #230, current-main source audit; reconcile #275/#313 and open PRs |
| UAC-01 | Product requirements, architecture, threat model and API ownership | UAC-00; #232/#234 boundaries |
| UAC-02 | Plugin manifest, registry and OpenAPI import validation | UAC-01; supply-chain policy #244 |
| UAC-03 | Account connections, OAuth and encrypted credential boundary | #232, #234, #243; approved vault and callback model |
| UAC-04 | Runtime registry and Local read-only discovery | #239/#251 and platform isolation gates #240; no runner enrollment without approval |
| UAC-05 | GitHub adapter and Actions dispatch/observation | UAC-02/UAC-03; exact GitHub App/token permissions |
| UAC-06 | Job planner and API/UI read-only preview | Existing JobStore/queue/lease; #312/#233 ownership acceptance |
| UAC-07 | Dashboard Automation Center views | #242 and #252; existing Dashboard route/permission map |
| UAC-08 | Guarded job dispatch, approval and evidence verification | UAC-03 through UAC-07; #243 audit/backup operations |
| UAC-09 | Hybrid DAG and artifact transfer | UAC-06/UAC-08; tenant-scoped ArtifactStore and provenance #244 |
| UAC-10 | Provider plugin expansion and custom OpenAPI adapters | UAC-02/UAC-03/UAC-08; provider-specific sandbox acceptance |
| UAC-11 | VRAM integration adapter | #298, #301, #302, #303, #304; #232/#234/#243/#245 |
| UAC-12 | Security, accessibility, resilience and release acceptance | All applicable packages; #246/#252 and independent review |

Do not create implementation branches for blocked packages. Reconcile current PRs and exact main before each package. Split or combine issues only when the dependency and acceptance boundaries remain clear.

## 3. Proposed sequence

```text
#230
 ├─ UAC-00 source inventory
 │   └─ UAC-01 architecture/contracts
 │       ├─ UAC-02 plugin manifest/registry/OpenAPI validation
 │       │   └─ UAC-03 provider account authorization + vault
 │       │       ├─ UAC-05 GitHub adapter
 │       │       └─ UAC-10 additional provider plugins
 │       ├─ UAC-04 runtime registry / Local read-only discovery
 │       └─ UAC-06 planner + preview (reuse scoped JobStore)
 │           ├─ UAC-07 Dashboard UI (#242/#252)
 │           ├─ UAC-08 guarded dispatch + evidence
 │           │   └─ UAC-09 Hybrid DAG + artifact transfer
 │           └─ UAC-11 VRAM client integration (#298, #302-304)
 └─ UAC-12 final security and release acceptance (#246)
```

This is a proposed textual dependency map, not a claim that GitHub native issue dependency edges have been created.

## 4. VRAM relationship

VRAM #298 remains the product parent. #299 inventory and #301 schema are closed; #302 configuration persistence, #303 read-only capability discovery and #304 pure preview remain separate open work. UAC-11 must wait for the relevant VRAM API and authorization contracts and cannot perform host memory changes.

## 5. Requirement traceability

| Requirement family | Source document | Implementation package | Minimum evidence |
|---|---|---|---|
| Runtime selector | RUNTIME_MODES.md | UAC-04/05/06/07 | runtime capability and selector tests |
| Plugin lifecycle | PLUGIN_FRAMEWORK.md | UAC-02/10 | manifest, quarantine, update tests |
| User account consent | ACCOUNT_AUTH_AND_SECRETS.md | UAC-03 | OAuth replay/scope/revoke tests |
| API security | API_CONTRACTS.md | UAC-01/03/06/08 | route and tenant negative tests |
| Job lifecycle | ORCHESTRATION_AND_CONTINUITY.md | UAC-06/08/09 | lease/idempotency/recovery tests |
| Dashboard | UI_UX_SPEC.md | UAC-07 | browser/accessibility tests |
| Security | SECURITY_THREAT_MODEL.md | all packages | threat-control evidence |
| VRAM integration | VRAM_INTEGRATION.md | UAC-11 | contract and no-host-side-effect tests |
| Provider correctness | PROVIDER_REFERENCE.md | UAC-05/10 | current official API contract evidence |
| Release | TEST_ACCEPTANCE.md | UAC-12 | exact-SHA CI, review and post-merge evidence |

## 6. Open decisions

1. Which existing DCP job/scheduler interfaces are accepted for reuse after current-main inspection?
2. Which secret vault boundary is already available and approved for user OAuth credentials?
3. Which Local Agent isolation mechanism has passed Windows and Linux target-host acceptance?
4. Is a plugin sandbox already available, or is the first release restricted to reviewed in-process adapters with no third-party code execution?
5. Which provider is first after GitHub, based on user demand and available sandbox accounts?
6. Which exact Dashboard route and permission identifiers are available after #242/#252 mapping?
7. Which Hybrid artifact store and retention policy are approved after #233/#243/#244?

Unknown answers remain explicit blockers, not implementation assumptions.

## 7. Definition of roadmap completion

A package is complete only when its issue acceptance criteria, source/tests, security evidence, documentation, independent review, exact-head CI and post-merge verification are satisfied. No package inherits completion from a parent issue or a neighboring green PR.
