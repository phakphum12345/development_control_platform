# DCP Documentation Index
- [Current-Main Repository Audit (2026-12-04)](DCP-CURRENT-MAIN-AUDIT-2026-12-04.md) — exact main SHA, repository inventory, active PR/CI snapshot, blockers and WBS links.
- [Master WBS and Dependency Graph](DCP-MASTER-WBS-DEPENDENCY-GRAPH.md) — workstream breakdown, PR mapping, prerequisites and exit evidence.
- [Declarative Workflow Graph Contract](workflow-graph-contract.md) — bounded DAG schema, pure validator, typed artifact edges and authorization/execution boundaries.
- [Workflow Operation Catalog Contract](workflow-operation-catalog-contract.md) — server-owned typed operation metadata, capability/owner/risk gates and disabled/unknown enforcement; no execution authority.
- [ARCHITECTURE AND DEPENDENCY MAP](DCP-ARCHITECTURE-AND-DEPENDENCY-MAP.md) — current-main inventory and acceptance evidence.
- [TEST AND ACCEPTANCE MATRIX](DCP-TEST-AND-ACCEPTANCE-MATRIX.md) — current-main inventory and acceptance evidence.
- [REQUIREMENTS TRACEABILITY](DCP-REQUIREMENTS-TRACEABILITY.md) — current-main inventory and acceptance evidence.
- [IMPLEMENTATION STATUS](DCP-IMPLEMENTATION-STATUS.md) — current-main inventory and acceptance evidence.
- [REPOSITORY INVENTORY](DCP-REPOSITORY-INVENTORY.md) — current-main inventory and acceptance evidence.
- [UB-00 Current-Main Source Audit](UNIFIED-BACKEND-UB00-CURRENT-MAIN-AUDIT.md) — historical 2026-11-23 audit with explicit 2026-11-30 reconciliation and evidence boundaries.
- [Unified Backend — All-Account and Multi-Tenant Architecture](UNIFIED-BACKEND-MULTI-ACCOUNT-ARCHITECTURE.md) — architecture decision record; design guidance, not implementation proof.
- [WP-06 Windows NTFS Target-host Acceptance](DCP-WP06-WINDOWS-TARGET-HOST-ACCEPTANCE.md) — real-host evidence harness and HOLD criteria for PR #179.

- [WP-00B Dashboard Code Navigator Acceptance](DCP-WP00B-DASHBOARD-CODE-NAVIGATOR-ACCEPTANCE.md) — all 23 Dashboard navigation views and Code Navigator mapping contract.

**Repository:** `phakphum12345/development_control_platform`  
**Protocol:** DCP-CEEP v2.0 — ACTIVE (adopted 2026-12-19); v1.0 superseded and retained for history  
**Status:** IN_PROGRESS — index of current documentation; verify source freshness before relying on status claims

