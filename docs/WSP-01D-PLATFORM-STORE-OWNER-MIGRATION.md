# Platform-owned Runner and Infrastructure store scopes

Status: implementation candidate on a feature branch. This document does not authorize or record a migration of any deployed or acceptance-host database.

## Ownership contract

The Runner Registry and InfrastructureStore are currently platform services. Tenant membership is not an ownership grant for either inventory.

- Newly enrolled Runner rows are explicitly stored as `owner_kind='platform'`. Registration must be called only after the Gateway has authenticated the Runner enrollment credential.
- Newly created Infrastructure resources are explicitly stored as `owner_kind='platform'`.
- Platform inventory, heartbeat, preflight, drain, enable, infrastructure lifecycle, idempotency, and audit lookups filter to platform-owned rows.
- Owner-kind is immutable in SQLite. A quarantined Runner can only be re-enrolled by deleting its quarantined row and inserting a fresh platform row through the authenticated registration path. A quarantined Infrastructure idempotency key is blocked; it is not silently reused to create another provider resource.
- No tenant Runner or tenant Infrastructure resource is introduced by this change. Existing tenant role guards remain in force.

## Legacy data

The previous schemas did not persist authoritative owner scope. Migration never guesses ownership from worker IDs, timestamps, host OS, provider IDs, idempotency keys, or audit events.

- Every existing Runner Registry row becomes `owner_kind='quarantined'`. It is hidden from list/get/heartbeat/preflight/drain/enable until a fresh authenticated credentialed registration removes the quarantined row and inserts a new platform-owned row.
- Every existing Infrastructure resource becomes `owner_kind='quarantined'`. It is hidden from get/list/transition/events. Its old idempotency key raises a conflict so a request cannot accidentally create a duplicate provider resource. Recovery or re-enrollment requires a separate evidence-backed operator process.

Both explicit migration functions create a verified pre-migration SQLite backup, add an owner column, add an integrity checksum ledger and immutable owner triggers, and use one `BEGIN IMMEDIATE` schema transaction. A mismatched backup is never overwritten. On POSIX, an existing backup must have owner-only permission bits (no group/other access); a permissive backup is rejected without modification. Newly created backups use mode `0600`. Windows relies on the ACL inherited from the user-controlled parent directory. An interrupted pre-commit migration rolls back and can be retried from the verified backup. Partial schema and checksum mismatch fail closed. No automatic constructor migration is performed.

## Offline migration

Stop all processes that can write to the store. Back up the entire store directory independently and test the migration against a disposable copy first.

Runner Registry:

```bash
python -c "from tools.cloud_gateway.runner_registry import migrate_runner_registry_ownership; import sys; print('changed=' + str(migrate_runner_registry_ownership(sys.argv[1])))" /absolute/path/to/runners.sqlite3
```

InfrastructureStore:

```bash
python -c "from tools.cloud_gateway.infrastructure import migrate_infrastructure_store_ownership; import sys; print('changed=' + str(migrate_infrastructure_store_ownership(sys.argv[1])))" /absolute/path/to/dcp-infrastructure.sqlite3
```

Each function writes `.pre-platform-owner.bak` next to the database file. Verify that the backup is a regular file with private permissions (owner-only on POSIX), SQLite `integrity_check` returns `ok`, and the backup matches the pre-migration database snapshot. Confirm all legacy rows are quarantined and not visible through normal APIs. Do not delete quarantined rows or rewrite them to platform without independent ownership evidence and a separate approved recovery procedure.

## Validation boundary

Disposable tests cover fresh platform ownership, legacy quarantine, read/mutation invisibility, credentialed Runner re-enrollment, idempotency collision fail-closed, backup mismatch refusal, and migration idempotency. GitHub Actions exact-head CI and review remain required. No live Runner, cloud provider, production store, Windows host or Terminal execution was accessed or changed.
