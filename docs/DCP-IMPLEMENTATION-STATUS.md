# DCP Implementation Status — 2026-11-30 Baseline

> Historical baseline snapshot: this document is pinned to `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051` as inspected on 2026-11-30. Current main subsequently advanced to `249560f1b8a63c1c7f50609149898453afe43eb5` with the RCEP planning merge; this snapshot is not a claim about the latest main state.


**Baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Date:** 2026-11-30  
**Full product target:** [DCP Master Product Specification](DCP-MASTER-PRODUCT-SPECIFICATION.md)  
**Capability matrix:** [DCP Complete Capability Catalog](DCP-CAPABILITY-CATALOG.md)  
**Status:** PARTIAL — repository foundations exist; the complete product workflow is not implemented.

## 1. Verified baseline facts

- Recursive tree: 400 entries / 371 files, not truncated.
- Dashboard: 23 declared navigation views.
- Source folders: 105 files in `tools/`, 121 files in `tests/`, 91 files in `docs/`.
- Nine GitHub Actions workflow files.
- Active `protect-main-required-ci` ruleset; four required contexts passed on this exact main SHA.
- Static GitHub Pages Dashboard publication is not backend deployment.

## 2. Capability status

| Product capability | Status | Evidence / boundary |
|---|---|---|
| Dashboard shell and tools | PARTIAL | 23 views and interactive controls; several are prototype, browser-local, read-only or metadata-only |
| Workspace Center | PARTIAL | GitHub workspace selector, local project registry and job workspaces; no complete persistent resumable Workspace aggregate |
| Project Studio / Import | PARTIAL | GitHub App catalog/import, Local Folder registry/snapshots and project intelligence; safe scaffolding and full user journey remain |
| File & Source Management | PARTIAL | Code Navigator, bounded document writer and source inspection; full integrated editor remains |
| Visual App Studio | PLANNED | UI Simulator is not a drag/drop no-code/low-code/full-code builder |
| Code Studio | PARTIAL | Code Navigator and VS Code integration; integrated editing/debugging workflow incomplete |
| AI Development Center | PARTIAL | Project intelligence and Research OS API integration; prompt-to-app and approval/apply/verify loop incomplete |
| Design System Manager | PLANNED | Route color manager is presentation-only |
| Backend & Database Studio | PLANNED | Control-plane SQLite/API stores are not an application database builder |
| Integration / Plugin Center | PARTIAL | GitHub, provider and MCP adapters exist; general trusted plugin lifecycle/SDK absent |
| Framework / Target Registry | PARTIAL | Framework detection and bounded build adapters; full SDK/target capability registry absent |
| Environment / Device Registry | PARTIAL | Environment readiness, emulators and Runner registries; no unified enrolled device registry |
| Runner & Execution | PARTIAL | Durable jobs, local Runner and provider adapters; host/platform acceptance and complete workspace lifecycle remain |
| Terminal & Script Library | BLOCKED | Typed catalog, grants, review and executor exist; production execution templates remain disabled pending PSEC target-host acceptance (#166) |
| Build Center | PARTIAL | Static/Vite/Next/Angular and Flutter paths exist with toolchain constraints |
| Automated Testing Studio | PARTIAL | Unit/integration/browser/CI tests exist; complete visual, accessibility, security and performance product remains |
| Preview & Live Development | PARTIAL | Static Runtime Manager and authenticated Preview Proxy; not generic SSR/HMR/WebSocket/dev-server support |
| Application Control Center | PLANNED / CONTRACT CANDIDATE | PR #180 plan and PR #181 schema are Draft; no runtime handlers, app adoption, PC agent or lifecycle UI |
| Live App Operations | PARTIAL | Static preview runtime lifecycle; generic installed-app/process/service control absent |
| Release Center | PARTIAL | Package workflow and artifact/provenance foundations; release approval/signing/SBOM lifecycle incomplete |
| Deployment Center | PARTIAL / BLOCKED | Static Pages publication and provider gates; complete approved internal/external app deployment absent |
| Multi-account Collaboration | PLANNED / BLOCKED | Architecture design only; UB-02 issue #174 remains open |
| Identity & Access Management | PARTIAL / BLOCKED | Owner auth, OIDC/proxy, scoped grants and Draft PR #188 issuer-bound assertion v2; stable principal/tenant membership and cross-tenant isolation remain unaccepted |
| Security Center | PARTIAL | Parser hardening, WP-06 protected operations and PSEC candidate; scanner and host-isolation coverage incomplete |
| Policy & Governance | PARTIAL | Gateway policy, budget/infrastructure gates and local-first defaults; unified product policy remains |
| Audit & Evidence | PARTIAL | Job events, checkpoints, hashes, evidence validator and audit view; unified cross-domain audit remains |
| Monitoring & Diagnostics | PARTIAL | Health endpoints, preflight, readiness and bounded logs; full metrics/alerts absent |
| Backup & Recovery | PARTIAL | Job checkpoint/replay and WP-06 transaction journal; whole workspace/database backup and DR absent |
| Offline / Multi-device | PLANNED | Local-first foundations, no full offline sync/conflict model |
| Documentation Studio | PARTIAL | Document Generator and source docs; complete source-derived architecture studio absent |
| Extensibility / SDK | PLANNED / PARTIAL | Adapter patterns exist; module/plugin SDK and compatibility lifecycle absent |
| Local / Private Cloud / Optional Cloud | PARTIAL | Local-first and default-OFF provider gates; Private Cloud deployment topology not fully verified |
| Shared Control Plane | PARTIAL | Gateway, Auth Proxy, Job Control, Runner registry, policy and domain architecture; tenant runtime remains |
| External System Integrations | PARTIAL | Research OS connector and architecture boundaries; VCC/Calendar adapters not fully verified |

## 3. Current safety and acceptance state

### WP-06
PR #179 merged as `911ce6147e7c08a6e782bbb85ee8a90e91a99051`. Exact head `514dbf88c90beaa366d2e93bfb4d23e23d322a64` reports 37 native tests PASS and bounded Windows 11 ProfessionalEducation/NTFS target-host acceptance PASS. The PR explicitly leaves AppContainer effective access NOT_TESTED, Windows Runner acceptance SKIPPED and does not claim every attacker schedule or power-loss scenario. Issue #165 remains administratively open and should be reconciled.

### PSEC / Terminal
Issue #166 remains OPEN / BLOCKED. A successful GitHub-hosted availability-probe workflow is not target-host acceptance. Keep Terminal execution and production VERIFIED disabled until genuine target-host acceptance passes.

### Multi-account tenancy
Issue #174 remains OPEN. The architecture document is design guidance; tenant/principal ownership and cross-tenant negative acceptance are not verified.

### Application Control
PR #180 (plan) and #181 (typed schema/tests) are Draft and have successful exact-head Validate, Local-first and Recovery workflows. They do not implement runtime API handlers, persistence, PC agent, application adoption or control UI.

## 4. Definition of implementation completion

A capability becomes VERIFIED only when the UI action is connected to an authorized API, backend state and adapter, has failure/recovery behavior, emits audit evidence, and passes relevant tests/acceptance on the same exact head and target environment. A UI button, schema, source file, skipped job or mock result is insufficient.
