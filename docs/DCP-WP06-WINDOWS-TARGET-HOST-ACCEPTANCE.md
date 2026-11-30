# WP-06 Windows NTFS Target-host Acceptance

**Status:** Required evidence gate — not yet run on the target host  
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

Open PowerShell in a clean clone or worktree of PR #179:

```powershell
$ErrorActionPreference = "Stop"
git fetch origin
git checkout security/wp06-handle-relative-shortname-fix-20261130
git pull --ff-only
$head = (git rev-parse HEAD).Trim()
$head
git status --short
```

Confirm the printed SHA is the current PR #179 head before continuing. Set an existing, dedicated NTFS directory outside the denied roots. Example only:

```powershell
$acceptanceParent = "D:\DCP-Acceptance"
if (-not (Test-Path -LiteralPath $acceptanceParent -PathType Container)) {
    throw "Create the dedicated acceptance parent first; do not let the harness choose a location."
}
$env:DCP_REPOSITORY_HEAD = $head
python -m pip install --disable-pip-version-check -r requirements-windows-psec.txt
python tests\windows_wp06_target_host_acceptance.py `
  --parent $acceptanceParent `
  --evidence artifacts\wp06-target-host-evidence.json
if ($LASTEXITCODE -ne 0) { throw "WP-06 target-host acceptance failed or was blocked." }
```

The harness requires NTFS and exits non-zero on a failed/blocked acceptance. It captures Windows release/build, Python version, volume label/filesystem/serial, exact repository SHA, native regression output, protected transaction read-back, journal cleanup, and handle-relative file IDs/attributes/hard-link counts. It also attempts a file-reparse negative test and verifies the outside canary remains unchanged.

## Evidence review

Before attaching or committing the JSON evidence, inspect it:

```powershell
Get-Content -LiteralPath artifacts\wp06-target-host-evidence.json -Raw
Get-FileHash -Algorithm SHA256 artifacts\wp06-target-host-evidence.json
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

This harness is a necessary WP-06 target-host acceptance slice, not a blanket certification. It does not by itself prove every possible concurrent attacker schedule, power-loss durability, all NTFS filter-driver interactions, or production service identity behavior. Keep PR #179 on HOLD until this evidence is reviewed alongside exact-head required CI, recovery/race regression, independent authority/provenance audit, and post-merge verification. Do not enable Runner or Terminal execution as a consequence of this test alone.
