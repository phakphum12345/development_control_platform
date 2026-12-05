# DCP Requirements Traceability — 2026-11-30 Baseline

> Historical baseline snapshot: this document is pinned to `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051` as inspected on 2026-11-30. Current main subsequently advanced to `249560f1b8a63c1c7f50609149898453afe43eb5` with the RCEP planning merge; this snapshot is not a claim about the latest main state.


**Baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Date:** 2026-11-30  
**Master product matrix:** [DCP Product Requirements Traceability](DCP-PRODUCT-REQUIREMENTS-TRACEABILITY.md)  
**Status:** PARTIAL — WP-level source/test mapping is retained here; the master matrix extends it to all 42 product modules.

## 1. Traceability rules

- Source presence is implementation evidence, not acceptance evidence.
- A test file is not a pass result. Record exact workflow run, job, commit SHA, output and artifact.
- GitHub-hosted CI does not prove a user's local Windows/Linux/macOS host.
- SKIPPED, UNKNOWN, missing, stale or different-SHA evidence is never PASS.
- Every requirement must map to source, UI, API, backend, permission, tests, workflow and acceptance evidence.
- A capability is VERIFIED only after its complete user-facing workflow passes.

## 2. Work-package requirement map

| Requirement | Source boundary | Test / acceptance evidence | Current status |
|---|---|---|---|
| WP-00B Dashboard mapping | `dashboard/index.html`, `docs/DCP-WP00B-DASHBOARD-CODE-NAVIGATOR-ACCEPTANCE.md` | `tests/test_dashboard_contract.py` | 23-view mapping slice exists; full event→handler→service→API trace remains |
| WP-00C test inventory | `scripts/audit_test_inventory.py`, `docs/DCP-WP00C-TEST-WORKFLOW-INVENTORY-2026-11-25.md` | `tests/test_audit_test_inventory.py`, Validate artifact | Source inventory exists; test collection/requirement mapping remains |
| WP-01 HTTP parser | `tools/http_json.py`, Gateway and Auth Proxy | `tests/test_http_json_security.py`, Auth Proxy tests | Parser-hardening slice merged; complete route authorization matrix remains |
| WP-02 checkpoint integrity | `tools/cloud_gateway/job_control.py` | `tests/test_cloud_gateway_job_control.py` | Digest/bounds verification merged; not whole-database backup/restore |
| WP-06 protected bootstrap | `tools/protected_bootstrap_transaction.py`, Windows handle-relative operations and PowerShell bootstrap | `tests/test_windows_handle_relative_file_ops.py`, `tests/test_protected_bootstrap_transaction.py`, target-host harness | Bounded exact-head native and Windows NTFS acceptance PASS in merged PR #179; residual limitations are documented |
| WP-PSEC trusted runtime | Windows PSEC scripts/helpers and `tools/local_runner_agent/windows_psec_*.py` | `tests/test_windows_psec_*.py`, PSEC workflow | Candidate / BLOCKED; target-host issue #166 |
| All-account tenancy | `docs/UNIFIED-BACKEND-MULTI-ACCOUNT-ARCHITECTURE.md` | Cross-tenant negative matrix not complete | Design only; runtime implementation issue #174 |
| Static Dashboard publication | `dashboard/`, `.github/workflows/deploy-pages.yml` | Pages run 46379424153 | Static Dashboard only; backend not deployed |
| Application Control | PR #180 plan; PR #181 schema candidate | Schema tests on Draft PR #181 | Plan/contract only; no runtime implementation |

## 3. Authorization and isolation boundaries

- Dashboard is not an authorization boundary; server-side policy is authoritative.
- Local Auth Proxy owns browser session and CSRF boundaries; browser-supplied role/tenant identity is not trusted.
- Gateway and durable Job Control Plane own job state, leases, checkpoints, idempotency and recovery invariants.
- Runner credentials are distinct from human session credentials.
- Project import and Local Folder registration are not permission to execute imported content.
- Terminal execution remains fail-closed until PSEC target-host isolation acceptance passes.
- WP-06 acceptance is bounded to the merged handle-relative protected bootstrap slice; it does not prove every system-wide filesystem threat.
- Domain APIs/databases remain owned by their respective applications.

## 4. Evidence on audited main

Main SHA: `911ce6147e7c08a6e782bbb85ee8a90e91a99051`.

- Validate Control Plane run: 46440709425.
- Local-first Minimal Emulator run: 46440709322.
- Cross-platform Recovery run: 46440709469.
- PSEC hosted probe run: 46440709358 (workflow success does not mean target-host PASS).
- All four active required status contexts passed; optional Windows Runner acceptance was SKIPPED.

See [DCP Repository-wide Audit 2026-11-30](DCP-REPOSITORY-AUDIT-2026-11-30.md) for job-level evidence and [Master Product Traceability](DCP-PRODUCT-REQUIREMENTS-TRACEABILITY.md) for product-level requirements.
