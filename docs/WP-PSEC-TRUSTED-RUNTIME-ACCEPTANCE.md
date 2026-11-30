# WP-PSEC — Trusted Windows Runtime and Process Isolation Acceptance

**Repository:** `phakphum12345/development_control_platform`  
**Main baseline:** `0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`  
**Candidate branch:** `integration/wp-psec-trusted-runtime-20261130-main148c`  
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

## Required target-host acceptance

Tracked in issue #166:
- Run the explicit acceptance harness on a supported Windows host with PSEC API installed.
- Record Windows build, filesystem, API version, support flags and supported/missing feature sets.
- Verify trusted runtime, protected Program Files ACLs, venv/base executable/stdlib boundaries, process-tree containment, workspace/scratch isolation, network policy and fail-closed behavior.
- Inspect the complete machine-readable evidence artifact; all required features must report PASS.
- Re-run exact-head repository checks after any changes.

## Safety

Keep Terminal execution disabled and the production VERIFIED gate blocked until target-host acceptance is a genuine PASS. No live ACL changes, credentials rotation, secrets changes, cloud provisioning, production deployment or activation are authorized by this document.
