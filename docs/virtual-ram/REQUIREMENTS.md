# VRAM Product Requirements

**Version:** 0.1.0-draft | **Status:** Design baseline | **Issue:** #298

## 1. Goals

- Provide one portable memory-management Core owned by DCP.
- Present truthful, platform-specific memory telemetry and capability support.
- Allow every selected feature, interface, mode and deployment surface to be independently configured.
- Produce deterministic, side-effect-free previews before any future host operation.
- Reuse DCP identity, authorization, audit, configuration and Dashboard infrastructure where source inventory confirms the correct extension points.
- Deliver a useful configuration-only MVP before advanced automation and fleet features.

## 2. Non-goals for the initial MVP

- Increasing physical RAM or promising RAM-equivalent performance from disk.
- Applying ZRAM, swap, pagefile, cache, kernel, service, package or OS settings.
- Installing drivers, kernel modules, daemons or privileged agents.
- Running memory-management commands from DCP server/cloud processes.
- Autonomous policy execution, scheduling, predictive remediation or fleet-wide writes.
- Production deployment, cloud provisioning or changing the user's Ubuntu/Windows host.

## 3. Selected capability catalogue

Each capability has a stable identifier, independent desired-state setting and explicit support/effective-state reporting.

| Group | Capability | Initial delivery |
|---|---|---|
| Core monitoring | Physical RAM monitor | Read-only telemetry after inventory |
| Linux memory | ZRAM | Discover/report; no configure/apply |
| Linux memory | Disk-backed swap | Discover/report; no create/resize/enable |
| Windows memory | Pagefile | Discover/report; no change |
| Cache | Bounded memory cache | Contract and metrics first; no OS cache clearing |
| Intelligence | Memory leak detection | Define evidence and confidence; later |
| Intelligence | OOM detection | Event/telemetry correlation; later |
| Intelligence | Memory pressure analysis | Read-only pressure model; later |
| Intelligence | Predictive management | Offline recommendation first; later |
| Optimization | Workload profiles | Configuration model; later |
| Optimization | Application memory policy | Policy contract; no process control initially |
| Optimization | ZRAM optimization | Recommendation/preview only |
| Optimization | Swap/pagefile optimization | Recommendation/preview only |
| Optimization | Cache management | Bounded application cache contract; later |
| Safety | Emergency stop | Local operation gate design; later |
| Safety | Watchdog | Health/lease contract; later |
| Safety | Safe mode | Fail-closed policy profile |
| Safety | Tamper detection | Integrity signals and audit; later |
| Safety | Recovery points | Configuration-only initially |
| Safety | Change approval | DCP authorization/approval integration |
| Monitoring | SSD health | Read-only supported telemetry; later |
| Monitoring | I/O pressure | Read-only supported telemetry; later |
| Monitoring | Performance benchmark | Controlled non-destructive benchmark; later |
| Monitoring | Resource cost control | Quotas/budgets for VRAM-owned work; later |
| Platform/fleet | Multi-device management | Device identity and per-device scope; later |
| Platform/fleet | Centralized policy | Versioned policy distribution; later |
| Platform/fleet | Agent health | Read-only agent heartbeat/status; later |
| Platform/fleet | Offline mode | Local cached read-only operation; later |
| Platform/fleet | Cross-platform compatibility | Capability contract across Windows/Linux first |

Selected product surfaces and modes:

- Deployment: Stand-alone Application, Research OS Integration, DCP Control Panel, Universal Core.
- Interfaces: Graphical UI, CLI, REST API, Automatic Control interface.
- Modes: Manual, Automatic, Scheduled, Adaptive.
- Governance UI preferences: Preview Before Apply, Backup Configuration, Rollback, Audit Log View, Permission Management UI.

These selections control optional user-facing views/preferences only. DCP authorization checks and mandatory audit recording are always enforced for protected operations and cannot be disabled by VRAM configuration. Automatic Control as an interface/mode does not authorize automatic host mutation.

## 4. Functional requirements

- **FR-001 Core ownership:** exactly one canonical VRAM Core and configuration authority in DCP.
- **FR-002 Client parity:** all clients call the same versioned contracts and policy checks.
- **FR-003 Capability registry:** stable IDs, platform, evidence, availability, compatibility, desired state and effective state.
- **FR-004 State separation:** distinguish desired, detected, compatible, configured, active and effective; never collapse them into a single enabled flag.
- **FR-005 Config validation:** reject unknown fields, invalid enums/ranges, unsupported combinations and privilege-bearing fields.
- **FR-006 Presets:** support Custom and future named presets without schema forks; preserve user choices on round-trip.
- **FR-007 Compatibility discovery:** read-only platform probes; unknown evidence fails closed.
- **FR-008 Preview:** deterministic typed plan and exact diff; no host side effects.
- **FR-009 Config persistence:** atomic write, revision checks, migration and bounded history.
- **FR-010 Recovery:** backup/restore/rollback of VRAM configuration only in MVP.
- **FR-011 Authorization:** UI, CLI and REST always enforce DCP's canonical identity, tenant, permission and policy decisions; no VRAM setting can disable authorization.
- **FR-012 Audit:** mandatory protected-operation audit remains enforced by DCP; the selected Audit Log View preference only controls optional visibility, not recording.
- **FR-013 Platform semantics:** report ZRAM (including ZRAM-backed swap) as compressed physical-RAM-backed storage; distinguish it from disk-backed Linux swap and Windows pagefile; do not claim these add physical RAM.
- **FR-014 Fail-safe modes:** unsupported/unknown, stale, corrupt or unauthorized state blocks any future apply path.
- **FR-015 Observability:** telemetry freshness, units, source and confidence are explicit.
- **FR-016 Research OS integration:** Research OS consumes DCP contracts; it does not own a competing Core or policy.
- **FR-017 Optionality:** users can independently select, deselect, configure and later re-enable supported non-authority features.
- **FR-018 Explicit future apply gate:** host mutation is a separate work package and requires separate owner approval.

## 5. Non-functional requirements

- Security: least privilege, authenticated clients, tenant isolation, auditability, fail-closed behavior.
- Reliability: atomic persistence, optimistic concurrency, crash-safe recovery and idempotent requests.
- Portability: no platform-specific assumptions in the canonical config contract; adapters report actual capability.
- Performance: bounded telemetry, bounded history, explicit sampling intervals and resource budgets.
- Privacy: collect minimum necessary process/device information; redact identifiers where feasible.
- Accessibility: keyboard operability, screen-reader labels, contrast and responsive layouts.
- Maintainability: stable IDs, schema versioning, migration fixtures and contract tests.
- Explainability: every recommendation includes evidence, confidence, constraints and a reason.

## 6. Acceptance for the configuration-only MVP

- Schema and typed models validate positive and negative fixtures.
- Custom configuration round-trips without loss and rejects unknown fields.
- Compatibility probes are read-only and label unknown separately from unsupported.
- Preview is deterministic and produces no host, filesystem, service, package or privilege changes.
- Config backup/restore returns the exact revision and digest; corruption and concurrent update tests pass.
- Shared authorization/audit decisions are identical across supported clients.
- All selected features have a traceable disposition: implemented, deferred, unsupported or unknown.
- CI passes on the exact PR head; independent review and DCP-CEEP gates are met.
- No real host memory setting is changed.
