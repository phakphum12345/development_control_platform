# WSP-01A — Identity, Tenant and Workspace Data Contracts

**Work package:** WSP-01A  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
**Related requirement:** Issue #174 (UB-02)  
**Status:** Contract/schema foundation prepared for current-main integration; runtime tenancy is NOT implemented or accepted. Identity-context v2 makes the trusted OIDC session audience explicit without changing the canonical principal key.

**Integration checkpoint:** 2026-12-04 — rebased as a clean file-level transplant onto `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`; no identity runtime or existing resource data was changed.

## 1. Why this slice is required

The current gateway's `ProxyIdentityVerifier.verify()` validates a trusted-ingress HMAC assertion and returns only `subject`, `role` and `session_id`. The accepted role values are `owner` and `operator`. It does not currently establish a stable internal principal UUID, identity issuer, personal tenant, organization membership, or tenant-scoped authorization context.

The current Local Project API is owner-only and reads from the Local Project Registry. Job records and job events are persisted in the JobStore without a tenant/principal ownership column. Those primitives must not be described as all-account tenancy.

Issue #174 requires personal tenant provisioning for verified accounts, explicit organization membership, isolation at API and storage boundaries, legacy-unassigned resource quarantine, and adversarial tests. This package does not weaken or replace those requirements.

## 2. Contract files introduced

| Contract | File | Purpose |
|---|---|---|
| Trusted identity context v2 | `schemas/identity-context-v2.schema.json` | Canonical principal identity plus trusted OIDC audience in session context; platform authority is explicit and empty by default |
| Trusted identity context v1 | `schemas/identity-context.schema.json` | Retained legacy contract; new OIDC contexts must use v2 |
| Tenant | `schemas/tenant.schema.json` | Personal or organization tenant lifecycle |
| Workspace | `schemas/workspace.schema.json` | Workspace has mandatory tenant scope and creator |
| Workspace membership | `schemas/workspace-membership.schema.json` | Tenant/workspace/principal-scoped membership and tenant-level roles |
| Contract tests | `tests/test_workspace_identity_contracts.py` | Schema validity, least privilege, unknown-claim rejection and scope requirements |

## 3. Security invariants

1. Browser-provided identity, tenant, role, membership or authority headers are never authoritative.
2. Trusted ingress must authenticate the identity assertion. The application resolves or provisions the internal principal from the verified issuer + opaque subject pair; email/display name is not a stable identity key.
3. A verified account receives a personal tenant through an explicit, idempotent provisioning workflow. This schema does not itself create accounts or tenants.
4. No default platform Owner or Operator authority. `platform_authorities` may be empty; global platform authority is separate from tenant roles.
5. The optional selected tenant is a routing/UI selection only. Every request must re-resolve current tenant membership and effective role from the authoritative store. It is not a bearer authorization claim.
6. Tenant membership roles are `member`, `viewer`, `contributor`, `maintainer`, `tenant_admin`; Workspace membership roles are independently scoped to a Workspace and are `viewer`, `contributor`, `maintainer`, `tenant_admin`. The role labels overlap intentionally, but a matching string is not a role conversion or proof of membership in the other scope. Neither domain grants platform-global Owner/Operator powers.

### OIDC audience/session boundary (normative)

- The canonical principal key remains the exact `(issuer, subject)` pair. OIDC audience/client ID is **not** part of the principal key and must never create a second principal for the same issuer + subject.
- Identity-context v2 places the trusted OIDC audience in `session.audience`, not in `principal`. It is required when `session.authentication_method` is `oidc`.
- For the OIDC session flow, `session.audience` is the configured OIDC `client_id` / ID-token audience. The server derives it from validated `OIDCProviderConfig`; it must not come from callback parameters, browser headers/cookies, a selected tenant, or any other caller-controlled value.
- The ID token's `aud` and applicable `azp` are verified against that configured client before the audience is persisted in the durable session. Session lookup, CSRF validation and rotation must enforce the same audience binding.
- The original `schemas/identity-context.schema.json` remains the v1 compatibility contract. New OIDC identity contexts use v2; a v1 context does not prove an audience-bound session.
- This is a contract definition only. Wiring the identity resolver into OIDC login and consuming the resulting principal/tenant context on protected Gateway routes remain separate #248 and #234 implementation/acceptance work.
### Role-domain boundary (normative)

- **Tenant membership** is persisted in `identity_memberships`. The tenant authorization policy accepts only `TENANT_ROLES` and the database-backed authorization service obtains the role only from the joined `identity_memberships.role` row for the verified issuer + subject and selected tenant.
- **Workspace membership** is a separate contract in `schemas/workspace-membership.schema.json`. A Workspace membership must carry `workspace_id`, `tenant_id` and `principal_id`; its role is interpreted only within that Workspace membership record.
- `IdentityResolution.tenant_role` describes the principal's personal **tenant membership**. It is not a Workspace role and must not be copied into a Workspace membership.
- The four shared labels are independently valid in their respective scopes. Their spelling does not make the records interchangeable: authorization must use the authoritative membership row and its scope, never a role string copied from another record or supplied by a request.
- `member` is tenant-only and is not a Workspace membership role. Workspace roles do not create or imply tenant membership; tenant roles do not create or imply Workspace membership.
- Platform authorities remain a third, separate domain. No tenant or Workspace role maps to `platform.owner` or `platform.operator`.

