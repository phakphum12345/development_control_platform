# WP-06 Windows NTFS Target-host Acceptance

**Status:** Exact-head target-host acceptance passed for main `9954d825a72c7104a91a27b1ce085b70077e4422` on 2026-12-31 (see recorded evidence below). Re-run whenever the protected-state code changes.  
**Applies to:** PR #179, handle-relative protected bootstrap state  
**Safety:** Disposable fixture only; synthetic values only; never point this harness at the real DCP state directory.

## Purpose

GitHub-hosted Windows CI proves that the implementation and regression suite work in that hosted environment. It does not prove the user's supported Windows host, its NTFS volume, ACL configuration, or local policy. This harness collects host metadata and exercises the actual WP-06 transaction code on a disposable directory on the target host.

## Preconditions

- Windows 10/11 or a supported Windows Server release, x64.
- The acceptance parent must already exist on an NTFS volume.
- Use a directory outside `USERPROFILE`, `PROGRAMDATA`, `PUBLIC`, the system temporary directory, and `%SYSTEMROOT%\Temp`.
- Run as the normal intended DCP owner account. Do not elevate merely to make a test pass.
- Do not use the actual DCP protected-state directory. The harness creates and removes only a uniquely named `dcp-wp06-acceptance-*` child directory.
- Python 3.12 and the repository's Windows test dependencies are required.
- The reparse negative test requires the host to permit creation of a disposable file symlink. If local policy blocks this, the run is not accepted; do not weaken the test.

## Run from the exact PR head

Open PowerShell in a clean clone or worktree of PR #179. Do not switch branches in a worktree containing user changes. Fetch and fast-forward only after confirming the worktree is clean:

```powershell
$ErrorActionPreference = "Stop"
git status --short
git fetch origin
git rev-parse HEAD
git rev-parse origin/security/wp06-handle-relative-shortname-fix-20261130
```

Confirm the checked-out commit equals the PR head before running. The harness reads the exact checkout SHA using `git rev-parse HEAD`; it does not trust `DCP_REPOSITORY_HEAD` or `GITHUB_SHA`.

Set an existing, dedicated NTFS directory outside the denied roots. Example only:

```powershell
$acceptanceParent = "D:\DCP-Acceptance"
if (-not (Test-Path -LiteralPath $acceptanceParent -PathType Container)) {
    throw "Create the dedicated acceptance parent first; do not let the harness choose a location."
}
$head = (git rev-parse HEAD).Trim()
$evidence = "artifacts\wp06-target-host-evidence-$($head.Substring(0,8)).json"
if (Test-Path -LiteralPath $evidence) {
    throw "Evidence already exists; choose a new filename and preserve prior evidence."
}
python tests\windows_wp06_target_host_acceptance.py --parent $acceptanceParent --evidence $evidence
$rc = $LASTEXITCODE
if ($rc -ne 0) { throw "WP-06 target-host acceptance failed or was blocked (exit $rc)." }
```

The harness requires NTFS and exits non-zero on a failed/blocked acceptance. It captures Windows release/build, Python version, volume label/filesystem/serial, exact repository SHA, native regression output, protected transaction read-back, journal cleanup, and handle-relative file IDs/attributes/hard-link counts. It also attempts a file-reparse negative test and verifies the outside canary remains unchanged.

## Recorded exact-head evidence (2026-11-30)

- Tested commit: `309bf501eabca4a381e83da7e8dfb82a2255e47a`
- Target: Windows 11 ProfessionalEducation, build `10.0.26300`, Python `3.12.10`, NTFS.
- Harness exit code: `0`; overall: `PASS`; cleanup: `PASS`.
- Native regression: `36 tests`, all passed.
- Functional transaction and synthetic commit/read-back: `PASS`.
- Reparse-point negative, hardlink negative, and outside-canary unchanged: `PASS`.
- No retained test directory.
- Scope: disposable test directory and synthetic token/settings only; no real credentials or production state.
- Private evidence file on the target host: `C:\DCP-Acceptance\wp06-target-host-evidence-309bf501-rerun.json`. It is intentionally not committed because it contains machine, user, and volume metadata.

## Recorded exact-head evidence (2026-12-31)

- Tested commit: `9954d825a72c7104a91a27b1ce085b70077e4422` (main, after PR #210/#212/#213 integration and PR #543)
- Target: Windows 11 ProfessionalEducation, build `10.0.26300`, Python `3.14.6`, NTFS.
- Harness exit code: `0`; overall: `PASS`; cleanup: `PASS`.
- Native regression: `41 tests`, all passed.
- Functional transaction and synthetic commit/read-back: `PASS`.
- Reparse-point negative, hardlink negative, and outside-canary unchanged: `PASS`.
- No retained test directory.
- Scope: disposable test directory and synthetic token/settings only; no real credentials or production state.
- Private evidence file on the target host: `C:\dcp-wp06-acceptance\wp06-target-host-evidence-9954d82.json`, SHA256 `495360D84F2CCA4CAF6681B39215540FF6496959E63669531A85C4E428332444`. It is intentionally not committed because it contains machine, user, and volume metadata.

## Evidence review

Inspect the evidence locally before sharing it:

```powershell
Get-Content -LiteralPath $evidence -Raw
(Get-FileHash -Algorithm SHA256 -LiteralPath $evidence).Hash
git status --short
```

The evidence must show:

- `overall: PASS` and `cleanup: PASS`;
- the exact PR head SHA, Windows build, NTFS volume serial, and Python version;
- `automated_native_regression: PASS`;
- `functional_transaction: PASS`, synthetic commit/read-back, no residual journal, and enumerated handle-relative identities with one hard link and no reparse attributes;
- `reparse_negative: PASS` and unchanged outside canary.

Do not edit a failed result into PASS. Preserve failure output and the uniquely named test directory if cleanup itself fails. The evidence JSON contains host metadata (computer/user names and volume metadata); review it for privacy before sharing it publicly. It must never contain actual DCP credentials or settings.

## What this harness does not prove

This harness is a necessary WP-06 target-host acceptance slice, not a blanket certification. It does not by itself prove every possible concurrent attacker schedule, power-loss durability, all NTFS filter-driver interactions, or production service identity behavior. Re-run on every new PR head and review alongside exact-head required CI, recovery/race regression, independent authority/provenance audit, and post-merge verification. Do not enable Runner or Terminal execution as a consequence of this test alone.
