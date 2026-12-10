# DCP Virtual RAM Manager (VRAM)

**Document set:** 0.1.0-draft  
**Parent work:** [#298](https://github.com/phakphum12345/development_control_platform/issues/298)  
**Inventory work:** [#299](https://github.com/phakphum12345/development_control_platform/issues/299)  
**Repository:** `phakphum12345/development_control_platform`  
**Authority:** DCP owns the canonical Core and policy.  
**Status:** Design baseline; not an implementation or host-configuration approval.

## Purpose

VRAM is a cross-platform, configurable memory observability and policy control plane. It provides one canonical DCP-owned contract/Core used by the DCP Dashboard, standalone client, CLI, REST API and Research OS adapter. It must distinguish physical RAM from compressed and disk-backed virtual memory, report platform support honestly, and make every optional capability independently selectable.

## Read these documents

1. [Requirements](REQUIREMENTS.md) — product scope, functional/non-functional requirements and acceptance.
2. [Architecture](ARCHITECTURE.md) — ownership, components, trust boundaries and lifecycle.
3. [Threat model](THREAT_MODEL.md) — threats, controls and security invariants.
4. [Configuration specification](CONFIGURATION_SPEC.md) — versioned configuration and state semantics.
5. [Platform compatibility](PLATFORM_COMPATIBILITY.md) — Windows/Linux capabilities and probe rules.
6. [Interfaces](INTERFACES.md) — API, CLI, UI and adapter contracts.
7. [Roadmap](ROADMAP.md) — dependency-ordered delivery plan.
8. [Test strategy](TEST_STRATEGY.md) — verification matrix and side-effect assertions.
9. [Traceability](TRACEABILITY.md) — requirements to issues, components and evidence.

## Product principles

- **One Core:** DCP owns canonical contracts, policy, compatibility decisions, permissions, audit and lifecycle.
- **Clients, not competing authorities:** UI, CLI, REST, standalone and Research OS are clients/adapters.
- **Optional by design:** non-authority capabilities, interfaces, modes and deployment surfaces can be selected independently. Audit recording and authorization enforcement are mandatory DCP invariants; optional Audit Log View and Permission Management UI preferences cannot disable them.
- **Fail closed:** unknown platform evidence never means supported or enabled.
- **Preview first:** initial delivery is read-only discovery, configuration-only persistence and deterministic preview.
- **No surprise host changes:** actual ZRAM, swap, pagefile, service, package or cache changes are excluded until a separate explicit approval gate.
- **Evidence over claims:** draft/design status is not implementation acceptance; follow DCP-CEEP v1.

## Scope status

The user selected the following capability families for the product roadmap: physical RAM monitoring, Linux ZRAM, Linux disk-backed swap, Windows pagefile, bounded memory cache; manual/automatic/scheduled/adaptive policy modes; preview, configuration backup/rollback, audit and permissions; leak/OOM/pressure intelligence; prediction and workload/application policies; optimization recommendations; emergency stop/watchdog/safe mode/tamper detection/recovery points/change approval; SSD/I/O/performance/cost monitoring; multi-device/central policy/agent health/offline/cross-platform support.

Selection means desired product scope only. It does not assert current host support, runtime availability or permission to perform operations.

## Current baseline and limitations

The initial repository reconnaissance used `main@0f435f8cf97503a1a431920c34fda2434ee30e37`. Preliminary searches did not identify a VRAM Core or ZRAM/pagefile/swapfile adapter. This is not a complete source inventory. Issue #299 owns the exhaustive inventory, exact source references, overlap register and updated baseline. Do not treat this draft as proof that no related implementation exists.

## Delivery boundary

The first usable milestone is a configuration-only MVP: validated versioned configuration, presets, read-only compatibility evidence, pure preview, configuration backup/restore and audit integration. No host mutation, privileged agent, OS command execution, cloud provisioning or deployment is included.

## Automation Center integration

The DCP Universal Automation Center is a client/orchestration surface for VRAM, not a second memory-management Core. Runtime selection, external provider plugins, account authorization and cross-runtime job orchestration are specified in [the Automation Center documentation](../automation-center/README.md). The VRAM-specific ownership and safety boundary is documented in [VRAM integration boundary](../automation-center/VRAM_INTEGRATION.md). VRAM issues #302–#304 remain independently gated; this link does not authorize host memory changes or imply those issues are complete.
