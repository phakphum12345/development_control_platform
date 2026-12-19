# VRAM-07 Collector Trust Lifecycle — Source-of-Truth Inventory

Status: **Phase 0 inventory; design and implementation remain gated.**

Baseline: `main@8ac3ff6846ad7ac8c0fe2c64ab8e1c009fee4e77` (2026-12-19).

Related work:
- #298 — VRAM parent.
- #330 / PR #331 — signed evidence envelope and verifier foundation.
- #332 — managed collector enrollment, key lifecycle and shared replay guard.
- #248 / #326 — OIDC issuer, audience, canonical principal and personal-tenant integration (**CLOSED**, including PR #334).
- #234 — protected Gateway authorization.
- #243 — backup, restore and authoritative audit controls.
- #245 — Research OS and external-client integration boundary.

## 1. Executive finding

The repository contains useful identity, OIDC, tenant authorization, SQLite persistence, audit and Azure Key Vault read primitives. The inspected sources do **not** establish a complete, authoritative collector trust lifecycle.

In particular, the current source does not demonstrate all of the following as one accepted path:
1. an authenticated owner/admin authorizes enrollment against a canonical principal and active tenant membership;
2. the server binds a collector key to a canonical tenant, device, platform and collector identity;
3. protected key material is generated, provisioned, rotated and revoked through an approved write-capable secret-management boundary;
4. revocation and replay state are shared atomically across all verifier instances;
5. each lifecycle transition is recorded in an accepted authoritative audit system and covered by recovery controls.

Therefore this inventory does not authorize key provisioning, collector enrollment, remote evidence acceptance, or multi-instance deployment. Until the downstream gates are accepted, remote collector evidence must remain UNKNOWN/BLOCKED.

## 2. Existing authority and persistence components

### 2.1 Canonical identity and tenant resolution

Source: `tools/cloud_gateway/identity_resolver.py`.

- `resolve_verified_identity(connection, issuer, subject, now, ...)` accepts a verified issuer/subject pair from a trusted server-side caller.
- It validates issuer and subject, checks the v1 identity schema, and uses a `BEGIN IMMEDIATE` transaction.
- It resolves or provisions a principal, personal tenant and membership; disabled/quarantined principals, suspended tenants and revoked/invited memberships fail closed.
- The module writes an append-only `identity_audit_events` record for personal-tenant provisioning.
- `tools/cloud_gateway/oidc_auth_service.py::complete_callback` now invokes `resolve_verified_identity` after ID-token verification, passing the verified issuer and subject into the canonical identity database.
- The resolver returns principal, personal-tenant and membership identifiers; the callback supplies those IDs to the durable session store and includes them in the server-side session context.
- The resolver remains a narrow personal-tenant bootstrap path. It does not authorize arbitrary tenant resources or replace per-request resource authorization.

Implication: the previously recorded OIDC-to-canonical-identity wiring gap is closed by #248/#326 (PR #334). Collector enrollment still requires #234 to authorize a protected route and re-resolve current membership/device ownership at the operation boundary.

### 2.2 OIDC login and session persistence

Sources:
- `tools/cloud_gateway/oidc_auth_service.py`
- `tools/cloud_gateway/oidc_session_store.py`
- `tools/cloud_gateway/oidc_session_migrations.py`

Observed behavior:
- The callback verifies the ID token and configured issuer, maps provider groups to a platform role, then calls `resolve_verified_identity` with the verified issuer and subject before session creation.
- It passes the resolved principal, personal tenant and membership IDs into `OIDCSessionStore.create_session`; the session is bound to issuer, audience, subject and canonical identity identifiers.
- The edge-session store revalidates the principal, tenant and membership against the canonical identity database; tests cover membership revocation without relying on a session cache.
- The OIDC transaction store consumes state once and binds it to a browser binding. This is OIDC login replay protection, **not** the VRAM collector-evidence nonce registry.
- Identity and edge-session schema migrations remain explicit/offline operations. They do not create collector enrollment, managed key storage or a shared evidence-replay service.

Implication: the OIDC-to-canonical-identity binding is now implemented and accepted by #248/#326. Do not treat the session role or a body-supplied tenant/device claim as collector-enrollment authority; protected collector operations still require #234 resource authorization and current membership checks.

### 2.3 Tenant authorization

