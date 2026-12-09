# VRAM Delivery Roadmap

**Version:** 0.1.0-draft | **Parent issue:** #298 | **Inventory:** #299

## Delivery strategy

Ship a small, testable configuration-only vertical slice as soon as possible. Keep the complete selected capability scope on the roadmap, but do not block the MVP on predictive analytics, fleet controls or host mutation. Parallelize only work with stable interfaces; dependent work remains ordered.

## Phase 0 — Inventory and architecture gate

- Refresh exact main SHA and recursive source tree.
- Inventory memory telemetry, config stores, auth/tenant, audit, scheduler, backup/restore, Dashboard, CLI/API, local runner and Research OS boundaries.
- Reconcile open PRs/issues and changed-path overlap.
- Publish source-backed reuse/extend/create/defer matrix and threat/authority decisions.
- Exit: #299 accepted with exact evidence; no duplicate authority proposed.

## Phase 1 — Configuration-only MVP

- VRAM-02: JSON Schema and typed configuration contracts.
- VRAM-03: atomic configuration repository, revision control, presets and config-only backup/restore/rollback.
- VRAM-04: read-only platform capability model and probe contracts.
- VRAM-05: pure validation and deterministic preview planner.
- Exit: schema, persistence, compatibility and preview tests pass; host-side-effect tests prove zero mutations.

## Phase 2 — Shared control surface

- VRAM-06: versioned Core API plus CLI and Dashboard client integration.
- Integrate existing DCP identity, tenant scope, Gateway authorization and audit.
- UI surfaces independently selectable capabilities and clearly separated states.
- Exit: same policy decision across API/CLI/UI; authorization and accessibility tests pass.

## Phase 3 — Monitoring and intelligence

- Physical RAM, memory pressure, OOM evidence and agent health.
- Leak detection through bounded telemetry/trend evidence, not unsupported claims about arbitrary processes.
- SSD health and I/O pressure where reliable platform interfaces exist.
- Exit: freshness, units, confidence, false-positive and resource-overhead acceptance.

## Phase 4 — Policy and optimization

- Workload profiles, application policy and bounded cache management.
- ZRAM/swap/pagefile optimization recommendations and benchmark/cost reporting.
- Recommendations remain preview-only; no host mutation.
- Exit: deterministic recommendation evidence, safety limits and policy tests.

## Phase 5 — Automation and resilience

- Scheduled/adaptive/predictive policy proposals, safe mode, watchdog, emergency stop, tamper detection, recovery points and change approval.
- Reuse existing DCP scheduler/approval/audit services; do not create duplicates.
- Offline mode with explicit cache freshness and conflict semantics.
- Exit: bounded operation model, anti-loop tests, stale/replay protection and human approval.

## Phase 6 — Fleet and platform expansion

- Multi-device management, centralized policy, agent health and cross-platform support expansion.
- Device identity, tenant isolation, per-device scope, policy rollout and drift reporting.
- Exit: cross-tenant/device adversarial tests, offline recovery and supported-platform evidence.

## Phase 7 — Separate host-operations authorization

Any operation that creates/resizes/enables ZRAM, swap, pagefile, alters OS cache, services, kernel settings or process policy is a new work package. It requires a separate explicit user approval after MVP acceptance, threat-model review, least-privilege local agent, local consent, exact preview, backup/recovery, emergency stop, platform acceptance and remote-access safety review. This roadmap does not authorize such changes.

## Dependency policy

- Identity, tenant and Gateway authorization (#232/#234) and verified OIDC issuer/audience/session trust (#248) gate every authenticated shared client and protected VRAM route.
- No route may treat a tenant authorization helper as sufficient until issuer/audience/session verification is enforced at the protected Gateway boundary.
- Backup/restore/audit foundations (#243) gate durable recovery claims.
- Research OS boundary (#245) gates Research OS adapter.
- Dashboard mapping (#242) and UXQA (#252) gate Dashboard acceptance.
- DCP-CEEP v1 gates evidence, review, CI and merge.
- The exact issue graph is tracked in GitHub; this document's sequence is a roadmap, not proof of native dependency edges.
