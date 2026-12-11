# DCP Requirements Traceability — Current Baseline

**Baseline:** `main@0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`  
**Date:** 2026-11-30

| Requirement family | Primary source / artifact | Test / acceptance evidence | Status |
|---|---|---|---|
| WP-00B Dashboard mapping | `dashboard/index.html`, `docs/DCP-WP00B-DASHBOARD-CODE-NAVIGATOR-ACCEPTANCE.md` | `tests/test_dashboard_contract.py`, DOM-ID and mapping-reference checks | Mapping slice merged; full handler/service trace remains. |
| WP-00C inventory | `scripts/audit_test_inventory.py`, `docs/DCP-WP00C-TEST-WORKFLOW-INVENTORY-2026-11-25.md` | `tests/test_audit_test_inventory.py`, Validate artifact | Source inventory merged; runtime collection/requirement mapping not fully proven. |
| WP-01 HTTP parser | `tools/http_json.py`, `tools/cloud_gateway/server.py`, `tools/local_auth_proxy.py` | `tests/test_http_json_security.py`, `tests/test_local_auth_proxy.py` | Parser-hardening slice merged; route authorization matrix remains. |
| WP-02 checkpoint replay | `tools/cloud_gateway/job_control.py` | `tests/test_cloud_gateway_job_control.py` | Digest/bounds verification merged; backup/restore and crash durability remain. |
| WP-06 protected bootstrap | `tools/protected_bootstrap_transaction.py`, `Setup-DCP-Local-Runner.ps1`, `Start-DCP-Local-Runner.ps1`, `Start-DCP-Gateway-Runner.ps1` | `tests/test_protected_bootstrap_transaction.py`, `tests/test_local_runner_bootstrap.ps1`, `tests/test_wp06_protected_bootstrap_contract.py` | Candidate in PR #172; handle-relative Windows path-race gap issue #165. |
| WP-PSEC trusted runtime | `scripts/Prepare-DCP-Windows-PSEC-TrustedRuntime.ps1`, `tools/local_runner_agent/windows_psec_launcher.py` | `tests/test_windows_psec_*.py`, PSEC API probe workflow | Candidate in PR #173; hosted probe BLOCKED; target-host issue #166. |
| All-account tenancy | `docs/UNIFIED-BACKEND-MULTI-ACCOUNT-ARCHITECTURE.md` | Cross-tenant negative matrix not yet complete | Design only; implementation tracked in issue #174. |
| Static Dashboard publication | `dashboard/`, `.github/workflows/deploy-pages.yml` | Pages deployment run on merge commit #148c | Static dashboard published; backend is not deployed. |

## Authorization and isolation boundaries

- WP-01 rejects ambiguous JSON framing and request schemas; it does not by itself prove every route's authorization, role, CSRF, query or ownership matrix.
- WP-02 protects checkpoint replay integrity; it does not grant job ownership or tenant visibility.
- WP-06 transaction coordination protects the Runner/Gateway state pair for cooperating readers/writers; direct file access is prohibited by contract, and Windows path-race acceptance remains open.
- PSEC candidate code must remain fail-closed when required native APIs/features are unavailable.
- Platform-global provisioning, budgets, Key Vault, Terminal and host-local administration remain Owner-gated by design.
- Application domain APIs and databases remain separate from shared DCP identity; no domain database migration is claimed here.

## Evidence rules

Every PASS must identify the exact commit SHA, workflow run, job, test count and artifact where applicable. A skipped self-hosted job is not target-host acceptance. Static AST declarations are not runtime test executions. Architecture documentation is not implementation evidence.


## 2026-12-04 traceability update

Current audit SHA: `b805b4acad967116d124ed0b8b4ef49e451c4d6a`. The preceding table is a historical snapshot and must not be read as a current PR register.

