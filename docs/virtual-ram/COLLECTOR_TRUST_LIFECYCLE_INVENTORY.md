# VRAM-07 Collector Trust Lifecycle — Source-of-Truth Inventory

Status: **Phase 0 inventory; design and implementation remain gated.**

Baseline: `main@d82c53af68b17b2954d914e75cb55c6d782e2ea6` (2026-12-11).

Related work:
- #298 — VRAM parent.
- #330 / PR #331 — signed evidence envelope and verifier foundation.
- #332 — managed collector enrollment, key lifecycle and shared replay guard.
- #248 / #326 — OIDC issuer, audience, canonical principal and personal-tenant integration.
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
- Its module docstring explicitly says it is **not wired into Gateway request handling**.

Implication: this is the intended identity substrate, but it cannot yet be assumed to provide the authenticated route context required by collector enrollment. #248/#326 and #234 remain gates.

### 2.2 OIDC login and session persistence

Sources:
- `tools/cloud_gateway/oidc_auth_service.py`
- `tools/cloud_gateway/oidc_session_store.py`
- `tools/cloud_gateway/oidc_session_migrations.py`

Observed behavior:
- The callback verifies the ID token and configured issuer, maps provider groups to a platform role, then calls `OIDCSessionStore.create_session(issuer, client_id, subject, role)`.
- The inspected callback does not call `resolve_verified_identity` to bind the login to the canonical principal and personal tenant.
- The session store persists opaque session hashes, issuer, audience, subject, role, CSRF secret, timestamps and revocation state in a durable SQLite database.
- The OIDC transaction store consumes state once and binds it to a browser binding. This is OIDC login replay protection, **not** the VRAM collector-evidence nonce registry.
- Session schema migrations are explicit/offline operations; they are not proof that collector enrollment or a shared replay store exists.

Implication: do not treat an OIDC session role or a body-supplied tenant/device claim as collector-enrollment authority. Resolve current canonical identity and membership through the accepted #248/#326/#234 path.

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
- The identity migration defines append-only `identity_audit_events`, currently constrained to the `personal_tenant.provisioned` event. It is not yet a general collector-trust lifecycle ledger.
- `RunnerStore` has a SQLite runner lifecycle `audit` table and `auth_nonces`; those records are runner-specific and must not be repurposed as the authoritative VRAM collector trust registry without a reviewed ownership/schema decision.
- The read-only store inventory enumerates configured SQLite and file stores, including an optional OIDC session database. It reports metadata/schema only; it deliberately does not read application rows or secrets.
- The SQLite backup helper creates a non-overwriting backup, verifies integrity and rehearses an isolated restore for one specified store. This is not yet proof of coordinated multi-store backup/restore, key recovery, or trust-registry/replay-state consistency.
- Issue #243 remains open for authoritative operational backup/restore and audit controls.

Implication: no authoritative shared collector trust store, lifecycle audit sink, or recovery contract is accepted by this inventory.

## 3. Required authority map before implementation

| Concern | Required authority | Current evidence | Gate |
|---|---|---|---|
| Actor identity | Verified issuer + subject mapped to canonical principal | Resolver exists; OIDC callback integration gap recorded | #248, #326 |
| Tenant membership | Current active membership resolved server-side | Identity schema/resolver exists; complete route enforcement remains open | #234 |
| Enrollment authorization | Owner/admin action scoped to tenant and device | No accepted collector enrollment route found in inspected sources | #234, #248 |
| Device binding | Authoritative enrolled device identity and ownership | Must be reconciled with existing device identity/resource model; do not trust envelope claims | #234, #245 |
| Key custody | Approved protected secret-management write boundary | Only read-only Key Vault reader inspected | Security design/review required |
| Key rotation/revocation | Versioned server-side key registry and bounded propagation | Not established by inspected sources | #332 |
| Replay prevention | Atomic shared store keyed by key ID + nonce, with bounded expiry | PR #331 foundation is process-local only | #332 |
| Audit | Authoritative append-only lifecycle events with actor/tenant/device/key reference | Existing audit stores are domain-specific | #243, #234 |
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

1. **#248 / #326:** complete OIDC issuer/audience/session integration with canonical principal and personal tenant; verify current membership and revocation behavior.
2. **#234:** complete protected Gateway/Local Auth Proxy route authorization and tenant/device/resource scoping.
3. **#243:** accept authoritative audit and recovery design for trust lifecycle state; establish coordinated backup/restore boundaries.
4. **#245:** accept external-client service identity, audience/scope and revocation contract for Research OS and other clients.
5. **#332 implementation:** only then finalize store and key-lifecycle design, implement synthetic enrollment/rotation/revocation and shared replay concurrency tests, and complete independent security review.
6. **Deployment:** production secret provisioning and remote collector enrollment require a separate explicit approval and named environment.

## 6. Safety boundary

This document is a read-only source inventory. No runtime code, schema, database, credentials, secrets, cloud resource, deployment, host probe or memory setting was changed.

Until all gates pass:
- no production key generation/provisioning or collector enrollment;
- no real remote collector evidence accepted;
- no host probes or privilege escalation;
- no ZRAM, swap, pagefile, service, package, kernel, SSH or Chrome Remote Desktop changes;
- no secrets in source control, configuration backups, ordinary API responses, logs or issue comments.

## 7. Acceptance for this inventory slice

- [x] Source references and current authority boundaries recorded against exact main SHA.
- [x] Identity/OIDC mismatch and missing Gateway wiring called out.
- [x] Read-only Key Vault capability distinguished from key lifecycle management.
- [x] Existing audit/store/backup components classified without claiming coordinated DR.
- [x] Blocking dependencies and safe execution order recorded.
- [x] No runtime, secret, host or production mutation performed.
- [ ] Independent review and exact-head documentation CI.
- [ ] Downstream dependencies #234, #243, #245, #248 and #326 accepted before collector lifecycle implementation.
