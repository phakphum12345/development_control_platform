# RCEP-0 — Runner Source Mapping

**Status:** PASS — bounded source inventory completed; implementation and host acceptance remain pending  
**Repository baseline:** `main@501693dbea995ef22628609585f291cd656a2d79`  
**Protocol:** DCP Runner Collaboration & Execution Protocol (RCEP)  
**Operating protocol:** DCP-CEEP v2.0 (active from 2026-12-19); v1.0 is superseded historical guidance

## 1. Executive result

DCP already has a local Runner registry, credential-authenticated enrollment and heartbeat routes, capability-aware scheduling, durable Jobs, a Local Runner Agent, owner-controlled drain/enable operations, and a separate Terminal authorization/grant path.

RCEP must extend these components. It must not add a second registry, enrollment service, queue, scheduler, command executor, or provisioning API.

The current Dashboard has a `cloud-runners` view containing a **Local Runner Fleet** panel. That panel is a useful starting point, but it is not yet the requested Runner interaction experience: it lists registered workers and exposes Drain/Enable. It does not detect whether a Runner is installed, present the four RCEP actions, or expose a distinct per-request authorization state.

## 2. Source-to-contract map

| RCEP concern | Existing source | Existing tests / evidence | Current boundary |
|---|---|---|---|
| Runner inventory | `tools/cloud_gateway/runner_registry.py` | `tests/test_cloud_gateway_runner_registry.py` | SQLite registry keyed by verified worker ID; stores host OS, capabilities, state, registered time and last-seen time |
| Credential identity and enrollment | `tools/cloud_gateway/server.py` — `/v1/runner/enroll`, `/register`, `/ping`; Runner credential verifier | `tests/test_runner_agent_gateway_e2e.py`, `tests/test_cloud_gateway_runner_registry.py` | `enroll` registers offline; `register` announces an active agent and marks it online; worker identity comes from verified Runner credentials, not request body |
| Dashboard read-only inventory | Gateway `GET /api/runners`; Local Auth Proxy exact route forwarding | `tests/test_local_auth_proxy_project_routes.py`, `tests/test_cloud_gateway_local_projects.py` | Owner/operator read access; unavailable registry returns service unavailable rather than fabricated status |
| Dashboard Runner controls | Gateway `POST /api/runners/{worker_id}/drain|enable`; Local Auth Proxy CSRF forwarding | `tests/test_local_auth_proxy_project_routes.py`, `tests/test_cloud_gateway_runner_registry.py` | Owner + same-origin + CSRF; only changes scheduler admission state, not install state or execution grants |
| Capability scheduling | `tools/cloud_gateway/scheduler.py`, `RunnerRegistry.allowed_targets` | `tests/test_cloud_gateway_scheduler_integration.py`, `tests/test_cloud_gateway_runner_registry.py` | Only online registered workers with matching host/capability can claim supported typed targets; no implicit provisioning |
| Durable job lifecycle | `tools/cloud_gateway/job_control.py`, Gateway `/api/jobs/*` and `/v1/runner/*` | `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_scheduler_integration.py`, `tests/test_runner_agent_gateway_e2e.py` | Durable queue, leases, checkpoints, cancellation and worker fencing exist; Job creation is not itself permission for arbitrary commands |
| Local Agent modes | `tools/local_runner_agent/`, `docs/local-job-control-plane.md` | `tests/test_local_runner_service.py`, `tests/test_runner_agent.py`, `tests/test_runner_agent_gateway_e2e.py` | `--check` is health-only; `--enroll-only` enrolls offline; `--once` / `--serve` require explicit execution opt-in and trusted-source allowlisting |
| Terminal authorization | `tools/cloud_gateway/terminal_authorization.py`, `terminal_grants.py`, `terminal_execution_contract.py` | `tests/test_cloud_gateway_runner_terminal_grant.py`, `tests/test_cloud_gateway_local_projects.py` | Existing grant is narrowly scoped to `terminal.read_only`; bound to subject/session/project/workspace/snapshot/template/parameters, short-lived and one-time |
| Terminal execution gate | `tools/cloud_gateway/terminal_catalog.py`, `tools/local_runner_agent/terminal_executor.py`, `terminal_isolation.py` | Terminal authorization, executor and isolation tests; see `docs/DCP-TERMINAL-STUDIO.md` | Built-in templates remain disabled; host isolation and acceptance gates remain authoritative. This is not a general RCEP `job.execute` grant |
| Cleanup and audit | Job lifecycle events/logs, Local Runner cancellation and cleanup paths; cloud provider runner cleanup is separate | `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_runner_cleanup.py`, Local Runner E2E tests | Cloud GitHub runner deregistration is not the same as local process-tree cleanup. RCEP must bind cancel/revoke to the existing Job and Runner cleanup evidence |

## 3. Observed Dashboard state

Source: `dashboard/index.html` at the repository baseline above.

- The `cloud-runners` view contains the Local Runner Fleet panel.
- The panel calls `GET /api/runners` and renders worker ID, host OS, capabilities, registry state and last-seen timestamp.
- The only per-worker UI actions are Drain and Enable, routed through the authenticated session and CSRF-protected proxy.
- The view does not currently show independent Installed, Enrolled, Connected, Availability, or Authorization states.
- The view does not provide Connect Only, Collaborative Development, Backend Execution, or Disconnect as explicit RCEP action choices.
- Cloud VM runner controls and local registered-worker controls are adjacent in the same view but use distinct APIs and must remain distinct.

## 4. Important implementation gaps and constraints