| Requirement family | Current task | Source / candidate | Acceptance state |
|---|---|---|---|
| Exact source/API/Dashboard/test/workflow inventory | #231 | WP00-A; current recursive tree and 9 workflows | IN_PROGRESS |
| Canonical identity and tenant membership | #232 | PR #218/#219/#222; older #183–#203 candidates | IN_PROGRESS; integration/review pending |
| Tenant ownership in every store | #233 | PR #224 inventory; PR #229 migration/ownership plans | NOT ACCEPTED; runtime work required |
| Gateway/Proxy route authorization | #234 | Existing route crosswalk + PR #229 WSP-01F/G | NOT ACCEPTED; route-by-route enforcement required |
| Cross-tenant HTTP denial | #235 | PR #229 WSP-01H | NOT RUN as full route matrix |
| Revocation/lease race safety | #236 | PR #229 WSP-01I | NOT RUN |
| Windows protected bootstrap host proof | #237 | Issue #165; PR #210/#212/#213 history | OPEN / target-host evidence required |
| Windows PSEC target-host proof | #238 | Issue #166; PR #173/#217 candidates | BLOCKED until supported-host evidence |
| Runner authority and leases | #239 | RCEP, worker trust and lease contracts | NOT ACCEPTED end-to-end |
| Terminal OS isolation | #240 | DCP-TERMINAL-OS-ISOLATION and WP-18 work | BLOCKED; templates disabled |
| Import/build/preview/test | #241 | Roadmap IMP/BUILD/RUN/TEST paths | PARTIAL; target-host acceptance open |
| Dashboard authorization trace | #242 | dashboard/index.html and Code Navigator | PARTIAL; server enforcement is prerequisite |
| Operations and recovery | #243 | PR #228 design docs and current stores | DESIGN/PARTIAL; drills not accepted |
| Supply chain and release security | #244 | PR #228 WSP-02C / release workflow | DESIGN/PARTIAL; signing/provenance evidence required |
| Cross-repository service contracts | #245 | Architecture boundary in current ADR | DESIGN; adapter acceptance required |
| Final release audit | #246 | All workstreams | NOT STARTED |

Do not promote any row to PASS without exact source SHA, test/run evidence and applicable target-host or operational proof.


## Latest traceability checkpoint — 2026-12-04

Main SHA `a2213b3d6bb4ee23abe19040c7b00fddd3447127` includes PR #267's read-only Automation Controller. The controller is a planning artifact and does not satisfy implementation or runtime acceptance for any work package. WP00-A #231 remains IN_PROGRESS. Its corrected API finding #266 records an existing Bearer-protected GET handler with missing runtime HTTP test coverage. All requirement rows remain subject to exact source, test and workflow evidence; design/CI alone is not runtime acceptance.


## Post-PR #268 current-main refresh — 2026-12-04

- Latest `main` SHA: `a9d5896aadb5650add72238f8befe89aff09c3ad`.
- Recursive tree remains complete: 408 entries = 379 files + 29 directories; 92 docs, 125 test files, 107 tools files and 10 workflows.
- Open register at this checkpoint: 35 issues and 39 PRs (re-fetch before decisions).
- PR #268 merged the Linux Bubblewrap process cleanup fix. The workload is configured as PID 1 in its isolated PID namespace, and the real forked-descendant timeout regression passes. PR checks passed all seven required contexts; Ubuntu host acceptance passed 5/5. This fixes the specific CI regression only; WP-18 #240 remains open for complete Linux/Windows/macOS isolation, crash/lease-loss cleanup and target-host evidence. Terminal templates remain disabled.
- Post-merge main runs on this exact SHA all passed: Validate Control Plane `47315459765`, Local-first Minimal Emulator `47315459691`, and Cross-platform Recovery Acceptance `47315460025`. Optional self-hosted Windows runner acceptance was SKIPPED.
- PR #269 merged main into the audit branch at `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`. PR #247 is now base `main@a9d5896aadb5650add72238f8befe89aff09c3ad`, head `6ca77ad3d2c9a2b13206d6f10682e781c4b4716e`; its fresh exact-head checks are running.
- PR #264 remains a stacked WP00-A traceability slice and its branch still requires merge-forward synchronization with the latest audit branch before acceptance.
- WP00-A #231 remains IN_PROGRESS. Do not start #232 until the complete source/API/Dashboard/test/workflow traceability and old-PR reconciliation satisfy #231.


## 2026-12-08 — Current-main traceability delta (append-only)

