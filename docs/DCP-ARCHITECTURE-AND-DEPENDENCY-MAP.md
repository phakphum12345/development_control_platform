# DCP Architecture and Dependency Map — Current Baseline

**Baseline:** `main@0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`  
**Date:** 2026-11-30  
**Architecture decision record:** `UNIFIED-BACKEND-MULTI-ACCOUNT-ARCHITECTURE.md`

## Control-plane boundaries

- DCP is the shared identity, authorization, audit and Runner/control-plane substrate.
- Research OS Friend remains the authority for Ollama/Gemini provider selection, AI usage/cost and AI policy.
- Virtual Cloud Control Center remains a client/adapter; it does not become the domain authority for Research OS or Calendar.
- Calendar and other applications retain separate domain APIs and databases even when they consume shared DCP identity.
- Platform-global provisioning, budgets, Key Vault, Terminal and host-local administration remain Owner-gated.

## Current dependency flow

1. Browser Dashboard -> Local Auth Proxy -> Gateway/API.
2. Gateway -> job/control stores -> authorized Runner lease and lifecycle operations.
3. Local Runner bootstrap -> protected Runner credentials + Gateway settings pair transaction (WP-06 candidate, PR #172).
4. PSEC trusted Python runtime -> process/workspace isolation controls (PR #173; target-host acceptance blocked).
5. Shared identity -> per-application domain API/database adapters (UB-02 implementation not yet verified; issue #174).

## Deployment boundary

GitHub Pages publishes only static `dashboard/` assets. It does not publish Gateway, Local Auth Proxy, Runner services, cloud control plane or application domain databases. The local-first emulator and hosted integration workflows are test/acceptance environments, not production deployment evidence.

## Current blockers

- WP-06 Windows handle-relative path/reparse-race proof: issue #165.
- PSEC target-host native API and isolation evidence: issue #166.
- Multi-account admission, membership, resource ownership and cross-tenant isolation: issue #174.
- Current repository inventory and requirements traceability are refreshed in this document set; implementation status must be updated only from new exact-head evidence.


## 2026-12-04 dependency reconciliation

Current exact main SHA: `b805b4acad967116d124ed0b8b4ef49e451c4d6a`. The previous map baseline is historical. The current program dependency graph is maintained in [DCP Master WBS and Dependency Graph](DCP-MASTER-WBS-DEPENDENCY-GRAPH.md).

Critical order: source inventory (#231) → identity contract integration (#232) → tenant-scoped stores (#233) → Gateway/Proxy authorization (#234) → adversarial HTTP (#235) and concurrency (#236). Windows protected bootstrap (#237) and PSEC (#238) are independent host gates; Runner authority (#239) and OS isolation (#240) depend on the relevant security foundations. Import/build/test (#241) and Dashboard acceptance (#242) depend on server-side auth and Runner/isolation. Operations (#243), release security (#244), and cross-repository adapters (#245) feed final audit (#246).

Open PR candidates are not dependency completion. In particular #222–#224 must be refreshed after predecessor integration. Historical PR #211/#214/#217 and prior identity PRs #183–#203 must be reconciled rather than merged wholesale.


## Current delivery checkpoint — 2026-12-04

The latest main SHA is `a2213b3d6bb4ee23abe19040c7b00fddd3447127`. The active execution path starts at WP00-A #231, then identity/tenant integration #232, scoped stores #233 and Gateway/Proxy authorization #234. The read-only DCP Automation Controller is merged but does not execute tasks. See [master WBS](DCP-MASTER-WBS-DEPENDENCY-GRAPH.md) and [current-main audit](DCP-CURRENT-MAIN-AUDIT-2026-12-04.md) for current evidence.
