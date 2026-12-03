# WSP-01C — Verified Identity Resolution and Personal Tenant Provisioning

**Status:** Synthetic implementation candidate; not connected to Gateway ingress or runtime startup.

## Trust boundary

The resolver accepts only a server-verified OIDC issuer and opaque subject pair supplied by trusted server code. It does not accept client-selected principal IDs, tenant IDs, roles, or platform authorities.

## Transaction and invariants

- Requires an explicitly supplied caller-owned SQLite connection with the exact checksummed WSP-01B identity schema.
- Uses one BEGIN IMMEDIATE transaction and rejects an existing outer transaction.
- Resolves exact issuer + subject; same subject from different issuers remains distinct.
- Creates one personal tenant and tenant_admin membership for a new active principal.
- Repeated resolution is idempotent and does not duplicate provisioning audit events.
- Disabled/quarantined principals, suspended/archived tenants, and invited/revoked memberships fail closed.
- Provisioning audit records contain internal IDs and correlation ID, never OIDC subject, token, session secret or credential material.
- OIDC subject is restricted to 1–255 ASCII characters consistently with the contract and resolver validation.

## Acceptance boundary

All tests use disposable in-memory SQLite databases. This candidate is not wired into HTTP routes, OIDC callback handling, Gateway startup, or any live database. Synthetic tests do not prove live tenant isolation, migration backup/restore, or target-host acceptance.

## Next gate

After WSP-01B is accepted and merged, independently review the resolver, then build the tenant authorization adapter using fresh canonical membership reads in the same transaction as each protected resource operation. Do not enable route-level tenancy until every resource store has an explicit tenant/owner boundary and adversarial HTTP/store tests.