# DCP Test and Acceptance Matrix — Current Baseline

**Baseline:** `main@0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`  
**Date:** 2026-11-30

## Merged WP-00B/C + WP-01 + WP-02

PR #167 head: `9969e5e631b1c90e6c10504bb79295ac9be1edd2`
- Validate Control Plane run `46378710089`: PASS, 1,078 tests, 0 failures.
- Windows dynamic-port launcher integration: PASS.
- Local-first Minimal Emulator run `46378710000`: Linux PASS, Windows Auth Proxy/Gateway PASS.
- Cross-platform Recovery run `46378710267`: Ubuntu PASS, Windows PASS.
- Package run `46378710505`: PASS.
- Inventory artifact `dcp-test-inventory-9969e5e631b1c90e6c10504bb79295ac9be1edd2`, artifact ID `15357841421`.

## Post-merge main verification

Merge commit: `148c8311c57532f4338a9371fc6105f70c4e063f`
- Validate run `46379424313`: PASS, 1,078 tests, 0 failures.
- Local-first run `46379424180`: Linux and Windows PASS.
- Cross-platform Recovery run `46379424540`: Ubuntu and Windows PASS.
- Windows dynamic-port launcher integration: PASS.
- Inventory artifact `dcp-test-inventory-148c8311c57532f4338a9371fc6105f70c4e063f`, artifact ID `15357478340`.
- Pages deploy run `46379424153`: PASS; published `dashboard/` to GitHub Pages.

## Documentation reconciliation

PR #170 head: `060b7bccfe020c52a4d6ccb94922a0cdccb5a99f`
- Validate run `46380132717`: PASS.
- Local-first run `46380132653`: PASS on Linux and Windows.
- Cross-platform Recovery run `46380132574`: PASS on Ubuntu and Windows.
- Merge commit: `0cf72f116fe7deb23561ff6fd6b95e0be94a30b2`.
- Documentation-only change; no additional push workflow was triggered by path filters.

## Current candidate work

| PR | Exact head | Current gate |
|---|---|---|
| #172 WP-06 | `0fb45f8bca7f8d25057a5019d6695e40fe120cc3` | Exact-head checks queued at snapshot time; issue #165 remains a merge blocker. |
| #173 PSEC | `fa7d7aa7443a9f801774235d3589ca25cd1ab5e6` | Exact-head checks queued at snapshot time; hosted probe previously BLOCKED; issue #166 remains open. |

## Skip and blocker policy

- Optional self-hosted Windows runner acceptance is SKIPPED in hosted workflows; it is not evidence of target-host acceptance.
- GitHub-hosted PSEC probe can complete as an informational workflow while the underlying evidence state is BLOCKED. Record the internal state, not just the job conclusion.
- WP-06 handle-relative Windows reparse/path-race proof is not yet complete.
- No production Terminal enablement, cloud provisioning or production VERIFIED transition is claimed.
