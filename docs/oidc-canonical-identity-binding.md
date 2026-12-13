## Canonical identity binding for OIDC sessions

The Gateway OIDC WSGI composition now requires a separate
`DCP_IDENTITY_DB_PATH` pointing to an **already-existing** canonical identity
SQLite database. It must not resolve to the same file as
`DCP_OIDC_SESSION_DB_PATH`. The callback opens this store with SQLite
`mode=rw` (never create), enables and verifies foreign-key enforcement, and
validates the exact supported identity schema. It never runs
`apply_identity_migrations` at startup or during login. A missing path,
unsupported schema, foreign-key violation, database outage, inactive principal,
inactive personal tenant, or invited/revoked membership causes login to fail
closed without creating an authenticated session.

Only the verified, case-sensitive ID-token `iss` and `sub` pair is passed to
the canonical identity resolver. The resulting principal, personal tenant and
membership IDs are persisted with the OIDC session and preserved during
rotation. Platform Owner/Operator role mapping remains distinct from tenant
membership roles. The session endpoint exposes canonical IDs as context only:
protected Gateway routes must still perform the fresh #234 membership and
resource authorization check inside the protected resource transaction. A
session snapshot is not authorization.

### Explicit canonical-session migration

After the existing issuer and audience migrations have been completed, an
existing OIDC session database requires this additional offline migration:

Linux:

```sh
python -m tools.cloud_gateway.oidc_session_migrations --database "/absolute/path/to/the/configured/oidc-sessions.sqlite" --canonical-identity
```

Windows PowerShell:

```powershell
python -m tools.cloud_gateway.oidc_session_migrations --database "C:\\absolute\\path\\to\\the\\configured\\oidc-sessions.sqlite" --canonical-identity
```

This migration validates the exact issuer+audience schema, creates the
non-overwriting sibling backup
`<database>.pre-canonical-identity.bak`, then adds nullable
`principal_id`, `tenant_id`, and `membership_id` columns. Existing rows are
not backfilled and remain unauthenticated because those fields are NULL.
A partial migration, unsupported schema, or backup collision is a stop
condition. Never run this command at process startup or against production
without the separately approved maintenance, backup, rollback and recovery
gates. Do not reopen service until integrity, backup and controlled login
checks pass.

The canonical identity database itself is not migrated by this command. It
must already have the exact supported identity schema and a separately
approved backup/recovery path.
