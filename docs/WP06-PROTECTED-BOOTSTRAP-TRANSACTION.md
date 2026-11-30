# WP-06 Protected Runner Bootstrap: Publication and Recovery Contract

**Status:** implementation hardening in progress; not an acceptance certificate.

## Scope

This contract covers the local Windows bootstrap files:

- `%LOCALAPPDATA%\DCP\runner-tokens.json`
- `%LOCALAPPDATA%\DCP\gateway-local-settings.json`

The bootstrap prepares a Runner credential and an explicit Gateway repository allowlist. It does not enroll a live Runner, enable command execution, grant Terminal access, or establish PSEC/AppContainer isolation.

## Required publication properties

1. Reject missing or invalid `LOCALAPPDATA`, a reparse-point/non-directory DCP data path, reparse-point destination files, invalid JSON/schema, duplicate credentials, invalid repository names, traversal segments, and configured size/count overflows.
2. Create each temporary file with exclusive create semantics in the destination directory.
3. Restrict the temporary file ACL before writing credential or settings bytes.
4. Flush written bytes before publication.
5. Publish on the same volume. Use `[IO.File]::Replace` with a real, unique backup path when a destination exists; use create-only `[IO.File]::Move` when it does not.
6. Verify the published file and its ACL. If verification fails after replacement, restore the prior file from the backup. Do not silently delete the only recoverable copy.
7. Never use delete-then-move or `Move-Item -Force` to publish protected JSON.

## Current implementation boundary

The bootstrap now stages and ACL-restricts each file, flushes its content, uses same-directory replace/create publication, and retains a backup while verifying the replacement. The single-file replacement path attempts rollback if post-publication verification fails.

This is **not** a crash-atomic transaction across both JSON files. The two destinations are separate filesystem objects; a power loss or process termination between publishing the credential map and the settings file can expose a mixed generation. The Gateway currently reads these two files separately, so this implementation must not be described as an atomic two-file commit.

Before WP-06 can be accepted, implement and test one of these compatible recovery designs:

- a durable transaction journal with protected backups, explicit PREPARED/COMMITTING/COMMITTED states, startup recovery, and idempotent rollback; or
- a versioned single manifest/bundle consumed atomically by both Gateway and Runner bootstrap, with a migration plan for legacy files.

Do not choose the second design without updating the Gateway reader and compatibility tests in the same change set.

## Parent directory and path-race review

The data directory is checked for reparse-point/non-directory resolution and its effective ACL is inspected before protected files are read. When the directory is newly created by bootstrap, inherited ACLs are removed and a narrow current-user/SYSTEM/Administrators ACL is applied before protected files are written. An existing directory with broad grants is rejected rather than silently repaired. Broad grants (`Everyone`, `Authenticated Users`, or `BUILTIN\\Users`) and unverifiable ACL results fail closed. This still does not prove handle-relative path safety against a concurrent replacement after the check, nor does it prove the owner and full inherited ACL of `%LOCALAPPDATA%\\DCP` are correct for every supported account/service identity.

Acceptance still requires:

- inspect the effective ACL and owner of `%LOCALAPPDATA%` and `%LOCALAPPDATA%\DCP` on supported Windows hosts;
- prove the service identity can read only the required protected files;
- reject broad grants and unexpected reparse points without following them;
- add a race/failure-injection test for destination replacement and backup restoration;
- document supported account and service identity combinations.

Do not rewrite production ACLs or change service identities as part of a CI-only test.

## Required verification before merge

- Windows PowerShell 5.1 parser and execution tests (not only PowerShell 7).
- First-run, idempotent-run, existing-file replacement, create-only publication, invalid-input no-mutation, and cleanup tests.
- Inject failure after replacement but before ACL verification; assert the original bytes are restored.
- Inject failure while publishing the second file; assert the first file is restored or the durable journal recovers it after process restart.
- Validate backup ACLs, cleanup state, and absence of credential material in logs/artifacts.
- Exact-head required CI and target-host Windows acceptance.
- Independent review of parent-directory ACL and path-race assumptions.

## Explicit non-claims

A passing bootstrap test does not prove Trusted Python/PSEC, AppContainer/LPAC, process-tree containment, Terminal OS isolation, cloud Runner security, multi-account tenant isolation, or production readiness. Those require their own acceptance evidence.
