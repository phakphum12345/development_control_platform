# VRAM Platform Compatibility Matrix

**Version:** 0.1.0-draft | **Initial targets:** Windows and Linux

## 1. Compatibility vocabulary

- **Detected:** read-only evidence says a component or feature is present.
- **Compatible:** known platform/version/prerequisites satisfy the capability contract.
- **Unsupported:** platform is known not to support the capability.
- **Unknown:** evidence is absent, stale, malformed or inconclusive.
- **Blocked:** capability may be supported but policy, permissions, storage headroom or a safety prerequisite prevents use.
- **Active/effective:** separately observed runtime/effect evidence; never inferred from desired state.

Unknown is fail-closed and must not be presented as supported.

## 2. Initial platform matrix

| Capability | Linux | Windows | MVP behavior |
|---|---|---|---|
| Physical RAM telemetry | Read-only OS telemetry | Read-only OS telemetry | Inventory and implement probe with source/freshness |
| Memory pressure | PSI where available; otherwise supported counters | Platform counters where available | Report unsupported/unknown separately |
| ZRAM | Linux-specific; may also be configured as a swap device | Not applicable | Detect/report ZRAM backing; no setup/change |
| Disk-backed swap | Linux swap devices/files excluding ZRAM-backed devices | Not applicable | Detect only; no create/resize/enable |
| Pagefile | Not applicable | Windows pagefile configuration/status | Detect only; no change |
| SSD health | Device/driver-specific interfaces | Device/provider-specific interfaces | Read-only and capability-gated |
| I/O pressure | Kernel/platform-specific counters | Windows storage/performance counters | Read-only; explicit units |
| Bounded app cache | VRAM-owned process/application cache only | Same abstract contract | Define bounds/eviction contract; no OS cache clearing |
| Agent health | Future local agent | Future local agent | Not part of MVP |
| Cross-platform Core | Shared schema/policy | Shared schema/policy | Portable contracts; adapters remain platform-specific |

The exact probe APIs, OS versions, permission requirements, test runners and supported hardware must be established by #299 and platform acceptance tests. This table is a design target, not a claim of tested support.

## 3. Memory semantics

- Physical RAM is hardware memory; software does not turn SSD capacity into physical RAM.
- Linux ZRAM stores compressed pages in RAM and consumes some physical RAM for metadata/compressed storage. A ZRAM device may itself be configured as swap; classify that backing as ZRAM, not disk-backed swap.
- Linux disk-backed swap uses a disk or storage device/file. Identify backing devices before including it in SSD wear/I/O analysis; do not classify ZRAM-backed swap as disk.
- Windows pagefile is disk-backed virtual memory, not extra physical RAM.
- Memory cache is only counted as reclaimable/free when the source OS metric defines it that way. VRAM-owned cache must be separately measured and bounded.
- Do not sum physical RAM, ZRAM, disk-backed swap and pagefile into a single misleading "RAM total".

## 4. Probe execution boundary

The MVP does not claim remote-device telemetry until a trusted evidence-collection boundary is accepted. A server-side probe reports only the server host; it must never be presented as evidence about a remote endpoint. Any future remote read-only collector must be separately designed with device identity, authenticated evidence provenance, freshness, bounded read-only operations and explicit local trust. It is separate from a privileged apply agent. Until that boundary is accepted, remote capability/telemetry state is UNKNOWN and no caller-supplied claim is trusted.

Every accepted probe result includes platform ID/version, probe version, timestamp, freshness window, capability ID, observed values, units, source API, permission level, confidence and error/reason code. Do not return secrets or raw environment dumps.

Probes must be read-only, bounded in time/output and safe under partial failure. They must not invoke commands that alter settings, install packages, request elevation or start/stop services. If a probe cannot establish facts safely, return UNKNOWN.

## 5. Storage and health guardrails for future optimization

Before any future storage-backed operation, require measured free-space headroom, target-device identity, filesystem support, SSD health evidence where available, I/O pressure, power/reliability context and explicit policy limits. Missing evidence blocks execution. No such execution is authorized by this document.

## 6. Support lifecycle

A platform/capability combination moves through proposed → probed → tested → supported only with source review, automated tests on supported OS images and documented limitations. Host-specific acceptance is separate from hosted CI. Never infer target-host acceptance from unit tests alone.


## 7. Read-only discovery implementation checkpoint — 2026-12-11

The current implementation branch adds deterministic evidence adapters, not host acceptance:

| Platform | Evidence source | Current implementation | Limitations |
|---|---|---|---|
| Linux physical RAM | `/proc/meminfo` | Total, available and used bytes | UNKNOWN if required counters are missing or malformed |
| Linux ZRAM | `/sys/block/zram*/disksize` | Detected device names and configured disk size | No activation, resizing or device writes |
| Linux swap | `/proc/swaps` | Disk-backed device/file entries and byte counts; ZRAM-backed entries excluded | SSD backing remains UNKNOWN until the backing medium is independently verified |
| Linux memory pressure | `/proc/pressure/memory` | `some` and optional `full` pressure windows | UNKNOWN when PSI is absent or malformed |
| Windows physical RAM | `Kernel32!GlobalMemoryStatusEx` | Total and available physical memory | Read-only API call; no process or shell launch |
| Windows pagefile | `GlobalMemoryStatusEx` commit-limit delta | Estimated pagefile capacity only | Not an exact per-file/pagefile configuration inventory; medium confidence |
| SSD health | No approved portable unprivileged source selected | UNKNOWN | No `smartctl`, shell, privileged ioctl or device mutation |

The adapter code is dependency-injected for tests. CI tests use in-memory fixtures and injected Windows status values; they do not execute real host probes. Therefore this checkpoint is **implementation evidence only**, not Windows/Linux host acceptance or a claim that every capability is supported. Actual probe execution requires a reviewed PR and a separately authorized safe test environment. Remote-device evidence remains UNKNOWN until an authenticated, provenance-verified local collector is accepted.
