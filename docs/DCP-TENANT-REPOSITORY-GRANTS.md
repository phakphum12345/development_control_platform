# Tenant-to-GitHub Repository Grants

**Status:** Foundation implementation candidate; not wired into production Gateway routes.
**Parent:** #234 WSP-03 Gateway and Local Auth Proxy authorization coverage.
**Work item:** #368 WSP-03R canonical tenant-to-GitHub repository grants and revocation.
**Parent program:** #230 DCP Master Delivery Program.

## Authority model

A GitHub App installation catalog is platform-level connectivity evidence. It answers whether DCP can reach a repository through an installation. It does not answer whether a particular tenant has been granted permission to use that repository.

A successful repository-bound request must prove both independently:

1. The configured GitHub App installation is current and can access the exact repository.
2. The verified caller has an active, action-specific grant for the tenant, installation ID, immutable GitHub repository ID and requested action.

Repository owner/name is retained as display metadata. Repository identity is bound to immutable GitHub repository ID and installation ID, so a rename does not silently move a grant to a different repository.

## Schema and migration boundary

The foundation adds a separate, versioned extension migration to the existing canonical identity database:

- `tenant_repository_grants` stores tenant, installation, repository ID, canonical display name, action scopes, grant version, grantor, expiry and revocation evidence.
- A partial unique index permits only one active grant for a tenant/installation/repository identity.
- `tenant_repository_grant_reservations` records bounded repository-action reservations and captures the grant version used for the authorization decision.
- Migration version/checksum and every expected object are validated. Existing identity and authorization-audit schemas must already validate.
- The migration is an explicit offline function. It is not called by Gateway startup and does not create a new identity database.

Live application of this extension is not part of this code change. It requires configured-path inventory, backup/restore rehearsal, and separate maintenance authorization.

## Authorization and audit semantics

- Only a currently active tenant administrator has the `repositories.manage` capability; platform Owner/Operator roles do not imply it.
- `authorize_verified_tenant_action` re-reads the issuer/subject principal, tenant and active membership inside a caller-owned SQLite transaction.
- Grants are stored against explicit action scopes. The initial supported scope is only `jobs.submit`; unknown or broader actions are rejected.
- Grant and revoke decisions append to the existing hash-chained authorization audit ledger using the same caller-owned SQLite transaction as the grant mutation. Audit and grant state therefore commit or roll back together.
- An absent, stale, inactive, wrong-tenant, wrong-installation, wrong-repository or wrong-action grant fails closed.
- Repository submission reservation captures `grant_version`. Revocation is rejected while an unexpired reservation is active. Expired reservations are released under the same SQLite write transaction before revocation.
- Reservation completion/release is explicit. The route integration must obtain platform repository metadata and immutable commit verification before reserving, perform only the local JobStore operation while the reservation is live, and finish/release the reservation on every path.

## Current integration boundary

The foundation store is not yet assigned to `server.main`, and no grant management HTTP endpoint is enabled. The OIDC `POST /api/jobs` path remains fail-closed when `service.tenant_repository_authorizer` is unavailable. Do not wire a permissive callback or substitute the GitHub App installation allowlist for a tenant grant.

The next integration slice must:
- obtain trusted installation ID, repository ID and canonical full name from GitHub App metadata (not request-supplied identifiers);
- expose tenant-admin-only grant/list/revoke routes with durable authorization decisions;
- connect `reserve_submission` and `finish_submission`/release to OIDC job submission without network I/O after reservation;
- prove grant revocation vs submit behavior under concurrent HTTP requests and process restart;
- preserve cross-tenant non-disclosure and no-JobStore-side-effect assertions.

## Not enabled by this foundation

No production migration, tenant backfill, GitHub secret or credential change, repository grant creation for real tenants, Runner enrollment, command execution, Terminal enablement, Cloud Provisioning, provider activation or deployment is performed.
