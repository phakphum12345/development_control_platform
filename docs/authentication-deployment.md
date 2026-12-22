# Password authentication deployment contract

## Current repository boundary

The dashboard is a static GitHub Pages site. GitHub Pages does not run server-side password verification or issue authenticated session cookies. The browser integration in `dashboard/index.html` is deliberately fail-closed: it never accepts a client-side/demo password and never stores credentials or session tokens in browser storage.

**Password login is not production-ready until a real backend is deployed and these checks pass.** The UI expects same-origin endpoints under `/api/auth/`; the current static site does not provide those endpoints. Configure a same-origin reverse proxy/API or deploy the dashboard and API behind one HTTPS origin before enabling sign-in.

## Required endpoints

- `GET /api/auth/session` → `{ "authenticated": true, "csrfToken": "...", "user": { "displayName": "..." } }` or `{ "authenticated": false, "csrfToken": "..." }`. Issue a session-bound CSRF token even for an unauthenticated session, and rotate it when appropriate.
- `POST /api/auth/login` with JSON `{ "username": "...", "password": "..." }` → `{ "authenticated": true, "user": { "displayName": "..." } }`
- `POST /api/auth/logout` → `{ "authenticated": false }`

The server must set and clear the session cookie; do not return a session token to JavaScript. The UI sends the separate server-issued CSRF token in `X-CSRF-Token` for login/logout POST requests and keeps it in tab memory only. Use HTTPS and a cookie with `Secure; HttpOnly; SameSite=Lax` (or stricter compatible policy), server-side expiry and revocation. Rotate session IDs after login and privilege changes. Apply CSRF protection to state-changing requests, rate limiting and progressive throttling to login, generic authentication errors, password hashing with a modern password-hashing algorithm (Argon2id preferred), and server-side authorization on every protected operation. Never log passwords, cookies, or session identifiers.

The API must return `Cache-Control: no-store` for authentication responses. Configure CORS narrowly (ideally same-origin); do not use wildcard origins with credentials. Add account recovery, password reset, audit events, and an explicit account lifecycle before real users depend on this.

## PWA security and offline behavior

The service worker caches only the static application shell. Requests under `/api/` are network-only and never cached. Offline mode does not imply authenticated access and must not allow protected operations. On shared devices, sign out and close the installed app when finished.

## Mapping and verification checklist

- [ ] Confirm the deployed API origin and hosting/reverse-proxy configuration.
- [ ] Verify session cookie flags and rotation in a real HTTPS browser.
- [ ] Verify invalid credentials, throttling, CSRF, expiry, logout and revoked sessions.
- [ ] Verify unauthorized users cannot call protected APIs directly.
- [ ] Verify service-worker cache contains no API responses, credentials or private data.
- [ ] Run iPhone Safari and Android Chrome install/offline smoke tests.
- [ ] Inspect results for the exact tested commit SHA; skipped jobs are not passes.


## Multiple applications and login systems (recommended deployment shape)

Use one standards-based OpenID Connect (OIDC) identity provider as the identity broker, with a **separate registered client for each application**. Password sign-in and Google sign-in are provider-managed identity methods; they must not be implemented as competing client-side sessions. Each app keeps its own callback/redirect allowlist, client ID, audience/API permissions, logout redirect and authorization policy. Map provider subject IDs to local app roles server-side; do not use an email address alone as a durable account key.

For the DCP dashboard and any future apps:
- Keep the Research OS owner Google OAuth handoff separate from end-user sign-in. It grants a different capability and must not silently create a DCP session or confer owner privileges.
- Prefer serving the dashboard and auth callback/API behind one HTTPS origin (custom domain plus reverse proxy, or a host that serves both). GitHub Pages alone cannot host the session API. Do not point the dashboard at an unrelated Render origin and assume same-origin cookies will work.
- Use Authorization Code flow with PKCE for browser-based clients; validate issuer, audience, signature, state, nonce and exact redirect URI. Keep client secrets only on the server. Use Secure, HttpOnly, appropriately scoped cookies for server-managed sessions, and CSRF protection on state-changing requests.
- Isolate apps by client ID, redirect URI, API audience and role/permission policy. A shared identity provider can provide SSO without sharing application sessions or permissions.
- Before production enablement, configure the identity-provider tenant, verified domain/redirect URLs, persistent user/account lifecycle and recovery, server secrets, rate limiting, session revocation, audit events and deployment monitoring. Never seed a default password or pretend a missing backend is available.

