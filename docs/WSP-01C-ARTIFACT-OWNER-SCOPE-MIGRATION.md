# ArtifactStore tenant owner scope — offline migration gate

Status: implementation and disposable-database tests are on a feature branch. This document is not evidence that any deployed, developer, or acceptance-host database has been migrated.

## Data contract

Artifact metadata stores immutable `owner_kind`, `tenant_id`, and `principal_id` alongside the parent Job ID. New writes derive the owner from the same fenced `JobStore.lease_guard` row used to authorize the upload. The artifact owner is not accepted from a Runner request, browser field, filename, artifact ID, repository, or payload.

Read APIs require an explicit `JobOwner`:
- `list_for_owner(job_id, owner)`
- `get_for_owner(artifact_id, owner)`
- `open_for_owner(artifact_id, owner)`

Each lookup applies `owner_kind` and tenant scope inside the SQL predicate. The compatibility methods `list_for_job`, `get`, and `open` are platform-only. Gateway tenant download resolves metadata using `get_for_owner`, verifies the parent Job through `JobStore.get_for_owner`, revalidates the session, and only then opens the owner-scoped blob.

## Legacy rows

The previous artifact schema did not persist tenant/principal ownership. The migration **never infers ownership from the parent Job, the artifact ID, path, repository, or request context**. Every pre-existing row receives `owner_kind='quarantined'` with null tenant/principal columns. It is invisible to platform and tenant scoped reads until a separately reviewed ownership-evidence migration exists.

An existing legacy ArtifactStore refuses normal construction with `ArtifactStoreOwnershipMigrationRequired`. This is fail-closed and may prevent an old deployment from serving artifacts until the documented migration is deliberately run.

## Offline migration procedure

1. Stop every process that can write to this ArtifactStore and identify the exact metadata database path. Do not run this during an active Runner upload.
2. Take an independent, verified backup of the complete artifact root. Preserve file blobs and metadata together.
3. Run the migration explicitly against a disposable copy first:

   ```bash
   python -c "from tools.cloud_gateway.artifacts import migrate_artifact_store_ownership; import sys; print('changed=' + str(migrate_artifact_store_ownership(sys.argv[1])))" /absolute/path/to/artifacts/metadata.sqlite3
   ```

4. Verify the generated `metadata.sqlite3.pre-tenant-ownership.bak` exists, is a regular file, passes SQLite `integrity_check`, and matches the pre-migration source snapshot. On POSIX it must have owner-only permission bits; an existing backup readable by group or other users is rejected without modification. Newly created backups use mode `0600`; Windows relies on the user-controlled parent directory ACL. An existing mismatched backup is never overwritten.
5. Reopen the migrated store and inspect the migration ledger and row counts. Confirm old rows are quarantined and cannot be read through platform or tenant APIs.
6. Only after independent review and an explicit deployment plan may the migration be run against a real store. This PR does not perform that operation.

The function uses a single `BEGIN IMMEDIATE` transaction for schema changes and a verified pre-migration snapshot. If interrupted before commit, SQLite rolls back the schema changes; the verified backup remains and a retry validates that backup before resuming. A partial owner schema, absent ledger, checksum mismatch, symlink, or backup collision fails closed.

## Validation boundary

Disposable tests cover tenant isolation, platform isolation, owner immutability, invalid owner UUID rejection, legacy-row quarantine, backup mismatch refusal, checksum mismatch, and interrupted migration retry. CI is the authoritative execution evidence for the PR. No host database, production store, live Runner, or Windows target host is read or modified by this work.
