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
