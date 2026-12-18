# WSP-01B-Runtime-2 — SQLite Backup and Restore Rehearsal

## Purpose

Provide a safe, explicit, single-database backup operation using SQLite's online backup API. It creates a new backup file, verifies integrity, restores that backup into an isolated temporary database, and writes a SHA-256 evidence manifest.

## Command

```powershell
python -m tools.dcp_store_backup --source "C:\DCP\gateway.sqlite3" --destination "E:\DCP-Backups\gateway-YYYYMMDD-HHMMSS.sqlite3"
```

Use actual paths returned by the read-only inventory. The destination parent must already exist and be protected. The source and destination must be absolute paths. The destination and manifest must not already exist.

## Restore to a new location

Command:

    python -m tools.dcp_store_backup --restore-from "E:\DCP-Backups\gateway.sqlite3" --destination "C:\DCP-Restore\gateway-recovered.sqlite3"

The source backup, matching manifest and destination parent must already exist; the destination database must not exist. The restore operation validates the manifest schema, recorded backup size and SHA-256, SQLite integrity, foreign keys, schema versions, table inventory and row counts before copying. It then restores through SQLite's online backup API into the new destination and repeats integrity, foreign-key, schema and row-count verification. If any step fails, only the destination file exclusively created by that invocation is removed. The source backup and manifest are never rewritten. The restore is built in a private temporary file in the destination directory and published only after verification using an atomic, no-overwrite hard-link operation; this also fails closed if another process creates the destination concurrently. Filesystems that do not support same-volume hard links cannot publish a restore through this operation. A caller may supply a non-default manifest with `--manifest`.

The manifest SHA-256 is a corruption/consistency check, not a digital signature or proof of origin. Backup encryption, signing, key custody and independent authenticity verification are not implemented by this slice.

## Safety behavior

- Opens the source SQLite database read-only and uses `Connection.backup()` to capture a consistent snapshot, including committed WAL content when the WAL/SHM pair is present.
- Refuses an incomplete WAL/SHM pair or any rollback-journal sidecar; stop writers and review before retrying.
- Never calls checkpoint, vacuum, chmod, migration, cleanup or restore-over-original.
- Creates the destination exclusively with owner-only POSIX mode `0600`; on Windows it inherits ACLs from the protected destination directory.
- Verifies `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, user/schema version and table names.
- Performs a restore rehearsal into a temporary directory beside the backup, verifies integrity, foreign keys, schema identity and per-table row-count parity against the backup, then removes the temporary restored copy. Only table names and counts are recorded; row values are never emitted.
- Writes a manifest containing source/backup metadata, backup SHA-256, table row counts and restore-rehearsal result. It never records application row values, tokens or credentials.
- Refuses to overwrite an existing destination or manifest. If verification fails, it removes only files exclusively created by that invocation; the source is never deleted or replaced.

The online backup API may coordinate a normal SQLite read lock and WAL shared-memory lock. It does not update application rows or schema. Do not run against a filesystem that is known to be unreliable or while a rollback journal indicates an interrupted transaction.

## Important limitations

This command backs up one SQLite file at a time. It does not create a transactionally consistent snapshot across the Gateway, JobStore, RunnerRegistry, ArtifactStore, Terminal, Infrastructure, OIDC and Document Workflow databases. A multi-store backup requires a coordinated quiescence/maintenance procedure and a manifest that binds all stores to one recovery point. Do not claim whole-platform recovery from a single database backup.

The tool does not run automatically and does not choose backup destinations. It does not upload to cloud storage, alter production, or restore over an original database.

## Validation

`tests/test_dcp_store_backup.py` covers a verified backup and isolated restore rehearsal, committed WAL capture, refusal to overwrite, refusal of incomplete WAL/rollback journal state, symlink refusal, POSIX backup permissions, simulated interruption during backup, corrupt backup rejection, failed restore-rehearsal cleanup, manifest-bound restore to a new location, refusal to overwrite a restore destination, backup digest mismatch and interrupted restore cleanup. Failure tests assert that only files created by the invocation are removed and source/backup bytes remain unchanged.
