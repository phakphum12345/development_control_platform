# UAC-00 — Current-Main Source and Reuse Inventory

**Baseline:** `main@c1f7d958c4cc3eecf98979ddd60e335d5ab97585`  
**Snapshot date:** 2026-12-22  
**Parent:** [Issue #315](https://github.com/phakphum12345/development_control_platform/issues/315)  
**Program:** [Issue #230](https://github.com/phakphum12345/development_control_platform/issues/230)  
**Status:** Source-path inventory verified against `main@c1f7d958c4cc3eecf98979ddd60e335d5ab97585`; runtime acceptance and complete route-by-route proof remain open.

## 1. Evidence boundary

This inventory identifies reusable source components and candidate extension points. File existence, class names, unit tests, green CI, and architecture documents do not independently prove production readiness, tenant isolation, external-provider authorization, Windows/Linux host acceptance, or permission to enable execution.

The baseline tree was fetched recursively from GitHub with `truncated=false`. The source blobs below were read from the same `main` ref. Any merge that changes these files invalidates the recorded blob SHA and requires a refresh before implementation.

## 2. Canonical DCP components to reuse

| Concern | Current-main source | Reuse decision and limit |
|---|---|---|
| HTTP control plane and route composition | `tools/cloud_gateway/server.py` (blob `49785e3aac8379fda9b940d6049669eece1a61e0`) | Extend existing Gateway dispatch and verified identity boundary. Do not add a second public API server or trust browser-supplied tenant/role fields. |
| Canonical identity database access | `tools/cloud_gateway/identity_store.py` (blob `9feaa526b0a379bca2879949986a1957d207030f`), plus identity migrations/session modules | Reuse the existing identity store and session model. Keep migrations explicit and fail closed when schema validation fails; do not create a second user or tenant database. |
| Tenant repository grants | `tools/cloud_gateway/tenant_repository_grants.py` (blob `898b61a007ca5143cf53adc48867807db09fa302`) and Gateway grant routes | Reuse the canonical tenant + immutable repository + action grant and submission reservation. Platform GitHub App installation access is not tenant authorization. PR #387 (merged at `2ae03a2652084aed4208bd7af9006db8af460f01`) adds completion-time revalidation of verified issuer/subject against active tenant membership under the grant-store transaction, with deterministic replay/revocation coverage. Its merge does not close the broader #234–#236 route and concurrency acceptance matrix; see the separate pending-intent expiry/recovery follow-up PR #390. |
| Authorization audit | `tools/cloud_gateway/authorization_audit_store.py` (blob `4efd8d07f473b609aadd05145896d459992428aa`) | Reuse the durable tenant-scoped, hash-chained audit store. Do not introduce a separate plugin or Automation Center audit log. Protected mutations must fail closed on audit failure. |
| Durable job lifecycle | `tools/cloud_gateway/job_control.py` (blob `e78f2b3d894b049c530a548ba1eb437f918346d5`) | Reuse JobStore idempotency, owner scoping, lifecycle, leases, checkpoint and cancellation contracts. Do not create a second scheduler, queue, lease authority or job database. |
| Dry-run worker task ledger | `tools/cloud_gateway/worker_tasks.py` (blob `6caac4f22943e3fd4dc94b9d9eaac0a93dbfa2d7`) | Reuse the existing JobStore-backed task ledger and fencing. It is planning/dry-run infrastructure, not permission to run arbitrary task code or mutate repositories. |
| Artifact storage | `tools/cloud_gateway/artifacts.py` (blob `071a2ea09e9fa14efd2a9776ee15739423835626`) | Reuse artifact digest, lease and ownership contracts. Hybrid transfer still needs explicit tenant scope, classification, size/type, retention and provenance acceptance. |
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

- UAC-00 current-main inventory is refreshed at this SHA; UAC-01 contract closeout is tracked by #470 and consumes the merged #383 route/method crosswalk plus this inventory. Contract documentation does not make proposed routes implemented.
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
- [x] Merged PR #383 route/method and test-function crosswalk linked as bounded historical/source evidence; broader live route acceptance remains open under #234–#236.
- [ ] Independent source/security review.
- [ ] Exact-head CI and post-merge verification.

**Result: IN_PROGRESS.** This is a refreshed source inventory at `main@7e5a39e7ee9d27c5668aaf094ef9b07624f51a13`, not UAC-00 acceptance or permission to begin blocked runtime work.

## 7. Exact-main merge reconciliation — 2026-12-22

**Authoritative baseline:** `main@7e5a39e7ee9d27c5668aaf094ef9b07624f51a13` (current main at this inventory refresh; PR #415 is an earlier baseline). The recursive main tree was fetched with `truncated=false`; each source blob in Section 2 was re-read from this exact `main` ref.

### Merged evidence included in this baseline

| PR | Result | Bounded evidence / interpretation |
|---|---|---|
| #383 | MERGED at `2e2cf0b1356a0c528c4da400d4a89ebbbdc94430` | WP00-A route/method matrix and test-function crosswalk documentation. It is a documentation crosswalk, not implementation or blanket route acceptance. Its own post-merge push workflows completed 4/4 SUCCESS. |
| #387 | MERGED at `2ae03a2652084aed4208bd7af9006db8af460f01` | Completion-time verified membership revalidation and deterministic submission/replay race tests. Its post-merge push workflows completed 4/4 SUCCESS. Broader route/revocation matrix remains open. |
| #388 | MERGED at `0586f0c991e447d76c6e84ba7a459067cdeee81e` | Initial UAC source/reuse inventory; this document refreshes its stale source baseline. Its post-merge push workflows completed 4/4 SUCCESS. |
| #415 | MERGED at `501693dbea995ef22628609585f291cd656a2d79` | DCP-CEEP v2.0 adoption-reference reconciliation. Current-main post-merge workflows completed 4/4 SUCCESS; the separate optional Windows runner acceptance is not target-host evidence. |
| #417 | MERGED at `9a5bbdf82deedd0994654d43342302241d4ac52f` | VRAM collector trust inventory reconciliation; current-main source reuse and trust boundaries remain distinct from target-host acceptance. |
| #418 | MERGED at `ec3280d726aa92adb8456b4155682e42304bbb0c` | OIDC session migration backup integrity verification and rollback tests; does not close the broader tenant authorization/revocation matrix. |
| #420 | MERGED at `7e5a39e7ee9d27c5668aaf094ef9b07624f51a13` | Artifact upload abort/truncation cleanup regression coverage; no partial artifact files are retained. |

PR #390 remains a distinct open draft for durable `authorization_pending` expiry/reconciliation. It is not the merged PR #387 and remains blocked pending current-main reconciliation, exact-head CI and independent security review. No statement in this inventory treats #390 as accepted.

### Current route and platform acceptance boundaries

- #234–#236 remain OPEN for complete route × method × tenant × role × resource-selector substitution, revocation races, side-effect/audit guarantees and recovery. PR #383 is a crosswalk; PR #387 is one bounded code slice.
- #368/#370 remain separate tenant-repository-grant integration work. GitHub App installation visibility is not a tenant grant. Do not use platform Owner/Operator scope as proof of tenant resource access.
- #237/#238 still require actual supported Windows target-host evidence. A hosted Windows CI result or a skipped self-hosted check is not target-host acceptance.
- UAC-01 source/API/threat-model closeout is tracked by #470. Plugin registry/quarantine, provider consent/vault, general GitHub Actions dispatch, planner, guarded dispatch, Hybrid transfer and Dashboard views remain proposed/unaccepted work tracked by #471–#479.
- FLOW-01 schema/validator work is in open PR #482 and is not part of this main baseline until merged; even after merge, it will not grant execution authority.
- No production data, real provider credentials, account connections, Runner enrollment, Terminal enablement, host mutation, cloud provisioning or deployment is authorized by this inventory.

**Disposition:** current-main source/reuse map refreshed; UAC runtime/production acceptance remains `IN_PROGRESS`. Exact PR checks, independent review, target-host gates and post-merge evidence remain separate requirements.


## Current-main reconciliation — 2026-12-22

- The repository advanced from `7e5a39e7ee9d27c5668aaf094ef9b07624f51a13` to `c1f7d958c4cc3eecf98979ddd60e335d5ab97585` through PR #439, which changed only `docs/DCP-MASTER-WBS-DEPENDENCY-GRAPH.md`.
- The canonical source files and blob SHAs recorded in this inventory are unchanged by that merge; the source inventory therefore remains valid and is now pinned to the exact current-main SHA.
- This is a source-path inventory only. It does not close UAC runtime, tenant authorization, provider consent, host acceptance, or operational capability gates.
