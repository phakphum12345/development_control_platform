# WP-06 Protected Runner/Gateway Bootstrap Transaction

## Scope and security boundary

This implementation protects the local Runner credential map (runner-tokens.json) and the Gateway repository allowlist (gateway-local-settings.json) under %LOCALAPPDATA%\DCP. It does not enroll a live Runner, enable command execution, grant Terminal access, or establish PSEC/AppContainer isolation.

## Transaction design

tools/protected_bootstrap_transaction.py is the single transaction coordinator used by the PowerShell bootstrap writer, the PowerShell Runner launchers, and the Python Auth Proxy.

The coordinator uses one inter-process lock file in the protected data directory. The lock covers recovery and both-file reads. A reader must never read either protected JSON file directly.

The journal is .dcp-protected-bootstrap.transaction.json. Its protected snapshots contain the prior and desired bytes for both destinations, SHA-256 digests, and an explicit state:

| State | Meaning | Recovery action |
|---|---|---|
| PREPARED | Both original snapshots and intended snapshots are durable; no publish is authorized yet | Restore both originals |
| COMMITTING | Publication may have started and either file may have been replaced | Restore both originals |
| COMMITTED | Both replacements were verified before the commit marker was written | Verify both desired digests, then remove the journal |
| RECOVERY_REQUIRED | Automatic recovery did not complete or a committed digest did not match | Fail closed and retain the journal/backups |

The commit sequence is:

1. Acquire the shared inter-process lock and recover any prior transaction.
2. Read and validate both current files while holding the lock.
3. Create the journal containing original and desired snapshots; flush the journal before proceeding.
4. Persist COMMITTING before replacing either destination.
5. Publish each file with same-directory temporary-file creation, restrictive permissions/ACL before secret bytes are written, flush, and atomic replace.
6. Verify both destination digests.
7. Persist COMMITTED, then remove the journal.

If a process exits after publishing only one file, the next reader acquires the same lock, detects COMMITTING, and restores both original snapshots before exposing either file. Recovery is idempotent. If recovery itself fails, RECOVERY_REQUIRED and the protected journal are retained for manual investigation. A malformed journal, unexpected reparse point, over-sized file, digest mismatch, or broad/unverifiable ACL fails closed.

When no Gateway settings file exists and no allowlist is supplied, the transaction preserves the absent settings file rather than manufacturing an empty allowlist. The credential file and settings file are still part of the same journaled state.

## Reader/writer integration requirements

- Setup-DCP-Local-Runner.ps1 reads the current state through read-state and publishes the credential/settings pair through commit-state.
- Start-DCP-Local-Runner.ps1 and Start-DCP-Gateway-Runner.ps1 obtain one recovered pair snapshot; they do not independently read either JSON file.
- tools.local_auth_proxy reads both files under one lock before preparing the Gateway child environment. Its public single-file loaders use the same recovery coordinator when called with their default protected paths.
- New readers and writers must use read_protected_state, commit_protected_state, or protected_state_lock; direct reads/writes of the two JSON destinations are prohibited.

## Filesystem and ACL controls

The coordinator rejects a non-directory or reparse-point DCP data directory, reparse-point destinations, non-regular files, files above their size limits, and known broad/unverifiable ACL grants (`Everyone`, `Authenticated Users`, and `BUILTIN\\Users`). Temporary files, the journal, and the lock file are created exclusively and assigned owner-only permissions on POSIX or explicit current-process-identity/SYSTEM/Administrators grants on Windows before protected bytes are written. Existing ACL checks reject the known broad groups; a complete positive allowlist audit of every ACE and service identity remains part of independent Windows review.

O_NOFOLLOW is used where the platform provides it, and path metadata is checked before and after file operations. This reduces substitution risk but does not prove handle-relative protection against every concurrent path replacement on Windows. The parent directory ACL remains a security boundary. A dedicated Windows native-handle/reparse-race acceptance test and review are still required before claiming complete TOCTOU resistance.

## Verification

The automated transaction tests cover normal commits, absent settings, PREPARED recovery, partial COMMITTING recovery after the first replacement, COMMITTED digest verification, digest mismatch fail-closed behavior, corrupt journal rejection, backup digest validation, directory symlink rejection, and invalid state types.

Required acceptance before merge:

- Full Python unittest discovery and the focused transaction suite on Linux and Windows.
- Windows PowerShell 5.1 parser and bootstrap acceptance, using only isolated RUNNER_TEMP and LOCALAPPDATA.
- Exact-head required CI on the final PR SHA.
- Self-hosted Windows acceptance dispatched explicitly with run_self_hosted_windows_acceptance=true when both registered local Windows runners are online.
- Independent review of Windows handle-relative path-race assumptions, service identity ACLs, journal confidentiality, and recovery behavior.

## Explicit non-claims

A passing test suite does not certify PSEC, Trusted Python, AppContainer/LPAC, process-tree containment, Terminal OS isolation, cloud Runner security, multi-account tenant isolation, or production readiness. No live credential rotation, service identity change, cloud provisioning, deployment, or production activation is authorized by this work.
