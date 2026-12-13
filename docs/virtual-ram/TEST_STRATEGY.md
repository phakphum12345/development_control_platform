# VRAM Test and Acceptance Strategy

**Version:** 0.1.0-draft | **Applies to:** configuration-only MVP and later capability phases

## 1. Test layers

1. Schema/contract: valid, invalid, unknown-field, migration and round-trip fixtures.
2. Unit: capability state transitions, validation, presets, policy decisions and deterministic preview.
3. Persistence: atomicity, revision conflicts, crash interruption, bounded history, corruption and restore.
4. Security: authz, tenant/device isolation, CSRF, replay, forged evidence, secret leakage and path traversal.
5. Integration: existing DCP identity, Gateway, audit, config persistence, Dashboard and Research OS contracts.
6. Platform: read-only probe tests on supported Windows/Linux images and target hosts.
7. UI/CLI: client parity, accessibility, error states, responsive behavior and CLI exit codes.
8. Performance: bounded sampling, history, payload, CPU and memory overhead.
9. Regression: no change to SSH, Chrome Remote Desktop, boot, network or existing host configuration in the MVP.

## 2. Mandatory preview purity tests

- Snapshot relevant host configuration before and after preview.
- Mock or instrument all write-capable platform APIs and assert zero calls.
- Assert no subprocess/command execution, elevation prompt, package install, service change, file creation for swap/pagefile or reboot request.
- Assert preview output contains only typed plan/diff/reason codes, not executable commands or arbitrary paths.
- Repeat identical preview inputs and assert identical normalized output.
- Verify stale or forged capability evidence blocks the preview or returns explicit UNKNOWN.

## 3. Configuration and recovery tests

- Strict schema rejects unknown fields, duplicate IDs, invalid enums, negative/out-of-range values and privilege fields.
- Custom preset round-trip preserves all selections and options.
- Concurrent updates with the same expected revision yield one success and one conflict.
- Interrupted persistence never leaves partial/corrupt active config.
- Backup digest and schema are verified before restore.
- Restore creates a new revision and preserves prior history.
- Corrupt, wrong-tenant, wrong-device or incompatible backups are rejected.
- Rollback restores config only; assert no OS state or production DB writes.

## 4. Security tests

- Cross-tenant and cross-device read/write/preview/backup/restore denial.
- Stale session, revoked membership and insufficient scope denial.
- CSRF and rate-limit behavior on mutations.
- Replayed idempotency key and expired approval rejection.
- Forged/stale probe evidence rejection.
- Secret scanning and payload assertions for config/audit.
- Audit integrity and actor/revision/digest linkage.

## 5. Platform acceptance

Each supported OS/version must have:
- exact OS build and architecture;
- probe version and permissions;
- source API and unit definitions;
- fixture-based parser tests;
- read-only behavior evidence;
- unsupported/unknown behavior;
- host test result and limitations.

Hosted CI is not proof of every target-host behavior. Windows/Linux target acceptance is recorded separately. No tests in MVP may modify ZRAM, swap, pagefile, service state or privileged host settings.

## 6. Release gates

- All required tests pass on exact PR head SHA.
- No unresolved review threads or unapproved scope changes.
- Independent review for security-sensitive contracts.
- DCP-CEEP evidence includes base/head SHA, changed paths, test commands/results, CI runs and known gaps.
- Post-merge verification on exact main merge commit.
- Host-operation phases require new approval and new acceptance matrix.


## 7. Evidence trust tests

- Verify canonical HMAC signatures and reject unknown keys, tampering and unknown envelope fields.
- Bind collector key to issuer, collector ID, tenant, device and platform; test cross-scope rejection.
- Reject stale/future timestamps and repeated nonces; fail closed when bounded replay capacity is exhausted.
- Reject unsigned CapabilityEvidence objects at preview ingress.
- Ensure preview evidence digest includes signed envelope provenance.
- Treat the process-local replay registry as insufficient for multi-worker deployment until replaced with an atomic shared store.
