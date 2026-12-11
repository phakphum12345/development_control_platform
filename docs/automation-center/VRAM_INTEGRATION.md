# Virtual RAM Manager Integration Boundary

## 1. Purpose

The Automation Center may display VRAM status and coordinate approved VRAM workflows, but it does not own memory policy, memory configuration, compatibility decisions or host-memory operations. The canonical VRAM Core remains owned by DCP under [#298](https://github.com/phakphum12345/development_control_platform/issues/298).

## 2. Ownership

- VRAM Core owns versioned memory configuration, capability semantics, validation, preview, memory policy and VRAM-specific audit details.
- Automation Center owns job orchestration, runtime selection, plugin catalog, provider connections and cross-domain job evidence.
- Local Agent owns only the explicitly accepted local probe/operation boundary; it does not become a second VRAM Core.
- Research OS is a client/integration and retains its own domain authority.
- DCP Gateway, identity, tenant authorization, audit and job lifecycle remain shared DCP services.

## 3. Integration pattern

1. Automation Center resolves the caller's verified identity and tenant.
2. It checks authorization to view or request a VRAM operation.
3. It calls the versioned VRAM Core API, not a database table or platform command.
4. VRAM validates configuration and capability evidence and returns a typed preview.
5. Automation Center displays the preview and required approvals.
6. If a future separately approved VRAM apply work package exists, Automation Center may dispatch only the accepted VRAM operation through its defined Local Agent boundary.
7. Both domains emit correlated audit/evidence references without duplicating authority.

## 4. Current VRAM dependency map

- #298 — VRAM product parent and safety boundary.
- #299 — inventory, closed; recheck source evidence as main evolves.
- #301 — configuration schema/Core contract, closed through PR #305.
- #302 — isolated configuration repository and config-only recovery, open.
- #303 — read-only cross-platform capability discovery, open.
- #304 — deterministic side-effect-free preview, open.
- #232/#234 — identity and Gateway authorization prerequisites.
- #243 — backup/restore and operations boundary.
- #245 — Research OS integration boundary.
- #242/#252 — Dashboard mapping and UX/accessibility acceptance.

Automation Center implementation must not mark VRAM #302–#304 complete or bypass their issue-specific gates.

## 5. Safety boundaries

- Physical RAM is monitored, not enlarged by software.
- Linux ZRAM consumes physical RAM; it is not SSD-backed RAM.
- Linux swap and Windows pagefile are disk-backed virtual memory.
- Read-only discovery and preview are the initial scope.
- No ZRAM, swap, pagefile, cache, kernel, service, package or OS setting mutation is authorized by Automation Center documentation.
- A selected VRAM capability is not active or supported by implication.
- Unknown host evidence fails closed.
- Any future host apply feature requires a distinct VRAM work package, platform-specific acceptance, explicit owner approval and verified rollback/recovery plan.

## 6. Integration acceptance

- No duplicate VRAM configuration or memory policy store.
- No direct cross-domain database access.
- Authorization and audit apply to both UI and API callers.
- Preview remains pure and deterministic.
- Automation Center cannot invoke privileged host operations without the separate VRAM apply gate.
- Research OS consumes published VRAM contracts only.
