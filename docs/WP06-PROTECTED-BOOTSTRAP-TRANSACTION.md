# WP-06 Protected Runner/Gateway Bootstrap Transaction

## Scope and security boundary

This implementation protects the local Runner credential map (runner-tokens.json) and the Gateway repository allowlist (gateway-local-settings.json) under %LOCALAPPDATA%\DCP. It does not enroll a live Runner, enable command execution, grant Terminal access, or establish PSEC/AppContainer isolation.

## Transaction design

tools/protected_bootstrap_transaction.py is the single transaction coordinator used by the PowerShell bootstrap writer, the PowerShell Runner launchers, and the Python Auth Proxy.

The coordinator uses one inter-process lock file in the protected data directory. The lock covers recovery and both-file reads. A reader must never read either protected JSON file directly.

The journal is .dcp-protected-bootstrap.transaction.json. Its protected snapshots contain the prior and desired bytes for both destinations, SHA-256 digests, and an explicit state:

| State | Meaning | Recovery action |
|---|---|---|
| PREPARED | Journal containing original and desired snapshots has been file-flushed; no publish is authorized yet | Restore both originals |
| COMMITTING | Publication may have started and either file may have been replaced | Restore both originals |
| COMMITTED | Both replacements were verified before the COMMITTED journal update was file-flushed | Verify both desired digests, then remove the journal |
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

## Consistency, recovery, and crash durability

These guarantees are distinct and must not be conflated:

- **Logical pair consistency:** readers and writers that use this coordinator hold the same inter-process lock. Such a reader observes a recovered pair, never a deliberately exposed half-published pair. This guarantee does not cover code that bypasses the coordinator; direct reads or writes of either protected JSON destination are prohibited.
- **Process-crash recovery:** PREPARED and COMMITTING journals let a later cooperating process restore the original pair after termination at a transaction boundary. This is application-level recovery, not proof that two filesystem entries change simultaneously.
- **Filesystem crash durability:** each temporary file is flushed with fsync before replacement, and journal writes use the same file-flush path. The implementation does not currently establish a portable, proven durability guarantee for every directory-entry update, journal deletion, or storage-controller cache across POSIX filesystems and Windows. Directory fsync is not uniformly available; Windows directory-handle flushing and replacement semantics require target-version-specific validation.

Accordingly, this implementation does **not** claim to be fully crash-atomic. A process crash can be recovered when the journal and its directory entries remain readable. A sudden power loss or filesystem/storage failure can lose or reorder directory-entry updates despite file-content flushes. The state machine and tests establish recoverability under tested process interruptions, not universal crash atomicity or power-loss durability.

On POSIX, O_NOFOLLOW is used where available and file contents are flushed before os.replace; directory fsync is not currently guaranteed. On Windows, msvcrt locking, icacls, and Python file replacement are used, but they do not provide a demonstrated handle-relative defense against parent-directory substitution or a proven directory-entry durability barrier. The Windows path-race limitation remains an explicit HOLD item pending native-handle review and target-host acceptance.

When no Gateway settings file exists and no allowlist is supplied, the transaction preserves the absent settings file rather than manufacturing an empty allowlist. The credential file and settings file are still part of the same journaled state.

## Reader/writer integration requirements

- Setup-DCP-Local-Runner.ps1 reads the current state through read-state and publishes the credential/settings pair through commit-state.
- Start-DCP-Local-Runner.ps1 and Start-DCP-Gateway-Runner.ps1 obtain one recovered pair snapshot; they do not independently read either JSON file.
- tools.local_auth_proxy reads both files under one lock before preparing the Gateway child environment. Its public single-file loaders use the same recovery coordinator when called with their default protected paths.
- New readers and writers must use read_protected_state, commit_protected_state, or protected_state_lock; direct reads/writes of the two JSON destinations are prohibited.

## Filesystem and ACL controls

The coordinator rejects a non-directory or reparse-point DCP data directory, reparse-point destinations, non-regular files, files above their size limits, and known broad/unverifiable ACL grants (`Everyone`, `Authenticated Users`, and `BUILTIN\\Users`). Temporary files and journal replacement files are created with exclusive semantics and assigned owner-only permissions on POSIX or explicit current-process-identity/SYSTEM/Administrators grants on Windows before protected bytes are written. The lock file is created inside the already restricted DCP directory; its inherited ACL is inspected and must pass the same private-ACL check before locking. The lock-file ACL is not mutated while another process may hold it. Existing ACL checks reject the known broad groups; a complete positive allowlist audit of every ACE and service identity remains part of independent Windows review.

O_NOFOLLOW is used where the platform provides it, and path metadata is checked before and after file operations. This reduces substitution risk but does not prove handle-relative protection against every concurrent path replacement on Windows. The parent directory ACL remains a security boundary. A dedicated Windows native-handle/reparse-race acceptance test and review are still required before claiming complete TOCTOU resistance.

## Operational recovery procedure for RECOVERY_REQUIRED

Automatic recovery deliberately stops when the journal is marked RECOVERY_REQUIRED. The current implementation does not provide an in-place manual-repair command; do not invent one or bypass the coordinator.

1. Stop the local Auth Proxy, Gateway, and Runner processes. Do not start another consumer against the affected data directory.
2. Preserve the journal, both destination files (including an absent-file record), the lock file, and the directory/file ACL output. Store the evidence in a separate restricted incident directory; do not copy secrets to a broadly accessible location.
3. Record SHA-256 hashes, file sizes, timestamps, owner/ACL information, and the exact transaction state. Keep the original evidence read-only.
4. Review the journal schema, original/desired snapshot digests, destination contents, reparse-point status, and ACLs offline. Do not trust a snapshot until its digest and destination-specific size limit have been independently verified.
5. Do not delete the journal, rewrite either destination, or restart the stack merely to clear the error. A separately reviewed recovery change/tool and explicit operator authorization are required to resolve the incident.
6. After that approved recovery is performed, run the coordinator's read-state operation and verify both values, permissions/ACLs, and the absence of an unresolved journal before restarting local services. Keep execution and provisioning disabled during this validation.

If the original/desired snapshots cannot be verified, preserve the evidence and leave the service unavailable. Availability must not take priority over credential integrity.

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