**Baseline:** main@b908f35daec496a6ed40d80fffcce1a35bbcee17. Full source anchors and current inventories are in:
- DCP-WP00A-LIVE-INVENTORY-2026-12-08-MAIN-b908f35.md
- DCP-WP00A-ROUTE-METHOD-INVENTORY-2026-12-08.md
- DCP-WP00A-DASHBOARD-DOM-ACTION-INVENTORY-2026-12-08.md
- DCP-WP00A-ROUTE-TEST-FUNCTION-CROSSWALK-2026-12-05.md (historical; refresh before acceptance)

| Requirement family | Current source boundary | Test/evidence reference | Status at b908f35 |
|---|---|---|---|
| Identity contract/resolver | Identity schema, resolver and tenant authorization primitives merged via #218/#219/#222/#223 | Exact-head workflows for merged PRs; resolver/store tests | Implemented primitives; Gateway route integration and tenant-scoped persistence not proven. |
| OIDC issuer/audience identity | OIDC signer, trusted ingress, Gateway ProxyIdentityVerifier and session store candidate in #188/#196 | OIDC signer, ingress, proxy authorization and preflight suites | Candidate only; #188 current-main head 9900304f has pending Validate, two unresolved review threads and no approval. |
| Job ownership | JobStore/job events/logs and scheduler | tests/test_cloud_gateway_job_control.py, tests/test_cloud_gateway_scheduler_integration.py | Global ID/list paths; canonical tenant owner missing/UNKNOWN (#233). |
| Artifact ownership/download | ArtifactStore and artifact download handler | tests/test_cloud_gateway_artifact_download.py, tests/test_cloud_gateway_artifacts.py | Global artifact open; caller-scoped parent-job owner validation GAP (#233–#235). |
| Infrastructure ownership | InfrastructureManager/Store and gates | tests/test_cloud_gateway_infrastructure_api.py, tests/test_cloud_gateway_infrastructure_gates.py | Global resource IDs; tenant owner UNKNOWN. |
| Document workflow | Project/path-scoped DocumentWorkflowStore with actor/event | tests/test_document_workflow_gateway.py | Project scope exists; project-to-tenant owner mapping UNKNOWN. |
| Terminal grant authorization | TerminalGrantStore subject/session/project/workspace/job/worker binding | tests/test_terminal_grants.py, tests/test_cloud_gateway_runner_terminal_grant.py | Domain-specific binding; does not establish JobStore/ArtifactStore tenancy. Terminal remains disabled until #240. |
| Runner trust/lease | RunnerRegistry, Scheduler and runner worker APIs | tests/test_cloud_gateway_runner_registry.py, tests/test_runner_agent_gateway_e2e.py | Worker identity and lease checks exist; worker is execution principal, not tenant owner. |
| API contract parity | OpenAPI and Gateway route dispatch | tests/test_cloud_gateway.py; issue #266 | GET/DELETE /v1/runners/{id} handlers exist; method-specific HTTP coverage incomplete. |
| Dashboard actions | dashboard/index.html, work-playlist.js, Recon Back Box, service worker | tests/test_dashboard_contract.py, tests/work_playlist.test.cjs | 24 views/173 event bindings inventoried; complete dynamic DOM and browser/accessibility evidence OPEN. |
| Work Playlist | Work Playlist UI + server-side queue/source-SHA verification | tests/work_playlist.test.cjs, tests/test_dcp_automation_controller.py | Dry-run planning only; no code execution or GitHub mutation. |
| Test inventory | scripts/audit_test_inventory.py | tests/test_audit_test_inventory.py; CEEP artifact | Prior head e5fd508: 1,258 static discovery = 1,235 definitions + 23 inherited; 1,258 runtime, 43 skipped, 0 failures. Later false-positive direct-base classification fix awaits exact-head CI. |

## Acceptance rule reaffirmed

A related test file is not proof of a route-level test. A successful workflow on another SHA is not evidence for the current head. A static inventory is not runtime/browser/host acceptance. Missing, skipped, pending, stale or unknown evidence remains non-PASS. #231 remains IN_PROGRESS and #232 remains blocked.
