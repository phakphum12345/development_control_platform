# WSP-01B-Runtime-1 — Read-only Store Inventory Diagnostic

## Purpose

Provide an owner-invoked, read-only diagnostic for the configured DCP persistence paths before any tenancy migration is designed or attempted.

## Command

```powershell
python -m tools.dcp_store_inventory --pretty
```

The command reads configuration from the current process environment. It does not start Gateway services and does not instantiate store classes.

## Safety contract

- SQLite files are opened with URI `mode=ro&immutable=1` and `PRAGMA query_only=ON`; immutable mode prevents SQLite lock/shared-memory writes.
- It reads only SQLite metadata: `user_version`, `schema_version`, and table names.
- It never selects application rows, credentials, tokens, project contents, audit payloads or artifact metadata rows.
- Missing files are reported as MISSING and are never created.
- Symlink database paths are refused.
- Any SQLite sidecar (`-wal`, `-shm`, or `-journal`) is marked SIDECAR_REQUIRES_REVIEW; no database with sidecars is opened, avoiding active journal/WAL interaction.
- Artifact blobs are never enumerated or read. Only the metadata database path is inspected.
- Local Project Registry JSON is reported as file metadata only; its contents and filesystem roots are not read.
- No migration, checkpoint, vacuum, journal cleanup, backup, restore, chmod or write operation is performed.

## Current targets

The diagnostic follows the store path composition in `tools/cloud_gateway/server.py`:
- Gateway RunnerStore: `DCP_GATEWAY_DATABASE`
- JobStore: `DCP_GATEWAY_JOBS_DATABASE`, default Gateway path plus `.jobs`
- RunnerRegistry: `DCP_GATEWAY_RUNNERS_DATABASE`, default plus `.runners`
- Terminal template/grant stores: their respective `DCP_GATEWAY_TERMINAL_DATABASE` and `DCP_GATEWAY_TERMINAL_GRANTS_DATABASE` overrides
- Infrastructure gate/resource stores: `DCP_GATEWAY_GATES_DATABASE` and `DCP_GATEWAY_INFRA_DATABASE`
- Artifact metadata: `DCP_GATEWAY_ARTIFACTS_ROOT/metadata.sqlite3`
- Optional Document Workflow DB and writer journal when configured; Local Project Registry metadata when configured
- OIDC session DB from the source-confirmed `DCP_OIDC_SESSION_DB_PATH` deployment setting

The OIDC session database is read from the independently deployed `DCP_OIDC_SESSION_DB_PATH` setting. It is not assumed to share the Gateway database.

## Output interpretation

- READ_ONLY_OK: the existing SQLite file was inspected without reading application rows.
- PRESENT_METADATA_ONLY: optional non-SQLite file exists and only stat metadata was inspected.
- MISSING: configured/default file is absent; no file was created.
- SIDECAR_REQUIRES_REVIEW: a WAL/SHM/rollback-journal sidecar exists; an owner-controlled quiescence and verified backup procedure is required before schema inspection.
- REFUSED_SYMLINK / NOT_A_FILE / INSPECTION_ERROR: manual review required.

This diagnostic is inventory evidence only. It is not proof of a consistent backup, recoverable database, tenant isolation, or permission correctness. It must be run on the actual target host by an authorized operator and its output retained as restricted operational evidence because paths and timestamps may be sensitive.

## Validation

`tests/test_dcp_store_inventory.py` covers default and overridden path resolution, read-only metadata inspection, non-disclosure of inserted row values, no-create behavior for missing stores, file and parent-directory symlink refusal, SQLite sidecar review behavior and the non-mutation output contract.
