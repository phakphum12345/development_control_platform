# UAC-00 — Current-Main Source and Reuse Inventory

**Baseline:** `main@9e3c77cb2e041ceffc49b50b536bc03ab1bbecae`  
**Snapshot date:** 2026-12-19  
**Parent:** [Issue #315](https://github.com/phakphum12345/development_control_platform/issues/315)  
**Program:** [Issue #230](https://github.com/phakphum12345/development_control_platform/issues/230)  
**Status:** Source-path inventory verified against the baseline tree; runtime acceptance and complete route-by-route proof remain open.

## 1. Evidence boundary

This inventory identifies reusable source components and candidate extension points. File existence, class names, unit tests, green CI, and architecture documents do not independently prove production readiness, tenant isolation, external-provider authorization, Windows/Linux host acceptance, or permission to enable execution.

The baseline tree was fetched recursively from GitHub with `truncated=false`. The source blobs below were read from the same `main` ref. Any merge that changes these files invalidates the recorded blob SHA and requires a refresh before implementation.

## 2. Canonical DCP components to reuse

| Concern | Current-main source | Reuse decision and limit |
|---|---|---|
| HTTP control plane and route composition | `tools/cloud_gateway/server.py` (blob `78ff01c723ccf13ff829a81983f75dd5d3a54e25`) | Extend existing Gateway dispatch and verified identity boundary. Do not add a second public API server or trust browser-supplied tenant/role fields. |
| Canonical identity database access | `tools/cloud_gateway/identity_store.py` (blob `9feaa526b0a379bca2879949986a1957d207030f`), plus identity migrations/session modules | Reuse the existing identity store and session model. Keep migrations explicit and fail closed when schema validation fails; do not create a second user or tenant database. |
| Tenant repository grants | `tools/cloud_gateway/tenant_repository_grants.py` (blob `42deb17254883b31d7948ecd544ca332f879b5d2`) and Gateway grant routes | Reuse the canonical tenant + immutable repository + action grant and submission reservation. Platform GitHub App installation access is not tenant authorization. The current PR #387 review has an unresolved idempotent-replay cancellation race; do not treat the submission boundary as fully accepted until fixed. |
| Authorization audit | `tools/cloud_gateway/authorization_audit_store.py` (blob `ec182d9890d6e45bccdb9698a07efde9edb6ead9`) | Reuse the durable tenant-scoped, hash-chained audit store. Do not introduce a separate plugin or Automation Center audit log. Protected mutations must fail closed on audit failure. |
| Durable job lifecycle | `tools/cloud_gateway/job_control.py` (blob `22e9a07772dadbb5534a7cd11922e4811b7016ae`) | Reuse JobStore idempotency, owner scoping, lifecycle, leases, checkpoint and cancellation contracts. Do not create a second scheduler, queue, lease authority or job database. |
| Dry-run worker task ledger | `tools/cloud_gateway/worker_tasks.py` (blob `6caac4f22943e3fd4dc94b9d9eaac0a93dbfa2d7`) | Reuse the existing JobStore-backed task ledger and fencing. It is planning/dry-run infrastructure, not permission to run arbitrary task code or mutate repositories. |
| Artifact storage | `tools/cloud_gateway/artifacts.py` (blob `fb452c40c5eccb7f9cec62c43034d0ff82b940f2`) | Reuse artifact digest, lease and ownership contracts. Hybrid transfer still needs explicit tenant scope, classification, size/type, retention and provenance acceptance. |
| GitHub App runtime | `tools/cloud_gateway/github_app.py`, `tools/cloud_gateway/github_app_runtime.py` (runtime blob `73b5b580e6fc5f3e97367b17ee5107dba0542c37`) | Existing code is a GitHub App runner bootstrap/online-check/cleanup boundary. It is not, by itself, an accepted general GitHub Actions dispatch/observation adapter for UAC. Keep App installation access separate from tenant grants. |
| Local Agent | `tools/local_runner_agent/` (client, service, execution, workspace, artifact, heartbeat and platform-isolation modules) | Reuse the existing outbound local agent and its contracts. Local execution stays gated by #237/#238/#240 target-host/isolation acceptance and #239 runner authority; hosted CI does not replace host evidence. |
| Dashboard | `dashboard/index.html` and existing dashboard contract tests | Extend the existing Dashboard navigation and API client patterns after #242/#252 route and accessibility mapping. UI state is not an authorization boundary. |
| Continuous execution and evidence | `.github/workflows/`, `docs/DCP-CEEP-PROTOCOL.md`, `checkpoints/DCP-CEEP-CONTINUITY.md` | Keep CEEP and branch-protection checks authoritative for planning, exact-head CI, review, merge and post-merge verification. |

## 3. Existing acceptance and test anchors

The baseline tree contains these relevant test families:

- Gateway and identity: `tests/test_cloud_gateway_identity_store.py`, `tests/test_cloud_gateway_proxy_authorization.py`, `tests/test_cloud_gateway_tenant_repository_grants.py`.
- Job and worker lifecycle: `tests/test_cloud_gateway_job_control.py`, `tests/test_worker_tasks.py`.
- GitHub App: `tests/test_cloud_gateway_github_app.py`, `tests/test_cloud_gateway_github_app_runtime.py`.
- Local Agent: `tests/test_local_runner_agent.py`, `tests/test_local_runner_execution.py`, `tests/test_local_runner_readiness.py`, `tests/test_local_runner_pipeline_e2e.py`, and platform-specific tests under `tests/test_local_runner_*`.
- Dashboard: existing route, API and UI contract tests; map each proposed UAC screen to the canonical route and permission before adding a new view.

These are candidate anchors only. Each implementation package must identify exact test functions, execute them on its exact PR head, and add negative tests for tenant substitution, revoked membership, replay, SSRF, secret leakage and forbidden side effects where relevant.

## 4. UAC capabilities not yet accepted by this inventory

The current tree search did not identify a dedicated Automation Center runtime module or a canonical general-purpose plugin registry. This is a path-level observation, not proof that no reusable implementation exists under another name. Before creating either, search the full current source and verify whether an existing subsystem already owns the capability.

The following are **not accepted as delivered** by this inventory:

1. A versioned plugin registry with publisher trust, quarantine, signature/provenance and revocation.
2. A provider connection/vault lifecycle for OAuth consent, encrypted token storage, rotation and disconnect.
3. A dedicated GitHub Actions adapter with narrowly scoped dispatch, workflow allowlists, run observation and evidence binding.
4. A pure DAG planner and API/UI preview for Local, GitHub and Hybrid runtime selection.
5. A guarded dispatcher that reuses existing JobStore/lease APIs and requires current approval and authorization.
6. Hybrid artifact transfer with tenant ownership, integrity, classification, retention and recovery.
7. An Automation Center Dashboard surface with accessible runtime, plugin, connection, approval and evidence views.

No arbitrary URL proxy, browser-cookie collection, password capture, shell endpoint, plugin code inside the Gateway process, second secret vault, or second job scheduler is an acceptable shortcut.

## 5. Dependency order and safety gates

- UAC-00 inventory and UAC-01 contracts precede plugin/runtime implementation.
- UAC-02 plugin manifest/registry and OpenAPI validation precede provider expansion.
- UAC-03 account authorization and credential custody require #232/#234 and #243 boundaries.
- UAC-04 Local runtime discovery must respect #239/#240 and the Windows/Linux host acceptance issues #237/#238.
- UAC-05 GitHub Actions adapter must use the existing GitHub App and tenant repository grant boundaries; it must not treat installation catalog membership as tenant consent.
- UAC-06 planner/preview must reuse JobStore and existing queue/lease contracts.
- UAC-07 Dashboard work depends on #242/#252.
- UAC-08 dispatch and evidence verification depend on accepted identity, audit, grants, approval and operations controls.
- UAC-09 Hybrid transfer depends on tenant-scoped artifacts and supply-chain provenance.
- UAC-11 VRAM integration consumes #298/#301–#304 contracts; it must not create a second VRAM Core or enable host memory mutation.
- UAC-12 release acceptance feeds the repository-wide #246 gate.

No account connection, secret entry/provisioning, live migration, runner enrollment, Terminal enablement, host mutation, cloud provisioning or deployment is authorized by this inventory.

## 6. UAC-00 disposition

- [x] Current-main baseline SHA recorded.
- [x] Relevant source paths and test families identified.
- [x] Existing ownership boundaries and reuse decisions documented.
- [x] Known unaccepted UAC capabilities separated from existing DCP foundations.
- [ ] Full Gateway/Proxy route collision and permission matrix linked to the latest WP00-A evidence.
- [ ] Independent source/security review.
- [ ] Exact-head CI and post-merge verification.

**Result: IN_PROGRESS.** This inventory is a source-backed starting point, not UAC-00 acceptance or permission to begin blocked runtime work.