1. **Installed-state discovery is absent.** The Gateway cannot infer a local host installation merely from a registry row. A future local discovery/preflight report must be bounded, authenticated, freshness-bound, and read-only; no install or execution may be triggered by discovery.
2. **Registry state is not the complete RCEP state model.** Existing values such as online/offline/draining describe scheduling liveness, not installation, enrollment provenance, connection transport, or authorization. Do not relabel them as equivalent.
3. **No general scoped project-write grant was found in the mapped Runner/Terminal path.** Collaborative Development must remain proposal-only until a distinct project-write authorization contract is designed and enforced server-side.
4. **Terminal grants are not general execution grants.** The existing grant store allowlists only `terminal.read_only`; templates are disabled pending isolation and host acceptance. Do not widen this action or enable templates as a shortcut.
5. **Runner tenancy must be reconciled with identity work.** The current registry is globally keyed by worker ID and has no tenant assignment. Do not claim per-tenant Runner isolation until the canonical tenant/principal authority and worker binding are implemented and tested.
6. **Execution remains opt-in.** Local Agent execution requires explicit host configuration and trusted repository/project allowlisting. Auto-Connect must never set execution flags or modify those allowlists.
7. **Host acceptance is separate.** GitHub-hosted CI or unit tests do not prove the user's local Windows Runner is installed, connected, isolated, or safe for execution.

### Read-only preflight freshness metadata (proposed in PR #510 for #506)

PR #510 adds the following fields to the RunnerRegistry response: `status_observed_at`, `connection_age_seconds`, `preflight_evidence_state`, `preflight_age_seconds` and `preflight_max_age_seconds`. The connection signal continues to use the heartbeat timeout (default 60 seconds). Preflight evidence has a separate configurable TTL (default 86,400 seconds; accepted range 60–2,592,000 seconds).

- `not_reported`: no preflight report and no receipt time.
- `fresh`: report and receipt time exist; age is non-negative and within the preflight TTL.
- `stale`: report exists but exceeds the preflight TTL.
- `unknown`: receipt time is missing/malformed/future, or report and timestamp disagree.

These are independent signals: a worker can be disconnected while a preflight report is still fresh, and a connected worker can have stale or missing preflight evidence. A fresh report means only that the Gateway received the agent-reported document recently. It does not independently prove installation, device integrity, capability correctness, tenant assignment, authorization or execution readiness. The current UI still renders the simpler reported/not-reported view; #507 must consume these fields before presenting user-facing status labels.

The Runner Registry is still globally keyed by worker ID and is not yet tenant-bound. The new fields do not add an enrollment-generation proof or credential-rotation boundary; those remain explicit gaps under #236/#239 and #506's remaining acceptance. No status read creates a grant or execution authority.

## 5. RCEP implementation sequence derived from the source map

| Phase | Work that can proceed | Hard gate |
|---|---|---|
| RCEP-1 — Runner UI | Add evidence-backed status presentation and explicit action selection to the existing Local Runner Fleet experience; keep read-only Connect Only as default | No new authority from UI state; no writes or execution |
| RCEP-2 — Server authorization | Define distinct connect/inspect, project-write and typed-job grants; bind principal, tenant, worker, project/workspace, source SHA, operation, expiry and replay protection | Depends on canonical identity/tenant binding; fail closed |
| RCEP-3 — Scoped collaboration writes | Diff-first proposal and narrowly scoped apply path | Requires a separate project-write grant and path/SHA adversarial tests |
| RCEP-4 — Backend execution | Route only typed, allowlisted operations through the existing Job Control Plane and Runner Scheduler | Existing Terminal/isolation gates remain closed until independently accepted |
| RCEP-5 — Host acceptance | Exercise discovery, connect, disconnect, cancellation, revocation, lease loss and cleanup on supported hosts | Exact-head CI plus target-host evidence; no inferred PASS |

## 6. RCEP-0 exit assessment

- Runner Registry, enrollment, heartbeat, Gateway policy boundary, scheduler, durable Job lifecycle, Terminal grant boundary, Dashboard integration and cleanup evidence paths are mapped to source and tests: **PASS**.
- Current Dashboard has a usable Local Runner Fleet starting point but not the RCEP interaction UI: **PARTIAL**.
- Installed-state auto-discovery: **NOT IMPLEMENTED**.
- General project-write authorization: **NOT IMPLEMENTED**.
- General Backend Execution authorization: **NOT IMPLEMENTED**; existing job/Terminal primitives are narrower and remain gated.
- Tenant-bound Runner authority: **NOT VERIFIED on this baseline**.
- Real host acceptance: **UNKNOWN**.

RCEP-0 is complete as a source-inventory phase only. It does not mark CORE-07/RUN-03 implemented and does not authorize enabling execution, installing tools, provisioning infrastructure, changing secrets, or deploying services.

## 2026-12-19 current-main security correction — tenant Runner authority

The earlier source map correctly noted that the global Runner Registry had no tenant assignment, but its general statement that the scheduler leases durable jobs did not sufficiently distinguish platform-owned jobs from OIDC tenant-owned jobs. The previous `JobStore.claim()` query selected both owner kinds while `RunnerScheduler` filtered only by registered liveness, host OS and capability. The registered Runner credential identified a worker, not an authorized tenant.

The tenant repository grant store allows `jobs.submit`; that is not a `jobs.execute`/Runner grant. A tenant-owned job must not be treated as executable merely because it is queued and a platform Runner is online.

PR candidate for this correction narrows `JobStore.claim()` to platform-owned work and denies tenant-owned Runner lease mutations and artifact `lease_guard` operations until a distinct tenant-bound execution grant and revocation/lease serialization design are implemented. Tenant jobs remain queued; this is a fail-closed safety boundary, not positive tenant execution acceptance. See `DCP-RCEP-TENANT-EXECUTION-AUTHORITY.md` and Issue #239. The remaining positive execution contract, adversarial tenant tests and race acceptance remain open.