The contract tests pin both independent vocabularies, the required Workspace scope fields, and rejection of the tenant-only `member` value by the Workspace schema. Runtime Workspace membership persistence/authorization is not claimed by this contract slice.
7. Every Workspace is bound to exactly one tenant. Membership carries workspace, tenant and principal IDs; repository constraints and authorization must verify that the referenced Workspace belongs to the same tenant.
8. Membership revocation and role changes must be effective on the next authorization decision; no long-lived stale role cache without version/revocation enforcement.
9. Legacy jobs, projects, artifacts, previews and grants without verified ownership remain unassigned/quarantined. Never infer ownership from current owner role, local username, repository name, file path or email.
10. Keep Research OS Friend as authority for AI provider/model policy; keep application domain databases separate from shared DCP identity.

## 4. Storage design constraints for WSP-01B

The next storage slice must use transactional constraints, not only API filtering. The implementation design must include:

- `principals`: unique exact, case-sensitive `(issuer, subject)`, internal UUID, lifecycle state and timestamps.
- `tenants`: UUID, type, lifecycle state, version and timestamps.
- `tenant_memberships`: tenant/principal composite uniqueness, role, state, grantor, version and revocation metadata.
- `workspaces`: UUID, tenant ID, type, name, state, creator, timestamps and optimistic version.
- `workspace_memberships`: workspace ID + tenant ID + principal ID, role, state, grantor and version.
- Composite foreign keys/unique keys ensuring Workspace and membership tenant IDs cannot diverge.
- Tenant-scoped indexes whose leading columns include tenant ID; all resource queries must include tenant scope.
- Append-only audit records for creation, role/grant changes, archive/restore and migration assignment.
- SQLite owner-only permissions using the existing private database helper; WAL/journal and backup behavior must be verified for the actual runtime filesystem.
- Explicit schema migration versioning, backup-before-migrate, transactional apply, rollback/recovery tests, and no automatic ownership assignment for legacy rows.

Exact SQL and migration scripts belong to WSP-01B after the data-store location, lifecycle, backup/restore and transaction model are verified. Do not add a second identity database or move domain databases into DCP without an architecture decision.

## 5. Migration and rollout strategy

1. **Inventory:** identify each resource store and its owner/tenant evidence. Record null/ambiguous ownership counts without changing rows.
2. **Additive schema:** add nullable tenant/principal references and supporting indexes first; preserve legacy IDs and payloads.
3. **Quarantine:** resources with no independently verified owner receive an explicit `unassigned`/quarantined state and are excluded from user-facing list/get/search/preview/download/run operations.
4. **Verified assignment:** only an explicit Owner-reviewed mapping backed by source evidence may assign legacy ownership; each assignment records actor, evidence, old/new values and timestamp.
5. **Enforcement:** enable tenant-scoped queries and composite constraints only after backfill evidence and negative tests pass.
6. **Rollback:** retain pre-migration backup and a tested rollback path; never rollback by making quarantined data globally visible.
7. **Cutover gate:** no all-account VERIFIED claim until cross-tenant read/write/delete tests cover every resource family and route/method family.

## 6. Current non-goals and blocked dependencies

- No OIDC provider configuration or production login changes.
- No changes to proxy HMAC headers or current identity verifier behavior in this schema-only slice.
- No tenant auto-provisioning runtime yet.
- No Workspace database, API or UI runtime yet.
- No reassignment of existing jobs/projects/artifacts.
- No cloud, paid resources, secrets, production settings or deployment changes.
- Organization membership and all-account tenancy remain blocked by open issue #174 until full runtime and adversarial acceptance.

## 7. Acceptance evidence for WSP-01A

The contract tests must prove:
- all four schemas are valid Draft 2020-12 schemas;
- minimal verified identity has no implicit platform authority;
- forged/unknown role claims are rejected by the contract;
- tenant and Workspace records require explicit IDs and lifecycle/version fields;
- membership cannot use a platform-global role.

These tests validate data contracts only. They do not prove signature verification, membership authorization, tenant isolation, persistence, migrations or runtime Workspace behavior.

## 8. Next package

WSP-01B: inspect the authoritative local data-store lifecycle and design/implement additive schema migrations for principals, tenants, tenant memberships and Workspaces. Before writing SQL, identify every store and its migration/backup path, then add migration/rollback and legacy-quarantine tests. Do not touch existing job/project rows in the first migration.