Source: `tools/cloud_gateway/tenant_authorization.py` and `tools/cloud_gateway/tenant_authorization_service.py`.

- The authorization context is documented as trusted server-resolved context, not request fields.
- The authorization function checks active principal, tenant and membership state, tenant/resource match, visibility, role and action.
- Issue #234 remains open for complete protected Gateway and Local Auth Proxy route/method coverage.

Implication: a future enrollment API must use the same canonical route authorization and resource scope. The helper's existence alone does not prove all routes are protected.

### 2.4 Secret-management capability

Source: `tools/cloud_gateway/key_vault.py`.

- `KeyVaultSecretReader` validates an Azure Key Vault HTTPS origin, obtains a Managed Identity token and performs a bounded GET for a secret.
- It uses a no-redirect transport and returns a secret value to its caller.
- The inspected module is read-only. It does not create, update, rotate, disable or delete secrets; it does not define collector enrollment, key custody policy, access grants, revocation propagation or lifecycle audit.

Implication: this reader is not an enrollment/key-management service. Do not infer a write-capable secret-management contract from its presence. An approved write/provision/rotation/revocation interface and its permission/audit model must be identified or separately designed and reviewed before implementation.

### 2.5 Audit and operational persistence

Sources:
- `tools/cloud_gateway/identity_migrations.py`
- `tools/cloud_gateway/store.py`
- `tools/dcp_store_inventory.py`
- `tools/dcp_store_backup.py`

Observed boundaries:
- The identity migration defines append-only `identity_audit_events`, currently constrained to `personal_tenant.provisioned`; it is not itself a general collector-trust lifecycle ledger.
- `authorization_audit_migrations.py` defines a separate, explicit schema on the canonical identity database. `AuthorizationAuditStore` provides a general append-only, sequence-ordered SHA-256 hash-chained authorization decision ledger with actor, tenant/platform scope, resource, action, decision, reason and request/correlation fields.
- Gateway OIDC composition constructs `AuthorizationAuditStore` only when the configured canonical identity database already has the required migrated schema. Gateway startup does not apply the audit migration; missing/invalid schema prevents OIDC Gateway startup rather than silently creating it.
- This general audit facility is a potential substrate for trust-lifecycle events, but this inventory found no accepted VRAM-specific lifecycle event contract, enrollment/rotation/revocation integration or recovery verification using it.
- `RunnerStore` has a SQLite runner lifecycle `audit` table and `auth_nonces`; those records are runner-specific and must not be repurposed as the authoritative VRAM collector trust registry without a reviewed ownership/schema decision.
- The read-only store inventory enumerates configured SQLite and file stores, including an optional OIDC session database. It reports metadata/schema only; it deliberately does not read application rows or secrets.
- The SQLite backup helper creates a non-overwriting backup, verifies integrity and rehearses an isolated restore for one specified store. This is not yet proof of coordinated multi-store backup/restore, key recovery, or trust-registry/replay-state consistency.
- Issue #243 remains open for cross-store recovery, operational audit controls, RTO/RPO and recovery evidence.

Implication: a general authorization audit ledger exists, but no accepted managed collector trust store, VRAM lifecycle event integration or coordinated recovery contract is established.

## 3. Required authority map before implementation

| Concern | Required authority | Current evidence | Gate |
|---|---|---|---|
| Actor identity | Verified issuer + subject mapped to canonical principal | OIDC callback calls `resolve_verified_identity`; durable session binds principal/tenant/membership and issuer/audience | #248/#326 CLOSED; #234 remains the protected-operation gate |
| Tenant membership | Current active membership resolved server-side | Canonical identity and edge-session checks exist; protected resource routes must still reauthorize current membership | #234 |
| Enrollment authorization | Owner/admin action scoped to tenant and device | No accepted collector enrollment route found in inspected sources | #234, #248 |
| Device binding | Authoritative enrolled device identity and ownership | Must be reconciled with existing device identity/resource model; do not trust envelope claims | #234, #245 |
| Key custody | Approved protected secret-management write boundary | Only read-only Key Vault reader inspected | Security design/review required |
| Key rotation/revocation | Versioned server-side key registry and bounded propagation | Not established by inspected sources | #332 |
| Replay prevention | Atomic shared store keyed by key ID + nonce, with bounded expiry | PR #331 foundation is process-local only | #332 |
| Audit | Authoritative append-only lifecycle events with actor/tenant/device/key reference | General hash-chained authorization audit exists and is OIDC-Gateway-wired after explicit migration; VRAM lifecycle event semantics/use remain unaccepted | #243, #234, #332 |
| Recovery | Coordinated restore of trust registry, key references and replay state | Single-store backup helper exists; coordinated DR remains open | #243 |
| External clients | Versioned service identity, audience/scope and revocation contract | Integration boundary remains open | #245 |

