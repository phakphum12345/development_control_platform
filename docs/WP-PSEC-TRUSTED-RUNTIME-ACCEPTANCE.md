# WP-PSEC — Trusted Windows Runtime and Process Isolation Acceptance

**Repository:** `phakphum12345/development_control_platform`  
**Main baseline:** `b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
**Candidate branch:** `integration/wp-psec-trusted-runtime-main-b805b4`  
**Status:** CANDIDATE / BLOCKED — no production Terminal enablement.

## Scope

- Resolve the trusted 64-bit Program Files root from the machine HKLM registry, not user-overridable environment variables.
- Pin the base interpreter and PSEC venv to the protected DCP Python runtime.
- Validate `pyvenv.cfg`, base executable, standard library, canonical paths, reparse-point boundaries and denied roots.
- Preserve process-tree containment, explicit handle-based ACL controls, workspace projection and fail-closed cleanup.
- Provide an Owner-run preparation script; it does not execute automatically in CI and does not enable Terminal.

## Historical hosted-run evidence

The previous exact-head candidate ran 112 Windows PSEC regression tests with 5 skips and no failures. Its NTFS handle-relative ACL round-trip and AppContainer effective-access checks passed on the hosted Windows runner.

The PSEC API availability probe returned `BLOCKED`, not PASS:
- `processmodel.dll` was unavailable from the System32 search path.
- Required capabilities `filesystem_deny`, `filesystem_enumerate` and `network_ingress_policy` were missing.
- No supported feature flags or PSEC API version were reported.

The workflow's informational success conclusion must not be interpreted as PSEC acceptance.

## Reconciliation after WP-06 completion (2026-12-03)

This candidate is based directly on protected `main` at `b805b4acad967116d124ed0b8b4ef49e451c4d6a`, which includes the completed WP-06 handle-relative protection work. The PSEC implementation files did not overlap the intervening WP-06 source changes; the candidate changes were reconstructed on this exact main baseline with the PSEC file states and a refreshed documentation baseline. The earlier target-host failure remains valid historical evidence and is not superseded by hosted CI.

The earlier target-host attempt recorded `workspace_read` and `scratch_write` as `PermissionError`; host-profile denial, loopback denial and Job Object descendant checks passed. A new target-host run must use a dedicated non-overlapping acceptance parent and report every required capability. Do not weaken denied roots or move host TEMP to make the harness pass.

## Required target-host acceptance

Tracked in issue #166:
- Run the explicit acceptance harness on a supported Windows host with PSEC API installed.
- Record Windows build, filesystem, API version, support flags and supported/missing feature sets.
- Verify trusted runtime, protected Program Files ACLs, venv/base executable/stdlib boundaries, process-tree containment, workspace/scratch isolation, network policy and fail-closed behavior.
- Inspect the complete machine-readable evidence artifact; all required features must report PASS.
- Re-run exact-head repository checks after any changes.

## Safety

Keep Terminal execution disabled and the production VERIFIED gate blocked until target-host acceptance is a genuine PASS. No live ACL changes, credentials rotation, secrets changes, cloud provisioning, production deployment or activation are authorized by this document.
