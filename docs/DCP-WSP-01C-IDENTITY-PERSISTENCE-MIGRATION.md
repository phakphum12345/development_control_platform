# WSP-01C — Identity Persistence and Safe Migration Design

**Status:** DESIGN / IN PROGRESS — no runtime migration or data mutation is authorized by this change.  
**Repository:** `phakphum12345/development_control_platform`  
**Base:** `main` (2026-12-01 review context)  
**Dependencies:** WSP-01A contracts (PR #183); WSP-01B source inventory / diagnostics / backup primitives (PRs #184–#187); identity authority ADR (PR #186); OIDC assertion v2 (PR #188).

## 1. Purpose and exit boundary

Define a safe, additive persistence design for stable internal principals, tenants, memberships and session-to-principal resolution. This package does not activate multi-account authorization by itself.

WSP-01C may exit design only when:
- the canonical database and lifecycle are source-confirmed;
- schema, uniqueness, foreign-key, transaction and migration invariants are documented;
- legacy rows remain quarantined unless ownership is backed by authoritative evidence;
- rollback, backup and recovery-point requirements are explicit;
- synthetic SQLite migration tests cover upgrade, interruption, rerun, rollback rehearsal and adversarial identity collisions.

Runtime migration remains separately gated by verified target-host configured-path inventory, a successful backup/restore rehearsal for every affected store, independent review, and an explicit owner-approved maintenance window. Never migrate a live database from CI.

## 2. Source-backed current state

The current Gateway control-plane persistence is not yet a unified identity database:
- `tools/cloud_gateway/store.py` defines `RunnerStore` and creates runner lifecycle, audit and nonce tables in its configured SQLite file.
- `tools/cloud_gateway/server.py::ProxyIdentityVerifier` (main baseline before PR #188) verifies a signed subject/role/session tuple; it does not resolve an internal principal or tenant membership.
- `tools/cloud_gateway/oidc_session_store.py` persists OIDC sessions using a subject and role, and its existing session model predates stable local principal IDs and tenant membership.
- The OIDC assertion v2 work in PR #188 binds issuer and audience to the trusted assertion. It transports authenticated external identity context; it does not provision a principal or tenant.
- The existing control-plane stores have distinct paths and lifecycles. Do not assume that the runner lifecycle DB and OIDC session DB are the same file or transaction boundary.

The source inventory and PR #184–#187 describe configured path discovery, read-only inventory, one-database backup rehearsal and outstanding target-host evidence. These are prerequisites, not proof that live configured databases have been inventoried or restored on the owner's machine.

## 3. Canonical identity model

### 3.1 External identity key

Use the exact validated `(issuer, subject)` pair as the external identity key. Email, username, display name, provider group labels and client-supplied IDs are profile/claims only and must never be ownership keys.

Store a generated immutable internal `principal_id` (UUID) and enforce:
- unique exact issuer + subject;
- issuer is a validated HTTPS issuer from trusted assertion configuration;
- subject is opaque, case-sensitive and not normalized;
- principal status is active, disabled or quarantined;
- timestamps are UTC epoch/integer or one consistent canonical format;
- no implicit Owner, Operator, tenant-admin or platform-admin assignment.

### 3.2 Tables (logical schema)

The additive schema is proposed for the existing Gateway control-plane DB only after the exact canonical path and lifecycle are confirmed. It is not a mandate to merge all application stores.

| Table | Key / constraints | Purpose |
|---|---|---|
| `identity_principals` | PK `principal_id`; UNIQUE `(issuer, subject)` | Stable local identity mapped to verified OIDC identity |
| `identity_tenants` | PK `tenant_id`; FK `owner_principal_id` to principals; CHECK tenant_type; UNIQUE partial index on personal owner | Personal and organization tenant records; personal rows require one owning principal |
| `identity_memberships` | PK `membership_id`; UNIQUE `(tenant_id, principal_id)`; FK to principals/tenants | Tenant membership and least-privilege role |
| `identity_sessions` | PK session hash; FK principal_id; unique session hash | Optional local session-to-principal index only if session lifecycle can be transactionally and operationally coordinated |
| `dcp_identity_schema_migrations` | PK version; checksum; applied_at | Applied schema migration ledger; each migration checksum is verified before reuse |
| `identity_legacy_quarantine` | PK `(source_store, resource_type, legacy_id)` | Explicit classification of legacy records with no authoritative owner |
| `identity_audit_events` | PK `event_id`; FK principal/tenant; UNIQUE `correlation_id` | Credential-free identity provisioning audit events, committed atomically with identity rows |

Membership roles are limited to tenant-scoped values such as `member`, `viewer`, `contributor`, `maintainer`, `tenant_admin`. Platform authority is a separate policy domain and is never encoded as a tenant membership role.

For SQLite, `identity_tenants` must include nullable `owner_principal_id` referencing `identity_principals(principal_id)`. A `personal` row must have a non-null owner; an `organization` row must not use this field as its membership list. Enforce exactly one personal tenant per principal with `CREATE UNIQUE INDEX uq_identity_personal_tenant_owner ON identity_tenants(owner_principal_id) WHERE tenant_type = 'personal'`. This partial unique index is mandatory, not an optional optimization. Provisioning must use one transaction and, on a uniqueness conflict, re-read the existing personal tenant and verify its owner before continuing. An organization tenant may have many active memberships. Revocation must be represented as a state transition and take effect on the next authorization decision.

### 3.3 Session boundary

PR #188 establishes issuer/audience-bound trusted assertion transport. A follow-up runtime adapter must resolve `(issuer, subject)` to `principal_id` and re-check principal status on each authenticated request. It must not trust a browser-supplied `principal_id`, `tenant_id`, role, membership, or selected tenant.

Do not duplicate OIDC secrets, refresh tokens, raw ID tokens, CSRF secrets or bearer tokens into the identity tables. If a session mapping is required, store only a digest/reference and minimal lifecycle metadata. Keep the OIDC session store's existing authority clear until a separate reviewed design proves a safe transaction and revocation strategy; do not create split-brain session authorities.

## 4. Tenant provisioning transaction

First successful verified member admission should use one idempotent server-side transaction:
1. Resolve or insert principal by exact `(issuer, subject)`.
2. Reject disabled/quarantined principal state.
3. Resolve or create exactly one personal tenant.
4. Insert active `member` membership if absent; never overwrite an existing elevated or revoked membership implicitly.
5. Record a credential-free audit event with actor/principal, tenant, action, decision and correlation ID.
6. Commit all related rows atomically.

Concurrent first-login requests must converge on the same principal, personal tenant and membership. Uniqueness conflicts must be re-read and validated, not converted into a second identity. A revoked membership must not be silently reactivated by login.

Organization membership requires an explicit invitation/approval or administrator grant path, with actor authorization and audit. No self-join to arbitrary organization tenant IDs.

## 5. Legacy resource migration and quarantine

No historical resource is assigned to the first user, current Owner, or a guessed tenant.

Migration classifications:
- `verified_owner`: authoritative owner evidence exists and is independently validated;
- `legacy_unassigned`: no authoritative owner evidence;
- `conflict`: conflicting or malformed ownership evidence;
- `unsupported_store`: store is outside the approved migration set.

Only `verified_owner` may be mapped automatically, and only under a documented deterministic mapping. All other legacy rows remain inaccessible to ordinary members and are recorded in quarantine metadata without copying sensitive payloads.

For each resource family, inventory every read, write, list, export, cancel, resume, delete, artifact-download, worker-claim and background cleanup path. Add tenant/principal ownership and tenant-leading indexes only after all paths are covered. Queries must scope by tenant in SQL, not fetch globally and filter in the UI.

## 6. Migration mechanics

Use additive, versioned, restart-safe migrations:
- open each SQLite connection with `PRAGMA foreign_keys = ON` before beginning the migration transaction; immediately read `PRAGMA foreign_keys` and require the value `1`; fail closed before any schema/data write if enforcement is unavailable;
- acquire the store's supported exclusive migration lock / transaction;
- verify the expected prior schema version and database identity;
- create new tables/indexes without dropping or rewriting existing tables;
- record migration version and checksum atomically with schema changes;
- preserve old rows and old columns;
- run integrity, foreign-key, uniqueness, row-count and schema checks;
- make each migration idempotent through version ledger and explicit preconditions;
- stop on unknown schema, WAL/SHM or rollback-journal state that violates the approved backup procedure;
- never auto-repair, delete, vacuum, checkpoint or rewrite an unknown store as part of migration.

If SQLite transactional DDL or a required index operation cannot meet the chosen lock/recovery contract, split the operation into an explicitly rehearsed sequence. Do not assume multiple SQLite files can be migrated atomically.

## 7. Backup, recovery and rollback

Before any live migration:
- enumerate every exact configured database path on the target host using the read-only diagnostic;
- capture database identity, schema version, sidecar/journal state and filesystem metadata;
- obtain an independently verified backup and isolated restore rehearsal for each affected database;
- define a cross-store maintenance/quiescence window if more than one database participates;
- preserve backup manifests and SHA-256 evidence outside the source database;
- verify a tested restore procedure and a named recovery point.

Rollback before any tenant-scoped writes may restore the verified pre-migration backup after quiescing all writers. Once new tenant-scoped data or membership changes have been accepted, rollback by blindly restoring an older database would lose user data; use a forward-fix or a separately tested compensating migration. Do not delete new identity rows to make rollback appear successful.

## 8. Required adversarial and migration tests

Synthetic disposable SQLite fixtures only:
- duplicate issuer/subject under concurrent first-login;
- same subject under different issuers produces distinct principals;
- case-sensitive subject handling;
- malformed/empty issuer or subject rejected;
- forged principal, tenant, role and membership fields ignored;
- disabled principal denied;
- quarantined principal denied on every admission attempt (separate from the legacy-resource quarantine cases);
- revoked membership not reactivated by login;
- two principals cannot obtain the same personal tenant;
- one principal may hold multiple explicit organization memberships;
- membership uniqueness and FK violations fail closed on a fresh connection and after reopening the database;
- every migration/runtime SQLite connection reports `PRAGMA foreign_keys = 1`; a deliberately orphaned membership insert is rejected;
- interrupted migration reruns safely;
- unknown/newer schema version stops without mutation;
- migration checksum mismatch stops without mutation;
- legacy rows without proof remain quarantined and unchanged;
- row counts and original payload hashes remain unchanged;
- foreign-key check and integrity check pass after migration;
- rollback rehearsal never overwrites the source DB;
- no token, secret, session cookie or raw identity assertion appears in logs/audit.

Add two-tenant negative tests for every resource route in the subsequent authorization package; WSP-01C persistence tests alone are not multi-tenant isolation acceptance.

## 9. Sequencing and gates

| Slice | Deliverable | Exit evidence |
|---|---|---|
| WSP-01C.1 | Canonical store/lifecycle decision and schema migration specification | Source references, exact DB owner/path, schema contract, ADR review |
| WSP-01C.2 | Synthetic SQLite migration implementation | Unit tests, idempotency/interruption/rollback rehearsal |
| WSP-01C.3 | Identity resolver and idempotent personal tenant provisioning | issuer+subject adversarial tests, concurrency tests, audit tests |
| WSP-01C.4 | Target-host inventory and backup/restore evidence | owner-host evidence, manifest, isolated restore and integrity proof |
| WSP-01C.5 | Live migration readiness review | independent review, all stores mapped, recovery point and owner approval |

WSP-01D Workspace API must not rely on tenant isolation until the identity resolver, membership re-check and resource ownership gates are accepted. WSP-01E Workspace Center UI may be developed against mocked contracts but must not be treated as authorization.

## 10. Explicit non-goals and safety

This design does not:
- migrate or modify any live user database;
- create a second identity database;
- change OIDC provider configuration, secrets, signing keys or account groups;
- enable cloud, production, public ingress, runner execution or terminal execution;
- assign historical resources to an arbitrary account;
- grant all accounts Owner or Operator privileges;
- claim Workspace runtime, multi-account isolation or end-to-end product completion.

**Current result:** design baseline recorded. Runtime implementation and target-host acceptance remain separate work and must preserve the gates above.


## Current implementation boundary — 2026-12-05

This document remains a design specification, not evidence that its full logical schema or migration has been implemented or accepted.

- WSP-01A PR #218 currently contributes identity/tenant/workspace JSON contracts only; it does not wire runtime authentication or tenant authorization.
- WSP-01B PR #219 currently implements the additive synthetic SQLite slice for principals, tenants, memberships, migration ledger, limited legacy quarantine and credential-free audit events. It does **not** implement the optional `identity_sessions` table described above.
- The current migration v1 quarantine enum intentionally excludes `verified_owner`; only `legacy_unassigned`, `conflict` and `unsupported_store` are accepted until a separate evidence-backed owner-mapping contract exists.
- No live configured Gateway/OIDC database has been selected, migrated or modified. Backup/restore and target-host acceptance remain prerequisites; CI uses synthetic databases only.
- Issuer/subject resolution, fresh membership authorization, resource ownership migration, route enforcement and revocation races remain separate dependent slices in #222–#224 and follow-on work. Design text here must not be interpreted as implementation proof or permission to migrate production stores.


## 12. Current-main reconciliation — 2026-12-18

The sections above preserve the original 2026-12-01 design baseline as historical evidence. They must not be read as the current implementation inventory.

**Current main:** fe53f64149b7d8860035bbfce7fd62ec5a83d37b.

Subsequent accepted implementation has changed the identity/session boundary:
- tools/cloud_gateway/identity_store.py owns connections to the canonical identity database and its validated schema boundary.
- tools/cloud_gateway/identity_resolver.py resolves the verified issuer + subject into the canonical principal, personal tenant and membership.
- tools/cloud_gateway/oidc_session_store.py persists OIDC session lifecycle with issuer/audience binding.
- tools/cloud_gateway/edge_session_store.py provides the Gateway's durable edge-session lookup using the existing identity database; it validates the edge-session schema, enables and verifies SQLite foreign-key enforcement on every connection, and joins principal, tenant and membership state on every session lookup. Inactive or revoked identity state therefore fails closed at the request boundary.
- Identity contract integration #232 and OIDC issuer/session integration #248 are closed on GitHub. Their closure does not prove that every legacy store has tenant ownership or that a live migration has occurred.

The design invariants in this document remain applicable:
1. Keep (issuer, subject) as the canonical external identity key; email/display name/group claims are not ownership keys.
2. Keep platform role separate from tenant membership role.
3. Resolve tenant/principal authority only from the verified server-side session; never trust browser tenant/principal/role selectors.
4. Preserve additive, checksum-validated migrations and quarantine ambiguous legacy ownership.
5. Keep every store's configured path, transaction boundary, backup and restore behavior independently verified. Do not infer a single atomic transaction across JobStore, ArtifactStore, RunnerStore or other databases.
6. Do not run a live migration or mutate a configured production database from CI or this design PR. A live migration still requires read-only target-host path inventory, a verified isolated backup/restore rehearsal for each affected store, explicit maintenance authorization and rollback evidence.

WSP-03 route authorization remains active under #234. The current Gateway uses the durable session and tenant-scoped JobStore APIs for selected job/artifact routes, but route-family coverage, durable authorization-denial audit records, and membership/revocation serialization remain tracked by #234/#235/#236. Do not claim complete cross-tenant isolation from the identity/session implementation alone.

This document remains a design/runbook reference. It does not perform or authorize a runtime migration, tenant backfill, secret change, provider change, deployment or production database operation.
