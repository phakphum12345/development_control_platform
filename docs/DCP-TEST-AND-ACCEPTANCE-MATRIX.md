# DCP Test and Acceptance Matrix — 2026-11-30 Baseline

> Historical baseline snapshot: this document is pinned to `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051` as inspected on 2026-11-30. Current main subsequently advanced to `249560f1b8a63c1c7f50609149898453afe43eb5` with the RCEP planning merge; this snapshot is not a claim about the latest main state.


**Baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Date:** 2026-11-30  
**Status:** Core main CI passed; product-wide acceptance remains incomplete.

## 1. Exact-main workflow runs

| Workflow | Run | Job results | Interpretation |
|---|---:|---|---|
| Validate Control Plane | [46440709425](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709425) | `validate` PASS; WP-06 native Windows handle-relative tests PASS; Windows dynamic-port launcher integration PASS; optional Windows Runner acceptance SKIPPED | Required hosted checks pass; SKIPPED is not target-host PASS |
| Local-first Minimal Emulator | [46440709322](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709322) | Linux Minimal Emulator PASS; Windows 11 local Auth Proxy + Gateway E2E PASS | Hosted emulator/integration acceptance |
| Cross-platform Recovery | [46440709469](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709469) | Ubuntu recovery PASS; Windows recovery PASS | Hosted recovery suite |
| Windows PSEC API Availability Probe | [46440709358](https://github.com/phakphum12345/development_control_platform/actions/runs/46440709358) | Job conclusion success | Informational probe only; internal capability result remains BLOCKED, not target-host acceptance |

All runs above are tied to exact main SHA `911ce6147e7c08a6e782bbb85ee8a90e91a99051`.

## 2. Active required checks

Ruleset `protect-main-required-ci` requires:
- `validate`
- `Linux Minimal Emulator (Gateway + health + safe defaults)`
- `Windows dynamic-port launcher integration`
- `Windows 11 local Auth Proxy + Gateway end-to-end`

Strict status freshness is enabled. No bypass actors are configured. Cross-platform Recovery is an additional project gate.

## 3. WP-06 exact-head acceptance

Merged PR #179 head: `514dbf88c90beaa366d2e93bfb4d23e23d322a64`.

- Four required contexts PASS.
- Native Windows handle-relative regression: 37 tests PASS.
- Target host: Windows 11 ProfessionalEducation build 10.0.26300, Python 3.12.10, NTFS.
- Harness exit code 0; synthetic transaction/readback, reparse negative, hardlink negative and cleanup PASS.
- Evidence SHA-256: `A7129663ECB86CCF3210F7B9203D0B229DDD7BA953993548D6F97B224561D1CF`.

Limitations: Windows Runner acceptance SKIPPED; AppContainer effective access NOT_TESTED; bounded test fixture does not prove every attacker schedule or every power-loss scenario. No real credentials or production state were used.

## 4. Current candidate PR checks

| PR | Exact head | Workflow snapshot | Acceptance boundary |
|---|---|---|---|
| #172 WP-06 integration | `0fb45f8bca7f8d25057a5019d6695e40fe120cc3` | Validate, Local-first and Recovery success | Based on old main; mergeable=false; reconcile against merged #179 |
| #173 PSEC trusted runtime | `6aad49d04f6d5ddc734687a34dce356cf16384bd` | Validate, Local-first, Recovery and hosted PSEC probe success | Issue #166 target-host acceptance remains BLOCKED |
| #180 Application Control plan | `4dba10de27e1062ae7a08bec658ec7b6953da245` | Validate, Local-first and Recovery success | Documentation only |
| #181 Application Control schema | `3665a75598f3e6626bb36aee14b58f481993ee94` | Validate, Local-first and Recovery success | Schema/tests only; no runtime API, agent or UI |

These PR workflow results are exact-head CI snapshots, not production acceptance or approval to merge.

## 5. Product acceptance still required

- Workspace create/open/resume and member permissions.
- Project create/import → immutable snapshot → build → test → preview.
- Visual App Studio drag/drop, page/tab transfer, responsive preview and UI↔code synchronization.
- AI proposal → diff → approval → apply → test.
- Real concurrent multi-account editing and cross-tenant isolation.
- Framework/SDK/Runner capability matrix on supported targets.
- Terminal PSEC target-host acceptance and OS isolation.
- Application Control installed-app discovery, explicit adoption, typed operations, agent, authorization and Windows E2E.
- Internal and external application deployment, integrity/provenance, monitoring and rollback.
- Whole Workspace/project/database backup and restore.
- Offline and multi-device reconnect/conflict acceptance.

## 6. Skip and blocker policy

- SKIPPED is not PASS.
- A successful informational workflow can report an underlying BLOCKED capability.
- A source AST count is not a runtime collection count.
- A GitHub-hosted runner is not the user's target host.
- A Pages deployment is not backend deployment.
- A schema test is not runtime authorization.
- A green CI result is not product-wide end-to-end acceptance.