This repository currently has no configured identity-provider tenant or deployed /api/auth/* service. The recommendations above are the target architecture, not evidence that login is live.


## DCP Gateway OIDC ingress

The Gateway-specific trusted-proxy assertion contract, OIDC group-to-role
mapping, durable SQLite nonce replay protection, and production acceptance
gates are documented in [OIDC ingress](oidc-ingress.md). The assertion helper
accepts claims only after a trusted upstream OIDC middleware has validated the
JWT signature, issuer, audience, state, nonce, expiry, and redirect URI. It
does not implement a public OIDC callback or create browser sessions by itself.


## OIDC server-session issuer and audience migrations (required before upgraded hosts serve traffic)

The server-side OIDC session schema binds every authenticated session to the
verified issuer and the trusted configured OIDC client audience (`client_id`).
Every session lookup, CSRF validation, rotation and revocation also compares both values
against the exact issuer and client ID configured for that WSGI instance; a
session from another issuer is rejected even when it shares the same client ID.
The session and one-time transaction digests are additionally namespaced by the
required, stable `DCP_OIDC_ENVIRONMENT_ID`; never reuse this identifier across
development, staging, production or separate customer environments. A changed
environment ID invalidates old session and pending transaction handles and
requires users to authenticate again.
A database created before issuer binding has no `issuer` column; a database
upgraded only for issuer binding has no `audience` column. The application
deliberately fails closed against either older schema: existing sessions cannot
authenticate, and new login/session rotation is rejected until both explicit
offline migrations have completed. Existing rows retain NULL issuer/audience
and remain unauthenticated; users must sign in again. **Do not deploy the new
application and then leave an upgraded host serving traffic against an old
schema.** Schedule a maintenance window and complete the required migration(s)
before reopening the Gateway.

The migration is an offline, operator-invoked command. It is not run at process
startup and must not be wired into automatic service startup.

### Pre-migration gate

1. Identify the exact OIDC session database path from the host's existing
   service configuration. Do not guess a path or point this command at the
   identity database, Runner database, or another SQLite store.
2. Stop the Gateway/authentication service and confirm no process has the
   OIDC session database open for writes. Keep the service stopped until the
   post-migration checks below pass.
3. Confirm the database file exists and is the intended OIDC session store.
   If the path is missing or the `oidc_sessions` table is absent, stop and
   investigate; the migration intentionally refuses to create a database.
4. Check available disk space and filesystem permissions. Ensure the operator
   can preserve the original database and its sidecar/journal state. Do not
   delete, rename, or overwrite an existing backup.

### Create a separate pre-migration backup

Before running the migration, create and verify an independently stored,
access-controlled backup using the site's approved SQLite backup procedure.
Preserve the database's consistency requirements and any relevant WAL/SHM
state; do not copy a live SQLite main file while writers are active. The
migration itself also creates no-overwrite sibling backups for each explicit
stage: `.pre-issuer.bak`, `.pre-audience.bak`, and
`.pre-canonical-identity.bak`. New backup files are created with owner-only
permissions on POSIX (mode `0600`); on Windows, access is inherited from the
user-controlled parent directory ACL. Before any schema change can commit, each
migration verifies that its new backup passes SQLite `PRAGMA integrity_check`
and that its logical SQLite dump SHA-256 matches the source snapshot. A failed
verification rolls back the schema transaction and removes only the incomplete
backup created by that attempt. If an exact backup path already exists, that
migration refuses to proceed and never overwrites or reuses it. Preserve the
independent backup and all completed migration backups until recovery and
retention policy permit their removal.

### Run the explicit migration

From the repository root, with the service still stopped:

Linux:

```sh
python -m tools.cloud_gateway.oidc_session_migrations --database "/absolute/path/to/the/configured/oidc-sessions.sqlite"
```

Windows PowerShell:

```powershell
python -m tools.cloud_gateway.oidc_session_migrations --database "C:\\absolute\\path\\to\\the\\configured\\oidc-sessions.sqlite"
```

Replace the example with the exact configured database path. Do not paste
credentials, tokens, or database contents into logs or support tickets. A
For a legacy schema without `issuer`, run the issuer migration first as shown
above. Then run the audience migration for every issuer-bound database that
lacks `audience`:

Linux:

```sh
python -m tools.cloud_gateway.oidc_session_migrations --database "/absolute/path/to/the/configured/oidc-sessions.sqlite" --audience
```

Windows PowerShell:

```powershell
python -m tools.cloud_gateway.oidc_session_migrations --database "C:\\absolute\\path\\to\\the\\configured\\oidc-sessions.sqlite" --audience
```

The issuer command reports that the issuer column was added; the audience
command reports that the audience column was added. Repeating either completed
command reports that its column already exists and makes no schema change. The
audience migration must not be run before issuer binding. A backup collision or
any migration error is a stop condition, not permission to remove the backup or
retry against another guessed path.

### Verify before reopening traffic

Using the site's approved SQLite inspection procedure, verify all of the
following against the exact database that was migrated:

- `PRAGMA integrity_check` returns `ok`.
- `PRAGMA table_info(oidc_sessions)` includes nullable `issuer` and `audience` columns.
- The sibling `.pre-issuer.bak`, `.pre-audience.bak`, and (when the
  canonical identity migration was run) `.pre-canonical-identity.bak` files
  exist, are readable only by intended service/administrator principals, and
  each passes its own `PRAGMA integrity_check`. The migration also verifies
  each new backup's logical SHA-256 snapshot against its source before commit.
- Existing session rows are preserved with `issuer IS NULL` and/or
  `audience IS NULL`; they must remain unauthenticated. Do not backfill either
  value from email, subject, callback input, or assumptions about the identity
  provider/client.
- A new controlled login after service restart creates a session with the
  expected configured issuer and `client_id`; session lookup rejects a different
  client, and session rotation preserves both values.
  Validate using the normal test/acceptance procedure; never inspect or print
  raw session handles, CSRF secrets, cookies, or token values.

Only reopen the service after the schema and backup checks pass and the
deployment's required authentication tests are green. Users with legacy
sessions must authenticate again. If any check fails, keep the service stopped,
retain both original and migration backups, and follow the approved restore
procedure. This repository change and its synthetic CI tests do not authorize
or prove a live-host migration.


The canonical OIDC principal/personal-tenant binding, separate identity database boundary, explicit session migration and #234 authorization handoff are documented in [OIDC canonical identity binding](oidc-canonical-identity-binding.md).
