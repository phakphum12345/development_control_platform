# DCP Architecture and Dependency Map — 2026-11-30 Baseline

> Historical baseline snapshot: this document is pinned to `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051` as inspected on 2026-11-30. Current main subsequently advanced to `249560f1b8a63c1c7f50609149898453afe43eb5` with the RCEP planning merge; this snapshot is not a claim about the latest main state.


**Baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Date:** 2026-11-30  
**Architecture record:** `UNIFIED-BACKEND-MULTI-ACCOUNT-ARCHITECTURE.md`  
**Product specification:** [DCP Master Product Specification](DCP-MASTER-PRODUCT-SPECIFICATION.md).

## 1. Product architecture

DCP is a shared development/application control plane. The target architecture is organized as:

1. **Control Plane:** identity, tenant membership, authorization, policy, audit, events and capability registry.
2. **Workspace & Project Domain:** persistent workspaces, project registry, source snapshots, files, branches and environments.
3. **Development Studio:** Visual App Studio, Code Studio, AI Development, Design System and Backend/Data Studio.
4. **Execution Plane:** framework/target registry, device/environment registry, Runner registry/scheduler, jobs and curated Terminal.
5. **Build/Test/Preview:** adapters, artifact store, authenticated preview, browser testing and acceptance evidence.
6. **Application Control:** app registry/adoption, device agent, typed operations, lifecycle reconciliation and audit.
7. **Release/Deployment:** approvals, integrity, provenance, signing, target adapters, health and rollback.
8. **Operations:** monitoring, backup, recovery, notifications, documentation and extensions.

This is the product target. Several modules remain PLANNED or PARTIAL; see the Capability Catalog.

## 2. Current source architecture

- Browser Dashboard: `dashboard/index.html`.
- Browser session boundary: `tools/local_auth_proxy.py`.
- Gateway/API and domain orchestration: `tools/cloud_gateway/server.py`, `service.py`.
- Durable jobs/checkpoints: `tools/cloud_gateway/job_control.py`, `store.py`, `scheduler.py`.
- Runner registry/providers: `runner_registry.py`, `runner_bootstrap.py`, `runner_cleanup.py`, `provider_router.py`, Azure/Orka adapters.
- Local Runner: `tools/local_runner_agent/`.
- Build/runtime/preview: `web_build.py`, `execution.py`, `pipeline.py`, `runtime.py`, `preview.py`, `browser_test.py`.
- Terminal: catalog, grants, authorization, executor and isolation modules.
- Protected bootstrap: `tools/protected_bootstrap_transaction.py`, Windows handle-relative file operations.
- Document workflow: `tools/document_workflow/`.
- MCP: `tools/mcp_engine/`.

## 3. Trust and authority boundaries

- Dashboard is not an authorization boundary; every privileged operation is re-authorized server-side.
- Local Auth Proxy owns browser session/CSRF and signed proxy identity boundaries.
- Gateway owns job, Runner and control-plane lifecycle state.
- Runner credentials are distinct from human identity/session credentials.
- Runner is an executor/observer, not an identity or policy authority.
- Imported project content is not trusted for execution by virtue of being registered.
- Research OS Friend remains authority for Ollama/Gemini provider selection, AI usage/cost and AI policy.
- Virtual Cloud Control Center remains a client/adapter; DCP does not absorb its domain authority.
- Calendar and other applications retain separate domain APIs/databases.
- Application Control agent (future) is a constrained executor; browser clients never connect directly to an enrolled PC agent.

## 4. Current dependency flow

1. Browser → Local Auth Proxy → Gateway.
2. Gateway → durable job store/scheduler → authorized Runner lease.
3. Local Runner → immutable source snapshot → build/test → artifact store.
4. Preview Proxy → authenticated, owner/job-bound static runtime.
5. Future App Control API → tenant/principal/app grant → typed operation → outbound authenticated PC agent → approved adapter.
6. Shared DCP identity → application-specific domain APIs; do not directly access another application's database.

## 5. Deployment boundary

Local-first is default. Private Cloud and Optional Cloud require explicit policy, authorization, budget/quota and provider readiness. No automatic fallback or paid provisioning.

GitHub Pages publishes static Dashboard assets only. It does not deploy Gateway, Local Auth Proxy, Runner services, cloud control plane or application domain databases.

## 6. Current architecture blockers

- PSEC target-host native API/isolation acceptance: issue #166; Terminal remains blocked.
- UB-02 tenant/principal enforcement and cross-tenant isolation: issue #174.
- Application Control runtime API, persistence, agent and UI: Draft PRs #180/#181 cover plan/schema only.
- PR #172 is a stale WP-06 integration candidate; PR #179 merged the bounded protected-bootstrap implementation and target-host acceptance.
- Full persistent Workspace, Visual App Studio, concurrent collaboration, app database builder and product deployment workflow remain planned/partial.
