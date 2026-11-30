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
