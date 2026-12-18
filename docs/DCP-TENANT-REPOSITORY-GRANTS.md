# Tenant-to-GitHub Repository Grants

**Status:** Grant foundation merged (#369); Gateway grant-route and OIDC job-submission integration merged (#371) to `main@77019b058d27f44cc849a9e7573b5190f451c675`. Post-merge verification for #371 passed 4/4 main push workflows; #235/#236 adversarial and concurrency acceptance remain open.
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
- Extension migration v2 adds the verified submitting principal, issuer and audience to each reservation so completion/release decisions retain actor provenance. The v1-to-v2 upgrade is additive and checksum-validated.
- The migration is an explicit offline function. It is not called by Gateway startup and does not create a new identity database.

Live application of this extension is not part of this code change. It requires configured-path inventory, backup/restore rehearsal, and separate maintenance authorization.

## Authorization and audit semantics

- Only a currently active tenant administrator has the `repositories.manage` capability; platform Owner/Operator roles do not imply it.
- `authorize_verified_tenant_action` re-reads the issuer/subject principal, tenant and active membership inside a caller-owned SQLite transaction.
- Grants are stored against explicit action scopes. The initial supported scope is only `jobs.submit`; unknown or broader actions are rejected.
- Grant and revoke decisions append to the existing hash-chained authorization audit ledger using the same caller-owned SQLite transaction as the grant mutation. Audit and grant state therefore commit or roll back together.
- An absent, stale, inactive, wrong-tenant, wrong-installation, wrong-repository or wrong-action grant fails closed.
- Repository submission reservation captures `grant_version`. Revocation is rejected while an unexpired reservation is active. Expired reservations are released under the same SQLite write transaction before revocation.
- Reservation completion/release is explicit and independently audited as `jobs.submit.reservation_finish` in the same SQLite transaction as the status transition. Audit failure rolls the transition back. The route integration obtains platform repository metadata and immutable commit verification before reserving, performs only the local JobStore operation while the reservation is live, and finishes/releases the reservation on every handled path.

## Gateway integration — PR #371 merged to main (2026-12-18)

PR #371 merged this production composition and HTTP integration into main at `77019b058d27f44cc849a9e7573b5190f451c675`.

### Tenant grant management routes

- `GET /api/tenants/{tenant_id}/repository-grants`
- `POST /api/tenants/{tenant_id}/repository-grants`
- `DELETE /api/tenants/{tenant_id}/repository-grants/{grant_id}`

The route adapter derives issuer, subject, audience, principal and tenant only from the verified OIDC session. The path tenant must match that session. The grant store re-reads the live principal, tenant and membership in its transaction and requires tenant-admin `repositories.manage`; a platform Owner/Operator role does not substitute for the tenant capability. Writes require same-origin and CSRF validation. Caller-supplied tenant, principal, role, grantor, installation and repository IDs are rejected. Cross-tenant and absent-resource responses are non-disclosing.

The route adapter calls the GitHub App resolver before `grant_repository`. The resolver refreshes the configured installation repository catalog and returns only a private repository's configured installation ID, immutable GitHub repository ID and canonical full name. Public, uninstalled, malformed or renamed/mismatched repository metadata fails closed.

### OIDC job submission

The OIDC `POST /api/jobs` route no longer depends on the test-only `service.tenant_repository_authorizer` callback. It requires the canonical grant store and trusted GitHub App repository identity resolver. It verifies the request schema, repository identity and immutable commit SHA before calling `reserve_submission` for the exact tenant + installation ID + repository ID + `jobs.submit` action.

Once a reservation is acquired, the only protected operation performed before it is completed is the local JobStore create/idempotent lookup. The job event records grant ID/version and immutable repository and installation IDs. The route releases the reservation on JobStore failure; after a successful create it completes the reservation. If completion fails or the reservation is fenced/expired, a newly created queued job is cancelled and the request fails closed.

### Offline schema and composition

`server.main` wires the grant store only when the already-configured identity database validates the pre-existing identity and authorization-audit schemas and the separate grant extension schema. Gateway startup does not create the database or apply migrations. If the extension is absent or invalid, the grant store remains unavailable and grant/job operations fail closed. CI uses disposable SQLite databases and does not migrate a live identity database.

### Candidate validation scope

PR #371's integration tests exercise a real ephemeral HTTP server and disposable SQLite identity, audit and grant stores, including grant/list/revoke, forged identities, cross-tenant non-disclosure, tenant-admin capability, missing schema, audit rollback, job submission with grant provenance, immutable commit mismatch, platform repository drift, audit outage, reservation completion failure, restart reconstruction and concurrent HTTP submit-versus-revoke fencing.

PR #371 is merged and all four post-merge workflows are PASS. The full WSP-03 workstream is not yet accepted: the broader #235 adversarial route matrix, #236 revocation/concurrency acceptance, and #239 execution-time Runner grant/lease revalidation remain required. The tests do not prove live GitHub App credentials or an operator's production identity database; platform API responses are represented by a deterministic resolver fixture in the HTTP integration tests, while the GitHub App resolver itself has separate response-validation unit tests.

## Not enabled by this foundation

No production migration, tenant backfill, GitHub secret or credential change, repository grant creation for real tenants, Runner enrollment, command execution, Terminal enablement, Cloud Provisioning, provider activation or deployment is performed.


## Post-merge acceptance boundary — 2026-12-19

- PR #371 is merged. Its `Validate Control Plane`, `Cross-platform Recovery Acceptance`, `Local-first Minimal Emulator` and `DCP CEEP Continuous Audit` post-merge workflows all completed SUCCESS (4/4 PASS). This does not mark the full WSP-03 workstream complete.
- PR #373 adds the remaining tenant-scoped `GET /api/jobs/{job_id}/events` route slice and is undergoing exact-head CI. It does not close the full #234 route matrix.
- The PR #371 security review explicitly leaves live GitHub App/production identity-database acceptance outside CI. Runner execution must re-check current installation/repository availability and tenant grant/lease generation under #239.
- #235 remains responsible for the broad adversarial two-tenant route matrix; #236 remains responsible for membership/grant revocation and lease/concurrency races. No production migration, live grant creation, credential change, Runner enrollment or provider activation is performed by these merges.