## 4. Decisions and non-decisions

### Decisions supported by current evidence

1. Reuse the canonical identity and tenant model; do not create a second user, tenant, role or membership authority.
2. Enrollment must be owner/admin-authorized through a protected server route; collector-supplied issuer, tenant, device, role or trust status is never authoritative.
3. Keep the PR #331 signed-envelope verifier as a foundation only. Its process-local replay registry is not suitable for multi-worker/multi-instance production.
4. Keep the existing OIDC transaction nonce mechanism separate from collector evidence replay prevention.
5. Treat Key Vault read-only access as retrieval only; it is not permission to provision or rotate keys.
6. Keep remote-device evidence UNKNOWN until enrollment, authenticated scope, trust-anchor and shared replay checks all pass.

### Explicitly not decided

- Secret manager/provider and exact write-capable API.
- Key algorithm and custody model for production (HMAC shared-secret versus asymmetric signing).
- Enrollment proof and device ownership verification procedure.
- Trust registry schema, store location, transaction boundaries and migration strategy.
- Rotation overlap, revocation propagation and emergency-compromise procedure.
- Shared replay backend, atomicity model, TTL and multi-region behavior.
- Audit event schema, retention, actor attribution and recovery consistency.
- Deployment topology and number of verifier instances.

These decisions require source-backed dependency acceptance and an independent security review. They must not be guessed from the currently available SQLite or Key Vault read helpers.

## 5. Dependency gates and execution order

1. **#248 / #326 — COMPLETE:** issuer/audience verification is bound to canonical principal, personal tenant and membership in the OIDC callback/session path (PR #334). This is identity bootstrap, not authorization of each protected route.
2. **#234 — OPEN:** complete protected Gateway/Local Auth Proxy route authorization, fresh membership checks and tenant/device/resource scoping before a collector endpoint can be accepted.
3. **#243 — OPEN:** accept authoritative audit and cross-store recovery design for trust lifecycle state; establish coordinated backup/restore boundaries.
4. **#245 — OPEN:** accept external-client service identity, audience/scope and revocation contract for Research OS and other clients.
5. **#332 implementation:** only after the above authority and recovery contracts are accepted, finalize store and key-lifecycle design, implement synthetic enrollment/rotation/revocation and shared replay concurrency tests, and complete independent security review.
6. **Deployment:** production secret provisioning and remote collector enrollment require separate explicit approval and a named environment.

## 6. Safety boundary

This document is a read-only source inventory. No runtime code, schema, database, credentials, secrets, cloud resource, deployment, host probe or memory setting was changed.

Until all gates pass:
- no production key generation/provisioning or collector enrollment;
- no real remote collector evidence accepted;
- no host probes or privilege escalation;
- no ZRAM, swap, pagefile, service, package, kernel, SSH or Chrome Remote Desktop changes;
- no secrets in source control, configuration backups, ordinary API responses, logs or issue comments.

## 7. Acceptance for this inventory slice

- [x] Source references and current authority boundaries recorded against exact `main@8ac3ff6846ad7ac8c0fe2c64ab8e1c009fee4e77`.
- [x] OIDC callback canonical principal/personal-tenant binding and durable session linkage verified against current source.
- [x] OIDC callback/session tests and identity-resolver tests identified, including revoked-membership revalidation.
- [x] Read-only Key Vault capability distinguished from key lifecycle management.
- [x] General hash-chained authorization audit ledger distinguished from the narrower identity provisioning audit and from an unimplemented VRAM trust lifecycle.
- [x] Existing store/backup components classified without claiming coordinated DR.
- [x] #248/#326 marked complete; #234/#243/#245 remain blocking dependencies for collector lifecycle implementation.
- [x] No runtime, secret, host or production mutation performed.
- [ ] Independent review and exact-head documentation CI.
- [ ] Downstream dependencies #234, #243, #245, #248 and #326 accepted before collector lifecycle implementation.
