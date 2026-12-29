# Cross-Repository Reuse and Integration Map

**Program:** Universal AI Control Center / DCP Universal Automation Center  
**Parent integration issue:** [DCP #245](https://github.com/phakphum12345/development_control_platform/issues/245)  
**Parent delivery program:** [DCP #230](https://github.com/phakphum12345/development_control_platform/issues/230)  
**Snapshot:** 2026-12-30  
**DCP base:** `main@75b6a8b1d90251c2969e3899a78396e8673fae73`  
**Research OS base:** `main@2ccb55502c6b1b43be933c88afd68fe2e7c78460`  
**Universal Platform base:** `main@24dbf3851cb64e7827234675a832e5abf1876b38`  
**VirtualCloud Control Center base:** `feature/virtual-cloud-control-center@96bd64ff59081cee6092f5b887eb63d73bfbbb59`  
**Remote MCP scaffold base:** `main@5c85b9f56cac00c01c5bccc58550ec6b5033b021`

> This is a source-backed reuse and integration map. It does not claim that cross-repository runtime integration, service authentication, live provider execution, cloud provisioning, or production readiness is complete. Source presence and contract tests are not runtime acceptance.

## 1. Integration decision

Do not create a new standalone control plane or duplicate existing runtimes. Use DCP's existing Universal Automation Center as the governed integration surface and connect existing domain systems through versioned, authenticated adapters.

| Capability | Authoritative owner | Integration rule |
|---|---|---|
| Shared identity, tenant mapping, authorization, policy, audit, job lifecycle, GitHub project/Issue/PR/CI state | DCP | Reuse existing Gateway, identity/tenant stores, authorization audit, JobStore/WorkerTaskStore, Runner Registry, GitHub authority and Work Playlist. |
| AI provider/model selection, Agent definitions/runtime/orchestration, provider credentials, inference policy, quotas/usage/cost and Research OS grants | Research OS (`Drive-letter`) | DCP is a service-client consumer through the versioned Agent API. No direct database access and no second Agent Runtime/router/queue/provider registry in DCP. |
| Engineering module runtime, resource allocation, worker protocol, process supervision and recovery primitives | Universal Platform | Reuse only through a reviewed adapter where a concrete need is proven. This is not the Research OS Agent Runtime and does not replace DCP job/runner authority. |
| Cloud Control Center UI, Google Drive OAuth, runner workflow templates and artifact synchronization receipts | VirtualCloud-ControlCenter | Treat as an external client/adapter. Keep cloud credentials, Drive configuration and resource lifecycle in VCCC. |
| General remote MCP server | `remote-mcp-functions-python` | Not selected: inspected tree contains only scaffold-level files and no demonstrated server implementation. DCP already has a local read-only MCP adapter. |

## 2. Reuse map by repository

### 2.1 DCP — integration and governance control plane

Source: [DCP main at inspected SHA](https://github.com/phakphum12345/development_control_platform/tree/75b6a8b1d90251c2969e3899a78396e8673fae73).

Reuse existing components rather than adding parallel services:

- `tools/cloud_gateway/server.py` — existing Gateway and verified identity boundary.
- `tools/cloud_gateway/identity_store.py`, tenant membership and grant modules — canonical identity/tenant ownership and authorization.
- `tools/cloud_gateway/authorization_audit_store.py` — tenant-scoped, hash-chained authorization audit.
- `tools/cloud_gateway/job_control.py` — durable JobStore lifecycle, idempotency, leases, checkpoints and cancellation.
- `tools/cloud_gateway/worker_tasks.py` — existing bounded task ledger and fencing; not permission for arbitrary code execution.
- `tools/cloud_gateway/artifacts.py` — artifact ownership, digest and lease boundary.
- `tools/local_runner_agent/` and Runner Registry — local worker identity, heartbeat, workspace and execution boundary, still subject to target-host/isolation gates.
- `dashboard/work-playlist.js` and existing Dashboard — extend the current product surface, not a second dashboard.
- `tools/mcp_engine/` — existing local STDIO read-only MCP engine; bounded file inspection/diff/copy-preview only, not a remote MCP service or write authority.

Existing UAC documents: [current-main inventory](CURRENT_MAIN_INVENTORY_2026-12-19.md), [API contracts](API_CONTRACTS.md), [orchestration](ORCHESTRATION_AND_CONTINUITY.md), [runtime modes](RUNTIME_MODES.md), [security threat model](SECURITY_THREAT_MODEL.md), [roadmap traceability](ROADMAP_TRACEABILITY.md).

Existing DCP work to reconcile, not duplicate:
- [#230 master delivery program](https://github.com/phakphum12345/development_control_platform/issues/230)
- [#245 cross-repository integration parent](https://github.com/phakphum12345/development_control_platform/issues/245)
- [#529 Research OS Agent Platform consumer](https://github.com/phakphum12345/development_control_platform/issues/529)
- [#530 disabled-by-default Research OS client PR](https://github.com/phakphum12345/development_control_platform/pull/530)
- [#531 Work Playlist lifecycle projection PR](https://github.com/phakphum12345/development_control_platform/pull/531)
- [#433 VCCC adapter boundary](https://github.com/phakphum12345/development_control_platform/issues/433)

### 2.2 Research OS — Agent Platform and knowledge authority

Source: [Drive-letter main at inspected SHA](https://github.com/phakphum12345/Drive-letter/tree/2ccb55502c6b1b43be933c88afd68fe2e7c78460).

Reuse existing Research OS modules and contracts:
- `tools/research_os_api/agent_server.py` and existing Agent API/orchestration routes.
- Existing `AgentRegistry`, `AgentRouter`, `AgentOrchestrator` and `AgentTaskQueue`.
- Existing provider adapters, Friend/ResourceControl boundary, `ResourceControlPlane`, API Management, quota/budget, usage ledger, evidence and grants.
- `tools/research_os_api/service_client/openapi.yaml` and `docs/RESEARCH_OS_EXTERNAL_AGENT_SERVICE_API.md` as the draft external service-client contract.
- `contracts/research_os/cloud_local/v1/` job, agent, checkpoint and evidence schemas.
- Existing Knowledge Graph and Research OS API; DCP consumes approved results through APIs and does not query Research OS databases directly.

**Critical readiness limits:**
- Research OS [#165](https://github.com/phakphum12345/Drive-letter/issues/165) owns the external service-client API.
- The inspected external service-client OpenAPI is explicitly draft-only; `/service/v1/*` paths are not evidence of live routes or accepted machine-client authentication.
- Research OS [#166](https://github.com/phakphum12345/Drive-letter/issues/166) remains the real governed provider-execution work. Do not treat `runtime_ready`, mock output, Agent registry health or a queued mission as completed inference.
- Research OS [#147](https://github.com/phakphum12345/Drive-letter/issues/147) is the live provider qualification gate; [#143](https://github.com/phakphum12345/Drive-letter/issues/143) covers hosted persistence; [#149](https://github.com/phakphum12345/Drive-letter/issues/149) covers API Management/resource-control authority.
- [DCP #529](https://github.com/phakphum12345/development_control_platform/issues/529) is the consumer. DCP PR #530 is deliberately disabled by default and must remain unavailable until Research OS service routes/authentication, actual provider execution, and required readiness/persistence gates are accepted.

### 2.3 Universal Platform — reusable execution substrate only

Source: [Universal Platform main at inspected SHA](https://github.com/phakphum12345/universal-platform/tree/24dbf3851cb64e7827234675a832e5abf1876b38).

Potential reusable primitives identified in source:
- `src/universal_platform/runtime/worker_protocol.py`
- `src/universal_platform/runtime/worker_ipc.py`
- `src/universal_platform/runtime/supervisor.py`
- `src/universal_platform/runtime/recovery/coordinator.py`
- `src/universal_platform/runtime/resources/durable_allocator.py`
- `src/universal_platform/runtime/evidence/jsonl_journal.py`
- `src/universal_platform/runtime/process_reconciliation.py`
- `docs/runtime/DURABLE_WORKER_LEASE_RECOVERY_CONTRACT.md`

Reuse is conditional on an explicit DCP adapter contract, ownership review, compatible license/dependency review and security/host acceptance. The repository README describes the overall platform as **INCOMPLETE**. Its recovery contract records production identity-provider/API wiring and OS isolation as open acceptance items. Do not copy its allocator, queue, scheduler or process supervisor into DCP as a competing authority; do not call it the Research OS Agent Engine.

### 2.4 VirtualCloud-ControlCenter — external cloud/Drive adapter

Source: [VCCC feature branch at inspected SHA](https://github.com/phakphum12345/VirtualCloud-ControlCenter/tree/96bd64ff59081cee6092f5b887eb63d73bfbbb59).

Reuse as a separately owned client/package:
- `control_center.py` — VCCC Control Center application.
- `bridge_worker.py` — idempotent artifact synchronization, checksum manifest verification and sync receipts.
- `bootstrap-control-plane.ps1` — plan-only bootstrap by default.
- `virtual-cloud-runners.yml`, `virtual-cloud-drive-sync.yml`, `build-control-center.yml` — workflow templates; bootstrap maps them into a target repository.
- Existing contract and bootstrap safety tests.

Do not move Google OAuth credentials, Drive folder configuration, cloud provisioning or VCCC domain state into DCP. VCCC README states these workflows are source templates and require separate target-repository bootstrap/acceptance. DCP integration remains tracked by [#433](https://github.com/phakphum12345/development_control_platform/issues/433) and parent #245. No live cloud provisioning, paid operation, credential change or deployment is authorized by this map.

### 2.5 Remote MCP repository — not a current dependency

Source: [remote-mcp-functions-python main at inspected SHA](https://github.com/phakphum12345/remote-mcp-functions-python/tree/5c85b9f56cac00c01c5bccc58550ec6b5033b021).

The inspected tree contains only `.github`, `.gitignore`, `CHANGELOG.md`, `CONTRIBUTING.md`, `LICENSE.md` and a placeholder README. No server source, package manifest, implementation tests or deployable endpoint was found in that snapshot. Do not make it a runtime dependency until a real implementation and acceptance evidence exist.

## 3. Cross-repository request and evidence flow

The intended first integration is **read-only Agent-assisted engineering analysis**:

1. DCP authenticates the user and derives tenant/project/repository authority from its own stores.
2. DCP fetches canonical GitHub state and pins the request to an exact repository, commit SHA, task revision and policy version.
3. DCP sends a bounded request to the Research OS service-client API using a dedicated server-side service identity, narrow scopes, correlation ID and idempotency key.
4. Research OS validates the service identity, entitlement, scopes, budget, provider readiness and policy using its own authorities; it executes only through its existing Agent/ResourceControl/provider path.
5. Research OS returns bounded structured analysis with explicit status, provider/Agent/run provenance, source SHA, evidence references, confidence, uncertainty and result/evidence hashes.
6. DCP independently re-fetches GitHub state, verifies SHA/revision and validates returned schema/evidence before displaying or persisting a proposal in Work Playlist.
7. Any GitHub Issue/PR mutation remains a DCP-owned operation through its existing authorization and audit path. Agent output is advisory and never a CI/test/security/review/merge pass.
8. VCCC or Universal Platform adapters may be invoked only through separately registered capabilities and scoped contracts; they do not inherit DCP or Research OS authority.

Flow summary: User → DCP Gateway/Identity/Tenant Authorization → DCP JobStore/Work Playlist/Audit/GitHub verification → versioned Research OS service-client contract → Research OS API Management/ResourceControlPlane → AgentRegistry/AgentRouter/AgentOrchestrator/AgentTaskQueue → governed provider execution/usage/cost/evidence → structured advisory result → DCP revalidation → Work Playlist proposal → authorized GitHub lifecycle.

### 3.1 Existing Work Playlist and task lifecycle

DCP PR #531 is a UI/projection slice that reuses the WorkerTaskStore lifecycle from PR #374. It does not add a second queue or worker state machine. Pause/Resume/Stop controls remain UI selections and are not worker cancellation/resume authority. Keep #374 as the lifecycle owner and reconcile #531 with its exact-head security/CI gates.

## 4. Integration gates and dependency order

| Order | Existing work item | Required outcome before dependent enablement |
|---:|---|---|
| 1 | DCP #232, #234, #243 | Canonical identity, Gateway authorization, audit/operations boundaries accepted. |
| 2 | Research OS #149 and #143 | Service-client entitlement/resource control and durable hosted state meet their acceptance. |
| 3 | Research OS #167, #140/#171, #141/#172/#173, #168 | Fail-closed task lifecycle, dispatch reconciliation, per-step grants and provider adapter scope/idempotency reconciled on current main. |
| 4 | Research OS #166 and #147 | Actual governed provider execution and separately evidenced live-provider readiness; mock/placeholder is insufficient. |
| 5 | Research OS #165/#170 | Authenticated, scoped `/service/v1/*` routes and mission lifecycle implemented, tested and published in schema parity. |
| 6 | DCP #529 and PR #530 | Client contract synchronized to accepted Research OS API; exact-head contract/security CI; feature remains disabled until upstream gates pass. |
| 7 | DCP #531/#288/#374 | Work Playlist projects canonical DCP task lifecycle; no second queue/state machine. |
| 8 | DCP #433 and VCCC | Versioned VCCC adapter contract, tenant/scope/revocation and no-billable-side-effect tests. |
| 9 | Universal Platform adapter (only if needed) | Narrow worker protocol/lease/evidence adapter, with DCP authority preserved and host isolation acceptance. |
| 10 | DCP #245/#246 | Cross-repository integration, failure isolation, schema compatibility, evidence and final post-merge acceptance. |

A dependency being listed here does not mean it has passed. Refresh each upstream issue/PR and exact source SHA before implementation or enablement. Existing PRs #530/#531 and Research OS PRs must be reconciled rather than duplicated.

## 4.1 Current pull-request reconciliation — 2026-12-30

The following existing Research OS pull requests were found and must be advanced in place rather than duplicated:

| PR | Existing slice | Current boundary / blocker |
|---|---|---|
| [#226](https://github.com/phakphum12345/Drive-letter/pull/226) | External service-client OpenAPI token binding and per-operation scopes; head `76d84f02091bd63ba149be8b2f8cba79cb82ad36`. | Contract-only. It does not implement route authentication. Its exact-head workflow runs currently conclude `action_required`; no passing CI is established. |
| [#227](https://github.com/phakphum12345/Drive-letter/pull/227) | Agent task-context secret redaction and size bounds; head `2923b6bbab551879e150b19555a29bf26166cb0a`. | A security-hardening slice, not the #166 provider wiring. Targeted test results are reported in the PR body, but exact-head workflows currently conclude `action_required`; no passing CI is established. |
| [#228](https://github.com/phakphum12345/Drive-letter/pull/228) | Service-client routes, authenticated request handling and planned Mission-to-Orchestrator linkage; head `039165b49edbb5f973f61f05f1f2964374b4bee3`. | Not production-accepted. The branch uses a JSON MissionStore separate from the Orchestrator store, with an acknowledged crash window that can leave an orphan planned run. Its current identity adapter derives both `owner_id` and `tenant_id` from the Organization ID; this mapping must be reconciled with an authoritative owner/tenant registry before acceptance. Exact-head workflows currently conclude `action_required`; no passing CI is established. |

All three PR heads are in the external fork `mbogdanov/Drive-letter`. Their workflow runs were created for `pull_request` but ended with `action_required` and no jobs were started in the inspected runs. These results are not PASS and cannot be treated as code validation. Do not merge or enable these paths until the fork workflow approval is resolved, exact-head checks actually execute, and the identity/persistence findings above are closed.

As of the 2026-12-30 reconciliation, the existing DCP branches were advanced non-force to current `main@75b6a8b1d90251c2969e3899a78396e8673fae73`: [#530](https://github.com/phakphum12345/development_control_platform/pull/530) head `02234551eb9359260dff1d3d9f2769704795fd34`, [#531](https://github.com/phakphum12345/development_control_platform/pull/531) head `0393f4e07d51bec2ba247430b18a010f7036e7f9`, and [#374](https://github.com/phakphum12345/development_control_platform/pull/374) head `01cd9dbfb303c84130550a7015365f1ed45312e8`. Direct comparisons against current main report zero commits behind for all three. Fresh exact-head workflows are still running; the Windows runner-acceptance matrix is `SKIPPED` on the inspected Validate Control Plane runs and is not recorded as PASS under this project's acceptance vocabulary. PR #374 also retains the specifically required Issue #327 security review gate.

The DCP consumer [#530](https://github.com/phakphum12345/development_control_platform/pull/530) remains Draft and disabled by default. It must not be wired to the service API until #226/#228, #166/#147, #143/#149 and the relevant security gates are accepted. DCP [#531](https://github.com/phakphum12345/development_control_platform/pull/531) remains Draft and depends on the canonical lifecycle owner [#374](https://github.com/phakphum12345/development_control_platform/pull/374); it must not introduce a parallel task lifecycle.

## 5. Explicit non-duplication and safety rules

- Do not create a new central identity database, tenant store, authorization engine, policy engine, audit ledger, JobStore, queue, scheduler, Runner Registry or Work Playlist state machine.
- Do not create a second Research OS Agent Runtime, model/provider router, provider credential store, usage/cost ledger, memory store or quota/budget engine.
- Do not access another repository's database directly; use versioned APIs and explicit service identity.
- Do not put provider/GitHub/Google credentials in browser state, issues, PRs, source files, artifacts or logs.
- Do not enable the Research OS DCP client while upstream routes/auth, real provider execution, provider qualification and hosted persistence are unaccepted.
- Do not copy VCCC workflow templates into DCP as if they were already active workflows.
- Do not enable Universal Platform process execution without a reviewed adapter, identity/authorization wiring and OS isolation acceptance.
- Calendar and Google Calendar integration remain explicitly out of scope for DCP #245; Calendar owns its API, OAuth, sync, database and MCP.
- No direct main edits, force push, branch-protection bypass, secret changes, production deployment, cloud provisioning or paid resources.
- Status vocabulary is `PASS`, `FAIL`, `SKIPPED`, `UNKNOWN`, `IN_PROGRESS`, `BLOCKED`. Skipped/queued/unknown are never PASS.

## 6. Change protocol

For each integration slice:

`READ → INVENTORY → ANALYZE → PLAN → IMPLEMENT → TEST → SECURITY AUDIT → CREATE/UPDATE PR → CI → REVIEW → MERGE → POST-MERGE VERIFY → NEXT ISSUE`

Use existing parent/child issues and PRs. Create a new issue only when a verified capability gap is not already tracked. Keep each repository's source of truth and branch protection authoritative. Merge is not performed by this documentation change; merge and production enablement remain subject to their existing approval and repository gates.

## 7. Snapshot limitations

- This map is pinned to the source SHAs in the header. It becomes stale when any source branch advances.
- The DCP main inventory file is an earlier snapshot; this map records the later DCP main SHA shown above but does not replace the full route-by-route #231 inventory.
- Research OS service-client documentation and OpenAPI are draft design artifacts until #165/#170 route/auth implementation and exact-head tests are accepted.
- Source paths were inspected through GitHub. This change does not copy code between repositories, invoke provider inference, enroll workers, change credentials, provision cloud resources, or claim end-to-end runtime acceptance.
