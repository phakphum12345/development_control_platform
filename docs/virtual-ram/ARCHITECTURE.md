# VRAM Architecture and Authority Model

**Version:** 0.1.0-draft | **Owner:** DCP | **Parent:** #298

## 1. Architecture decision

DCP is the sole owner of the canonical Virtual RAM Core, configuration schema, capability registry, policy evaluation, compatibility semantics, authorization integration, audit lifecycle and API versioning. The Standalone UI, DCP Dashboard, CLI, REST clients and Research OS integration are clients/adapters. None may create a second Core, scheduler, identity store, permission engine or audit authority.

## 2. Logical components

1. **Client surfaces:** DCP Dashboard, optional standalone graphical client, CLI and Research OS adapter.
2. **Authenticated interface layer:** versioned REST contracts, request validation, authentication, CSRF where applicable, rate limits and tenant/resource authorization.
3. **VRAM Core (DCP):** configuration validation, capability registry, policy evaluation, preset handling, preview planner, state model and lifecycle orchestration.
4. **Persistence adapter:** atomic versioned configuration storage, bounded revision history and configuration-only backup/restore. Reuse an existing DCP store only after #299 confirms ownership, transaction and lifecycle boundaries.
5. **Telemetry/capability adapters:** read-only probes may report only the host on which they execute. The MVP does not claim remote-device telemetry; remote capability state remains UNKNOWN until a trusted, authenticated, provenance-verified read-only collector is separately designed and accepted. No probe receives write authority.
6. **Future local host agent:** separate trust domain, not part of the cloud/control-plane process. It is deferred and cannot be activated by the MVP.
7. **Audit integration:** use the existing DCP audit/event contract after source inventory confirms the authoritative sink.

## 3. Authority matrix

| Actor/component | May do | Must not do |
|---|---|---|
| DCP Core | Validate config, evaluate policy, create preview, record decisions | Execute OS memory commands |
| Dashboard / standalone UI | Read state, submit typed config/preview requests | Bypass Core or assert effective state |
| CLI | Invoke the same authenticated/versioned APIs | Invoke privileged adapter directly |
| REST API | Validate and authorize client requests | Trust caller-supplied role/device capability |
| Read-only host probe | Read facts only from its own explicitly scoped host and return provenance-bearing evidence | Claim remote-device state without a trusted collector; change host configuration or elevate |
| Research OS adapter | Translate and consume DCP contracts | Own memory policy, duplicate Core or write DCP internals |
| Future local agent | Only separately approved local actions under narrow scope | Accept arbitrary shell commands or cloud-originated ambient authority |

## 4. Data flow

1. Client authenticates through existing DCP identity/session path.
2. DCP resolves current principal, tenant and permissions from authoritative sources; client-provided identity claims are not authoritative.
3. Client reads current VRAM config and platform capability evidence.
4. Core validates config against schema, revision, policy and evidence freshness.
5. Preview planner produces a deterministic typed plan/diff and explicit blockers.
6. Client displays preview; user may save configuration only if authorized.
7. Core persists config atomically with revision check and emits audit event.
8. Any future host operation requires a separate approved local execution workflow; no path is provided by this design.

## 5. Canonical state model

For every capability, track independent fields:
- desired: user-selected intent;
- detected: probe observed a relevant component;
- compatible: platform/version/prerequisite assessment;
- configured: desired configuration persisted;
- active: platform reports the feature running;
- effective: measured/confirmed behavior is in effect;
- evidence: source, timestamp, freshness, version and confidence;
- blockers: typed reasons preventing support or activation.

A selected checkbox only updates desired state. It must never imply detected, compatible, active or effective.

## 6. Deployment model

- **Universal Core:** portable contracts and policy abstractions; platform-specific code remains in adapters.
- **DCP Control Panel:** native Dashboard route using existing navigation and authorization patterns.
- **Standalone Application:** optional client of the same DCP Core/API; no forked policy engine.
- **Research OS:** integration adapter; DCP owns VRAM domain authority.
- **CLI and REST:** alternate clients with identical policy and audit behavior.

## 7. Operational boundaries

MVP is read-only with respect to the host. Config persistence affects only VRAM's own configuration namespace. No system swap file creation, pagefile changes, ZRAM setup, service management, package install, kernel action, privilege request, reboot or cloud resource creation.

The future local agent, if ever approved, must use explicit device enrollment, least privilege, typed operations, bounded allowlists, local consent, expiring authorization, idempotency, audit provenance, kill switch and rollback/recovery design. It must not expose an arbitrary shell.

## 8. Decisions pending source inventory

Issue #299 must confirm the exact existing extension points for:
- identity, tenant resolution, Gateway/Proxy auth and CSRF;
- audit/event sink and retention;
- configuration persistence, schema validation and optimistic concurrency;
- scheduler ownership (reuse only; do not create a second scheduler);
- Dashboard route/navigation and accessibility patterns;
- local read-only diagnostic/agent boundaries;
- Research OS cross-repository integration and versioning;
- backup/restore lifecycle and isolation from production DB backup.

No implementation path should be selected solely from these draft abstractions when source evidence contradicts them.