## Operating and execution control
- [Work Playlist — Durable Planning Controls](DCP-WORK-PLAYLIST-DURABLE-CONTROLS.md) — current-main server-verified planning-only behavior and remaining worker boundary.
- [Unified Execution Coordinator Architecture](architecture/unified-execution-coordinator.md) — Manual/Automatic dispatch over one control plane, project DAG, lifecycle/lease/recovery controls and dependency-ordered delivery; design only.
- [DCP-CEEP v2.0 Protocol](DCP-CEEP-UNIVERSAL-v2.0.md) — ACTIVE operational protocol; mandatory parallel workstreams, dependency DAG dispatch, no-idle CI waiting, exact-head evidence and merge safety.
- [DCP-CEEP v1.0 Protocol](DCP-CEEP-PROTOCOL.md) — superseded historical protocol; retained for traceability.
- [Failure Triage, Web Research and Documentation Quality](DCP-CEEP-PROTOCOL.md#6a-failure-triage-web-research-and-documentation-quality-protocol) — mandatory failure evidence, root-cause analysis, version-matched primary-source research, remediation Issue quality and truthful docs-site correction.
- [Failure / Remediation Issue Form](../.github/ISSUE_TEMPLATE/failure-remediation.yml) — structured evidence, root-cause confidence, primary-source research, dependencies, acceptance criteria, tests, documentation and safety fields.
> Website publishing boundary: the inspected GitHub Pages workflow publishes `dashboard/` only; Markdown under `docs/` remains repository documentation unless a separately reviewed docs-site publishing workflow is added.
- [Continuity Ledger](../checkpoints/DCP-CEEP-CONTINUITY.md) — latest resumable work checkpoint.
- [CEEP Command Reference](DCP-CEEP-COMMAND-REFERENCE.md)
- [CEEP Project Profile Template](templates/DCP-CEEP-PROJECT-PROFILE.md)
- [CEEP v2.0 Migration](DCP-CEEP-V2-MIGRATION.md) — completed adoption record, 2026-12-19.

## Operations and persistence recovery

- [Read-only DCP Store Inventory Diagnostic](WSP-01B-READ-ONLY-STORE-DIAGNOSTIC.md) — configured store path metadata and SQLite schema inspection without reading application rows or creating files.
- [SQLite Backup and Restore Rehearsal](WSP-01B-SQLITE-BACKUP-REHEARSAL.md) — explicit single-database online backup, integrity verification, isolated restore rehearsal and SHA-256 manifest; not whole-platform recovery.

## Repository status, requirements and roadmap
- [Implementation Roadmap](DCP-IMPLEMENTATION-ROADMAP.md)
- [Master Feature Backlog](DCP-MASTER-FEATURE-BACKLOG.md)
- [Master Project Plan](DCP-MASTER-PROJECT-PLAN.md)
- [Implementation Status](IMPLEMENTATION-STATUS.md) — source-backed status summary; still in progress.
- [Requirements Traceability](REQUIREMENTS-TRACEABILITY.md) — requirements mapped to source/tests/workflows; still in progress.
- [Remaining Work Inventory](DCP-REMAINING-WORK-INVENTORY.md) — Work Package register and gaps; not the final atomic task count.
- [Repository Audit 2026-11-11](DCP-REPOSITORY-AUDIT-2026-11-11.md)
- [Repository Audit 2026-11-12](DCP-REPOSITORY-AUDIT-2026-11-12.md)
- [Live Repository Audit 2026-11-23](DCP-LIVE-REPOSITORY-AUDIT-2026-11-23.md) — current main SHA, open PR register, exact-head CI evidence and audit limitations.
- [Live Repository Audit 2026-11-25](DCP-LIVE-REPOSITORY-AUDIT-2026-11-25.md) — refreshed exact-main tree inventory, required CI, open PR heads and WP-00 reconciliation status.
- [Acceptance Test Plan](DCP-ACCEPTANCE-TEST-PLAN.md)


## Historical WP-00 reference material
- [2026-11-19 Repository Inventory](archive/DCP-REPOSITORY-INVENTORY-2026-11-19-HISTORICAL.md) — detailed historical path and source inventory; counts are not current.
- [2026-11-19 Architecture and Dependency Map](archive/DCP-ARCHITECTURE-AND-DEPENDENCY-MAP-2026-11-19-HISTORICAL.md) — preserved component and dependency analysis.
- [2026-11-19 Implementation Status](archive/DCP-IMPLEMENTATION-STATUS-2026-11-19-HISTORICAL.md) — historical capability and blocker register.
- [2026-11-19 Requirements Traceability](archive/DCP-REQUIREMENTS-TRACEABILITY-2026-11-19-HISTORICAL.md) — detailed historical source/API/test mapping.
- [2026-11-19 Test and Acceptance Matrix](archive/DCP-TEST-AND-ACCEPTANCE-MATRIX-2026-11-19-HISTORICAL.md) — historical workflow and acceptance evidence.


## Virtual RAM Manager
- [VRAM documentation hub](virtual-ram/README.md) — DCP-owned Virtual RAM Core, optional capability catalogue, configuration-only MVP and evidence status.
- [VRAM requirements](virtual-ram/REQUIREMENTS.md)
- [VRAM architecture and authority model](virtual-ram/ARCHITECTURE.md)
- [VRAM threat model](virtual-ram/THREAT_MODEL.md)
- [VRAM configuration contract](virtual-ram/CONFIGURATION_SPEC.md)
- [VRAM platform compatibility](virtual-ram/PLATFORM_COMPATIBILITY.md)
- [VRAM API, CLI and client contracts](virtual-ram/INTERFACES.md)
- [VRAM delivery roadmap](virtual-ram/ROADMAP.md)
- [VRAM test strategy](virtual-ram/TEST_STRATEGY.md)
- [VRAM requirements traceability](virtual-ram/TRACEABILITY.md)

## Architecture and platform
- [DCP Architecture](DCP-ARCHITECTURE.md)
- [Own Platform Architecture](dcp-own-platform-architecture.md)
- [Application Control Center — Implementation Plan](DCP-APPLICATION-CONTROL-CENTER-PLAN.md) — DCP-managed apps and explicitly adopted Windows PC applications, local/remote control, authorization, agent architecture and gated PR sequence.
- [Own Infrastructure Roadmap](dcp-own-infrastructure-roadmap.md)
- [Security and Safety Policy](DCP-SECURITY-AND-SAFETY-POLICY.md)
- [Security Readiness Audit 2026-11-08](security-readiness-audit-2026-11-08.md)

## Gateway, identity and cloud runners
- [WSP-03 Tenant-Scoped Job Event Reads](DCP-WSP03-TENANT-JOB-EVENT-READS.md) — scoped parent lookup, actor audit and non-disclosing denial for OIDC job event history.
- [WSP-04 Tenant-Scoped Artifact Download Acceptance](DCP-WSP04-TENANT-ARTIFACT-DOWNLOAD-ACCEPTANCE.md) — OIDC parent-job ownership for artifact GET/HEAD/Range and audit-before-open tests.
- [WSP-01C.5 Database-Backed Tenant Authorization](DCP-WSP-01C5-DB-BACKED-TENANT-AUTHORIZATION.md) — fresh membership checks in the caller's protected-resource transaction; no routes wired.
- [WSP-01D Resource Ownership Inventory and Tenant-Scoped Storage Migration](WSP-01D-RESOURCE-OWNERSHIP-INVENTORY.md) — source-backed inventory, staged fail-closed migration plan and cross-tenant acceptance matrix; design only, not runtime enforcement.
- [WSP-01E Tenant-Scoped Storage Migration Runbook](WSP-01E-TENANT-STORAGE-MIGRATION-RUNBOOK.md) — additive migration, quarantine, integrity and restore plan; no live migration authorized.
- [WSP-01F Gateway Authorization Integration](WSP-01F-GATEWAY-AUTHORIZATION-INTEGRATION.md) — route-to-identity/tenant/store integration contract; route enforcement remains in progress.
- [WSP-01G Resource Ownership Enforcement](WSP-01G-RESOURCE-OWNERSHIP-ENFORCEMENT.md) — tenant ownership rules for resource roots and child resources.
- [WSP-01H Adversarial Tenant HTTP Test Plan](WSP-01H-ADVERSARIAL-HTTP-TEST-PLAN.md) — two-tenant negative/positive HTTP test plan; not yet acceptance evidence.
- [WSP-01I Concurrency and Revocation Acceptance](WSP-01I-CONCURRENCY-AND-REVOCATION-ACCEPTANCE.md) — membership/lease race test plan; not yet accepted.
- [WSP-01J Security Acceptance Report Template](WSP-01J-SECURITY-ACCEPTANCE-REPORT-TEMPLATE.md) — exact-SHA security review and residual-risk report template.
- [WSP-01K Tenant Security Operations and Recovery Runbook](WSP-01K-OPERATIONS-AND-RECOVERY-RUNBOOK.md) — operational, quarantine, backup and recovery design; no production drill claimed.
- [DCP Master Engineering and Acceptance Plan](DCP-MASTER-ENGINEERING-AND-ACCEPTANCE-PLAN.md) — master dependency map, workstream register, acceptance gates and exact-SHA evidence requirements; includes current-main reconciliation.
- [WSP-01L Threat Model](WSP-01L-THREAT-MODEL.md) — tenant/control-plane trust boundaries, threat register and adversarial abuse cases; design only.
- [WSP-01M Authorization and Privilege Matrix](WSP-01M-AUTHORIZATION-AND-PRIVILEGE-MATRIX.md) — least-privilege roles, capabilities, route enforcement and revocation semantics; design only.
- [WSP-01N Audit and Security Event Contract](WSP-01N-AUDIT-AND-SECURITY-EVENTS.md) — event envelope, integrity, privacy, delivery and audit acceptance; design only.
- [WSP-01C.4 Tenant-Scoped Authorization Contract](DCP-WSP-01C4-TENANT-SCOPED-AUTHORIZATION.md) — explicit role/action matrix and fail-closed resource isolation; policy primitive only.
- [WSP-01A Identity, Tenant and Workspace Data Contracts](WSP-01A-IDENTITY-TENANT-DATA-CONTRACT.md) — trusted identity boundary, tenant-scoped contracts, least-privilege rules and safe legacy migration gates.
- [WSP-01B Identity Store Inventory and Migration Boundary](WSP-01B-IDENTITY-STORE-INVENTORY.md) — synthetic additive migration only; no live store selected or modified.
- [WSP-01C Verified Identity Resolution](WSP-01C-IDENTITY-RESOLUTION.md) — synthetic identity resolution only; no Gateway runtime wiring.
- [Cloud Gateway Core](cloud-gateway-core.md)
- [Cloud Runner Architecture](cloud-runner-architecture.md)
- [Cloud Runner Control Plane](cloud-runner-control-plane.md)
- [Cloud Runner User API](cloud-runner-user-api.md)
- [Cloud Runner Lifecycle Cleanup](cloud-runner-lifecycle-cleanup.md)
- [Cloud Runner Completion Audit 2026-11-12](cloud-runner-completion-audit-2026-11-12.md)
- [Runner Scheduler](runner-scheduler.md)
- [Local Job Control Plane](local-job-control-plane.md)
- [Local Runner Manager](local-runner-manager.md)
- [Local Auth Proxy Dashboard Routes](local-auth-proxy-dashboard-routes.md)
- [Authentication Deployment](authentication-deployment.md)
- [OIDC Server-Session Issuer and Audience Migrations](authentication-deployment.md#oidc-server-session-issuer-and-audience-migrations-required-before-upgraded-hosts-serve-traffic) — mandatory offline issuer/audience migrations, backups, verification and service-restart gates for upgraded hosts.
- [OIDC Ingress](oidc-ingress.md)
- [Gateway Deployment Preflight](gateway-deployment-preflight.md)
- [Live Cloud Gateway Acceptance](live-cloud-gateway-acceptance.md)
- [Infrastructure Manager](infrastructure-manager.md)
- [Azure Production Deployment](azure-production-deployment.md)
- [Azure VM Provisioner](azure-vm-provisioner.md)
- [Azure Runner Bootstrap](azure-runner-bootstrap.md)
- [Azure Identity, Key Vault and Budget](azure-identity-keyvault-budget.md)
- [GitHub App Runner Bootstrap](github-app-runner-bootstrap.md)
- [Orka Adapter](orka-adapter.md)
- [macOS Cloud Runner Control Plane](macos-cloud-runner-control-plane.md)

## Local development, build and browser testing
- [Local-first Mode](local-first-mode.md)
- [Local Folder Build](DCP-LOCAL-FOLDER-BUILD.md)
- [Web Build Engine](web-build-engine.md)
- [Authenticated Preview](DCP-AUTHENTICATED-PREVIEW.md)
- [Playwright Testing](DCP-PLAYWRIGHT-TESTING.md)
- [Local Image Lab](local-image-lab.md)
- [Windows 11 One-click Setup](windows-11-one-click.md)
- [Windows 11 Self-hosted Runner](windows-11-self-hosted.md)

- [DCP Worker Phase 1 Event Intake](DCP-WORKER-PHASE-1-EVENT-INGRESS.md) — signed GitHub event verification, replay handling, current-Issue revision checks and planning-only delivery journal; no live ingress or execution enabled.

- [DCP Autonomous Repository Worker Architecture](DCP-AUTONOMOUS-REPOSITORY-WORKER-ARCHITECTURE.md) — proposed event-driven, idempotent, fenced and human-gated repository worker; design only, no execution authority enabled.

## AI-assisted engineering and adaptive problem solving
- [DCP ARPS-0 Source Mapping](DCP-ARPS-0-SOURCE-MAPPING.md) — source/test audit of existing project discovery, deterministic planning, job retries, checkpoints and the remaining adaptive-reasoning gaps.
- [ARPS-5 Research Provenance and Independent Criticism](DCP-ARPS-5-RESEARCH-PROVENANCE.md) — source evidence bindings, freshness/conflict states, critic identity and preserved dissent; no approval or execution authority.
- [DCP Adaptive Reasoning & Problem-Solving System (ARPS)](DCP-ADAPTIVE-REASONING-PROBLEM-SOLVING.md) — goal-preserving multi-path strategy selection, bounded experiments, anti-loop recovery and approval boundaries; design requirements, not implementation proof.

## Runner collaboration and execution control
- [DCP Runner Collaboration & Execution Protocol (RCEP)](DCP-RUNNER-COLLABORATION-EXECUTION-PROTOCOL.md) — Runner-page-only discovery, explicit action modes, scoped approvals, execution boundaries and acceptance plan.

## Terminal Studio and command execution
- [Terminal Studio](DCP-TERMINAL-STUDIO.md)
- [Terminal API](DCP-TERMINAL-API.md)
- [Terminal Execution Architecture](DCP-TERMINAL-EXECUTION-ARCHITECTURE.md)
- [Terminal Security](DCP-TERMINAL-SECURITY.md)
- [Terminal OS Isolation](DCP-TERMINAL-OS-ISOLATION.md)
- [Linux Host Acceptance](DCP-LINUX-HOST-ACCEPTANCE.md) — target-host evidence harness and acceptance criteria.
- [Windows PSEC Isolation](DCP-WINDOWS-PSEC-ISOLATION.md) — PSEC v1.1 policy probe, CreateProcessW/Job Object launcher, and target-host acceptance steps.
- [WP-PSEC Trusted Runtime Acceptance](WP-PSEC-TRUSTED-RUNTIME-ACCEPTANCE.md) — trusted Python runtime, workspace/process isolation and supported Windows target-host evidence; acceptance remains blocked until a real host passes.
- [Windows PSEC Filesystem Authorization](DCP-WINDOWS-PSEC-FILESYSTEM-AUTHORIZATION.md) — WP-18B.1 per-job projection, Package SID authorization, lifecycle and adversarial acceptance design.
- [Terminal Runner Setup](DCP-TERMINAL-RUNNER-SETUP.md)
- [Command Library](DCP-COMMAND-LIBRARY.md)

## Developer tools, intelligence and documents
- [Selective Code Monitor and Editor](selective-code-monitor-editor.md)
- [Document Generator Operations](document-generator-operations.md)
- [Self-learning Runner Platform](self-learning-runner-platform.md)
- [Native MCP Engine](native-mcp-engine.md)
- [Native MCP Engine Test Plan](native-mcp-engine-test-plan.md)

## Maintenance rule

Every Work Package must update the relevant implementation, requirements, test and acceptance documentation. Preserve historical audit records; append dated, exact-SHA checkpoints rather than rewriting old evidence. If a document conflicts with source code or a newer exact-SHA checkpoint, mark the older statement stale and reconcile it through a reviewed change.

- [WP-01 API Security Acceptance](DCP-WP01-API-SECURITY-ACCEPTANCE.md) — atomic Gateway/Local Auth Proxy security requirements, inspected source/test anchors, known gaps and execution plan.

- [WP-01B Gateway/Proxy Route Crosswalk](DCP-WP01B-GATEWAY-PROXY-ROUTE-CROSSWALK.md) — source-derived method/path families, Proxy exposure differences, and prioritized positive/negative test matrix.
- [WP-01–WP-17 Atomic Acceptance Map (2026-11-25)](DCP-WP-01-17-ATOMIC-ACCEPTANCE-MAP-2026-11-25.md) — decomposes the broad WP-01–17 range, identifies confirmed crosswalks and explicitly marks unassigned scopes for source verification.
- [PR #150 Historical Content Reconciliation (2026-11-25)](DCP-PR150-HISTORICAL-CONTENT-RECONCILIATION-2026-11-25.md) — identifies reusable architecture/acceptance content and stale historical status that must not be merged wholesale.
- [WP-00C Test and Workflow Inventory (2026-11-25; current-main addendum 2026-12-08)](DCP-WP00C-TEST-WORKFLOW-INVENTORY-2026-11-25.md) — historical source census plus current-main 1,274 static/runtime test reconciliation, 11 workflow files, 15 declared jobs and remaining traceability gaps.


## WP00-A inventory and traceability evidence (2026-12-08)

- [Post-merge Current-Main Reconciliation (2026-12-08)](DCP-WP00A-POST-MERGE-RECONCILIATION-2026-12-08.md) — exact main@8800e90 merge chain, complete tree counts, post-merge CI, active branch rules, 24 open PR ancestry/review/check register, 39 open Issues and remaining #231 acceptance gates.
- [Gateway and Local Auth Proxy Route/Method Trace (2026-12-08)](DCP-WP00A-GATEWAY-ROUTE-METHOD-TRACE-2026-12-08.md) — current-main GET/POST/DELETE route families, authority classes, store/test anchors and explicit tenant/resource ownership gaps.
- [Dashboard DOM and API Action Census (2026-12-08)](DCP-WP00A-DASHBOARD-ACTION-CENSUS-2026-12-08.md) — current-main view IDs, event/DOM census, API literal inventory, grouped view-to-server map and browser acceptance gaps.
- [WP00-C Test/Workflow Revalidation (2026-12-08)](DCP-WP00C-TEST-WORKFLOW-INVENTORY-2026-11-25.md) — exact main CEEP source/runtime counts and all current workflow/job boundaries.

- [Exact Current-Main Inventory Snapshot — main@b908f35](DCP-WP00A-LIVE-INVENTORY-2026-12-08-MAIN-b908f35.md) — complete recursive tree counts and open register; explicitly partial, not final #231 acceptance.
- [Gateway and Local Auth Proxy Route/Method Inventory (2026-12-08)](DCP-WP00A-ROUTE-METHOD-INVENTORY-2026-12-08.md) — current-main route dispatch, authority classes, store ownership boundaries, related tests and explicit UNKNOWN/GAP classifications.
- [Dashboard View and DOM Action Inventory (2026-12-08)](DCP-WP00A-DASHBOARD-DOM-ACTION-INVENTORY-2026-12-08.md) — current-main 24-view register, 173 event bindings across Dashboard surfaces, API/action crosswalk and explicit browser/tenant/security gaps.
- [Dashboard DOM and Dynamic Action Inventory (2026-12-05)](DCP-WP00A-DASHBOARD-DOM-ACTION-INVENTORY-2026-12-05.md) — historical source inventory; 24 views and dynamic action crosswalk, not proof of authorization coverage.
- [Documentation Freshness Classification (2026-12-05)](DCP-WP00A-DOCUMENT-FRESHNESS-CLASSIFICATION-2026-12-05.md) — historical document classification rules and supersession decisions.
- [Source/API/Dashboard Traceability (historical baseline)](DCP-WP00A-SOURCE-API-DASHBOARD-TRACEABILITY.md) — route, handler, store, test and workflow evidence; refresh against current main before relying on status.
- [Route Authorization Evidence Slice (2026-12-04)](DCP-WP00A-ROUTE-AUTHZ-EVIDENCE-SLICE-2026-12-04.md) — partial handler-level authentication, ownership and audit evidence.
- [Route Authorization Test Gap Matrix (2026-12-05)](DCP-WP00A-ROUTE-AUTHZ-TEST-GAP-MATRIX-2026-12-05.md) — historical positive/negative test gaps.
- [Route Method Authorization Matrix (2026-12-05)](DCP-WP00A-ROUTE-METHOD-AUTHZ-MATRIX-2026-12-05.md) — method-level route inventory; refresh before treating as current.
- [Route/Test Function Crosswalk (2026-12-05)](DCP-WP00A-ROUTE-TEST-FUNCTION-CROSSWALK-2026-12-05.md) — source/test anchors and uncovered branches.
- [Store Schema Ownership Audit (2026-12-05)](DCP-WP00A-STORE-SCHEMA-OWNERSHIP-AUDIT-2026-12-05.md) — historical tenant ownership gap evidence.
- [Live Inventory Snapshot (2026-12-04)](DCP-WP00A-LIVE-INVENTORY-2026-12-04.md) — historical main baseline.
- [Live Inventory Snapshot (2026-12-05)](DCP-WP00A-LIVE-INVENTORY-2026-12-05.md) — historical main baseline.
- [Live Inventory Snapshot (2026-12-07)](DCP-WP00A-LIVE-INVENTORY-2026-12-07.md) — historical main baseline.
- [Live Inventory Snapshot (2026-12-08, prior main baseline)](DCP-WP00A-LIVE-INVENTORY-2026-12-08.md) — historical snapshot at main@88458f9; superseded by the b908f35 snapshot above.
- [Live Repository Audit (2026-12-01)](DCP-LIVE-REPOSITORY-AUDIT-2026-12-01.md) — historical audit baseline.


## Current-main status and acceptance registers (2026-12-08)

- [DCP Implementation Status](DCP-IMPLEMENTATION-STATUS.md) — current-main implementation boundaries and verified merge state at b908f35.
- [DCP Requirements Traceability](DCP-REQUIREMENTS-TRACEABILITY.md) — requirement-to-source/test/evidence map and current known ownership/authentication gaps.
- [DCP Test and Acceptance Matrix](DCP-TEST-AND-ACCEPTANCE-MATRIX.md) — exact SHA/run evidence, static/runtime test reconciliation and skipped/unknown acceptance gates.
- [DCP Remaining Work Inventory](DCP-REMAINING-WORK-INVENTORY.md) — dependency-first open WBS and non-acceptance boundaries.
- [DCP-CEEP Continuity Ledger](../checkpoints/DCP-CEEP-CONTINUITY.md) — append-only execution checkpoint under the Master Execution Protocol.
- [Legacy Implementation Status](IMPLEMENTATION-STATUS.md) and [Legacy Requirements Traceability](REQUIREMENTS-TRACEABILITY.md) retain historical 2026-11-14 baselines; they are not current-main status sources.
- [DCP Document Ingestion and Requirement Crosswalk (2026-12-08)](DCP-DOCUMENT-INGESTION-REGISTER-2026-12-08.md) — ingests the 29 design/governance docs from PRs #225–#229, maps requirements to WBS, dependencies and explicit non-implementation boundaries.

## Universal Automation Center
- [Universal Automation Center hub](automation-center/README.md) — Local/GitHub/Hybrid runtime selection, external website plugins, account authorization, orchestration, UI, security and delivery plan.
- [Product requirements](automation-center/PRODUCT_REQUIREMENTS.md)
- [Architecture and ownership](automation-center/ARCHITECTURE.md)
- [Runtime modes](automation-center/RUNTIME_MODES.md)
- [Plugin framework and OpenAPI import](automation-center/PLUGIN_FRAMEWORK.md)
- [Account authorization and secret management](automation-center/ACCOUNT_AUTH_AND_SECRETS.md)
- [API contracts](automation-center/API_CONTRACTS.md)
- [Orchestration and continuity](automation-center/ORCHESTRATION_AND_CONTINUITY.md)
- [UI/UX specification](automation-center/UI_UX_SPEC.md)
- [Security threat model](automation-center/SECURITY_THREAT_MODEL.md)
- [Test and acceptance strategy](automation-center/TEST_ACCEPTANCE.md)
- [VRAM integration boundary](automation-center/VRAM_INTEGRATION.md)
- [Provider and standards reference](automation-center/PROVIDER_REFERENCE.md)
- [Roadmap and traceability](automation-center/ROADMAP_TRACEABILITY.md)

- [WSP-01B Store Inventory and Migration Gates](WSP-01B-STORE-INVENTORY-AND-MIGRATION-GATES.md) — source inventory and safe migration prerequisites; design evidence only, no live store migration.

- [Application Control typed contract](../schemas/application-control.schema.json) — typed domain schema and validation tests; not runtime authorization or execution authority.

## Master product specification
- [DCP-CAPABILITY-CATALOG](DCP-CAPABILITY-CATALOG.md) — master product, capability, requirements, audit and workspace work-package documentation; design and source-audit evidence only.
- [DCP-MASTER-PRODUCT-SPECIFICATION](DCP-MASTER-PRODUCT-SPECIFICATION.md) — master product, capability, requirements, audit and workspace work-package documentation; design and source-audit evidence only.
- [DCP-PRODUCT-REQUIREMENTS-TRACEABILITY](DCP-PRODUCT-REQUIREMENTS-TRACEABILITY.md) — master product, capability, requirements, audit and workspace work-package documentation; design and source-audit evidence only.
- [DCP-REPOSITORY-AUDIT-2026-11-30](DCP-REPOSITORY-AUDIT-2026-11-30.md) — master product, capability, requirements, audit and workspace work-package documentation; design and source-audit evidence only.
- [DCP-WORKSPACE-PROJECT-STUDIO-WORK-PACKAGES](DCP-WORKSPACE-PROJECT-STUDIO-WORK-PACKAGES.md) — master product, capability, requirements, audit and workspace work-package documentation; design and source-audit evidence only.

- [RCEP-1 UI Acceptance](DCP-RCEP-1-UI-ACCEPTANCE.md) — runner collaboration mode and connection-status UX contract; CI evidence is not target-host acceptance.

- [WSP-01C Identity Persistence and Safe Migration Design](DCP-WSP-01C-IDENTITY-PERSISTENCE-MIGRATION.md) — canonical identity/session persistence model, legacy quarantine, additive migration, backup/restore and live-migration safety gates; no live database mutation is authorized.
- [WSP-04 Tenant Selector Substitution Tests](DCP-WSP04-TENANT-SELECTOR-SUBSTITUTION.md) — adversarial OIDC selectors across tenant job collection, foreign job detail/logs/events and preview list/status/content routes.

- [UAC-00 Current-Main Source and Reuse Inventory (2026-12-19)](automation-center/CURRENT_MAIN_INVENTORY_2026-12-19.md) — baseline `main@c1f7d958c4cc3eecf98979ddd60e335d5ab97585`, canonical DCP components to reuse, test anchors and unaccepted runtime capabilities.


- [UXQA Browser and Device Evidence Matrix](DCP-UXQA-SUPPORTED-MATRIX.json) — machine-readable current-main browser engine, viewport, platform, journey and accessibility evidence boundaries; configured is not PASS.
