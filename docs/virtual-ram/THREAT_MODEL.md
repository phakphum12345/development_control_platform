# VRAM Threat Model

**Version:** 0.1.0-draft | **Scope:** configuration-only MVP and future extension boundary

## 1. Assets

- VRAM configuration, presets, revisions and backups.
- Device capability and telemetry evidence.
- User identity, tenant membership, roles, approvals and session context.
- Audit events and decision provenance.
- Future local-agent credentials, leases and operation authority (not implemented).
- Availability and integrity of the host OS, RAM, swap, pagefile, SSD and remote access.

## 2. Trust boundaries

- Browser/CLI/Research OS client to DCP authenticated API.
- DCP API to Core and persistence.
- DCP control plane to read-only host probe.
- Future DCP service to local agent (separate, deferred boundary).
- Tenant/device scope boundaries.
- Configuration backup/restore boundary versus production database and user data.

## 3. Threats and required controls

| Threat | Impact | Required control |
|---|---|---|
| Forged identity, role or tenant claims | Cross-user/device access | Resolve identity and current membership from authoritative DCP stores; ignore caller authority claims |
| Unauthorized config write | Policy tampering | Shared authz checks, CSRF protection, scope validation and audit |
| Stale concurrent update | Lost configuration | Optimistic revision checks and atomic persistence |
| Malformed/unknown config fields | Unsafe behavior or downgrade | Strict schema, unknown-field rejection and explicit migrations |
| Forged capability report | Unsupported operation appears safe | Probe provenance, freshness, schema validation and fail-closed trust |
| Path traversal or unsafe storage target | Data overwrite or disk exhaustion | No arbitrary paths in MVP; canonical bounded storage roots if introduced later |
| Preview/apply confusion | Accidental host mutation | Typed preview-only plan; no executable command payload; separate apply authorization |
| Secret leakage in logs/config | Credential compromise | Secret-free schemas, redaction, bounded audit fields and negative tests |
| Tenant/device IDOR | Cross-tenant data exposure | Resource-scoped authorization on every operation; adversarial cross-tenant tests |
| Replay or stale approval | Unauthorized future operation | Expiring, scoped, one-time approval bound to actor/device/revision/plan digest |
| Compromised local agent | Host damage | Separate trust domain, least privilege, allowlisted typed operations, local approval and kill switch |
| OOM or memory pressure | Host unavailability | MVP does not apply host changes; future operations need safe bounds and emergency stop |
| SSD wear or disk exhaustion | Data loss/performance loss | Read-only telemetry initially; future storage budgets, health/headroom checks and abort thresholds |
| Watchdog/automation loop | Repeated destructive changes | Bounded retries, idempotency, circuit breaker, human approval and no autonomous writes initially |
| Tampered audit history | Loss of accountability | Reuse authoritative append-only/tamper-evident DCP audit facilities after inventory |

## 4. Safety invariants

1. DCP cloud/control-plane code never executes OS memory commands.
2. No host write operation is reachable in the MVP.
3. Unknown platform or capability evidence is not compatible.
4. A selected feature is not considered active.
5. No secret, token, private key, password or recovery code is stored in VRAM configuration or audit.
6. Config backup/rollback never restores OS state, production DB state or user data.
7. UI, CLI and REST cannot bypass Core policy.
8. Research OS cannot grant itself DCP permissions or become VRAM policy authority.
9. No arbitrary shell, command string, executable path or privileged flag appears in the preview contract.
10. Emergency stop and watchdog are not advertised as operational until tested at the local execution boundary.

## 5. Security verification

- Negative schema tests for extra properties, privilege fields, unsafe paths and invalid platform claims.
- Cross-tenant/device access denial for read, write, backup, restore and preview.
- Stale revision, replay, duplicate request and concurrent update tests.
- Secret scanning and assertions that audit/config payloads contain no credentials.
- Preview purity tests that mock all write-capable OS APIs and assert zero calls.
- Tampered/stale/forged probe evidence tests.
- Corrupt backup and rollback recovery tests.
- Threat-model review before any separate host-operation work package.

## 6. Residual risks and status

This is a design threat model, not a completed security assessment. Exact route controls, audit sinks, stores, local agent capabilities and deployment boundaries must be validated against source in #299. Host-apply threats remain out of MVP scope and require a new approval and security review.
