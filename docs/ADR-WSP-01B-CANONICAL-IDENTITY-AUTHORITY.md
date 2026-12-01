# ADR-WSP-01B — Canonical Identity Authority and Trusted Issuer Context

**Status:** Proposed for review; no runtime change authorized by this ADR  
**Scope:** DCP control-plane identity and tenancy only  
**Source baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Depends on:** WSP-01A contracts (#183), WSP-01B source inventory (#184)

## 1. Decision summary

1. The OIDC session database is an authentication-session store, not the canonical tenant/principal authority.
2. Principal, tenant, tenant-membership and Workspace authority should be persisted at the DCP Gateway control-plane boundary, not inferred from OIDC roles or browser-selected tenant IDs.
3. Prefer additive identity tables in the existing Gateway control-plane database configured by `DCP_GATEWAY_DATABASE`, rather than introducing a parallel identity database, subject to target-host backup/restore verification and an explicit migration review.
4. The trusted OIDC-to-Gateway assertion must carry a cryptographically bound issuer context. The current HMAC assertion does not expose `iss` to the Gateway verifier, so the existing `subject` value alone is not a sufficient global principal key.
5. Keep the local single-Owner Auth Proxy as a distinct local administration mode. Do not silently translate its username into an external OIDC principal or tenant member.

This ADR recommends a persistence boundary; it does not implement it or authorize a migration.

## 2. Source evidence

### 2.1 OIDC issuer is verified upstream but dropped before Gateway identity resolution

At the inspected baseline:

- `tools/cloud_gateway/oidc_edge_signer.py` receives the verified OIDC identity, builds claims containing `iss`, `aud`, `sub`, `groups`, `iat` and `exp`, then calls `sign_verified_oidc_assertion`.
- `tools/cloud_gateway/oidc_assertion.py::sign_verified_oidc_assertion` validates issuer and audience, but the emitted Gateway headers contain only user/subject, role, session, timestamp, nonce and signature.
- The HMAC canonical message currently binds method, path, subject, role, session, timestamp and nonce. It does not bind issuer or audience.
- `tools/cloud_gateway/server.py::ProxyIdentityVerifier.verify` verifies that HMAC tuple and returns only `subject`, `role` and `session_id`. It has no verified issuer field to pass to a principal resolver.

**Consequence:** two different trusted issuers could produce the same `sub` string, and the Gateway has no signed issuer value with which to distinguish them. A future principal key must be based on the verified `iss` + `sub` pair, not `sub` alone.

### 2.2 OIDC session persistence is not tenant authority

- `tools/cloud_gateway/oidc_deployment.py` requires `DCP_OIDC_SESSION_DB_PATH` and constructs `OIDCSessionStore`.
- `tools/cloud_gateway/oidc_session_store.py` persists OIDC transactions and sessions. The session row contains session hash, subject, role, CSRF secret, creation/expiry and revocation timestamps.
- The session role has a database constraint of `owner` or `operator`; there is no issuer, internal principal ID, tenant, membership or membership-version field.
- The Gateway's `ProxyIdentityVerifier` verifies the signed request and replay nonce. It does not introspect the OIDC session database on each request.

**Consequence:** do not add tenant membership tables to the OIDC session database merely because it already stores OIDC sessions. That would couple Gateway authorization to an independently configured auth-service database without an existing transaction, availability or deployment contract.

### 2.3 Gateway database is the existing shared control-plane persistence boundary

- `tools/cloud_gateway/server.py` composes `RunnerStore` from `DCP_GATEWAY_DATABASE`.
- The same Gateway database contains runner lifecycle, audit and durable authentication nonces.
- `JobStore`, RunnerRegistry, ArtifactStore, Terminal stores, infrastructure stores and OIDC sessions are separate persistence boundaries.
- `RunnerStore` has no principal/tenant model today, but it is already a Gateway-owned durable SQLite store used by the service.

**Consequence:** the least disruptive candidate is additive identity tables in the Gateway control-plane database, while keeping job/artifact/domain stores separately owned and adding scoped ownership references through their own reviewed migrations. This avoids inventing a second identity DB and avoids conflating OIDC session state with authorization authority.

### 2.4 Local Auth Proxy is a different trust mode

- `tools/local_auth_proxy.py` authenticates one configured local Owner credential and keeps sessions in process memory.
- Its `sign_gateway` signs the local username with Gateway role `owner`; it does not carry OIDC issuer or external principal identity.
- The local stack creates its own Gateway HMAC secret and disables provisioning by default.

**Consequence:** local Owner mode must remain distinct from normal all-account OIDC admission. Never infer a personal tenant or external principal from the local username.

## 3. Recommended logical model in the Gateway control-plane database

The following are logical entities. Physical schema and migration order require a separate implementation PR.

| Table | Key / required fields | Invariants |
|---|---|---|
| `identity_principals` | `principal_id` UUID PK, exact `issuer` + case-sensitive `subject`, status, timestamps; UNIQUE(`issuer`, `subject`) | V1 maps one verified external identity to one stable principal; never keyed by email/display name. Account linking is deferred and must use a separate verified flow. |
| `tenants` | `tenant_id` UUID PK, `tenant_type`, `status`, version | Personal or organization; lifecycle explicit |
| `tenant_memberships` | `tenant_id`, `principal_id`, role, status, grantor, timestamps, version; composite UNIQUE | Personal tenant admission idempotent; organization membership explicit |
| `workspace_memberships` | `workspace_id`, `tenant_id`, `principal_id`, role, status | Workspace membership must agree with tenant membership and workspace tenant |
| `identity_audit_events` | event ID, actor principal, tenant, action, decision, unique correlation ID, timestamp | Credential-free provisioning events committed atomically with identity rows |

Use foreign keys and composite constraints where supported. The selected tenant remains a request/UI selector only; every authorization decision re-resolves active membership from this store. Membership revocation and role changes must take effect without relying on stale client state.

## 4. Trusted assertion v2 requirements

The next ingress implementation slice must be separate and exact-head tested. V1 principal identity is the exact, case-sensitive issuer + subject pair. It intentionally does not merge two provider identities into one principal; account linking is deferred and must never be inferred from email, username or display name.

- Add a protocol version to the signed identity envelope.
- Carry issuer and audience as trusted headers/claims produced only by the verified edge signer.
- Include protocol version, issuer, audience, subject, role, session ID, method, canonical path, timestamp and nonce in the HMAC canonical message.
- Gateway verifier must validate configured issuer/audience policy and return a typed identity context containing issuer + subject.
- Reject missing, duplicate, malformed, mismatched, replayed or downgrade identity fields.
- Keep role claims separate from tenant membership. A verified normal account with no privileged group must be eligible for least-privilege member admission only after account policy permits it; it must never become Owner/Operator by default.
- Preserve a separately authenticated local Owner path. Do not accept v1 identity envelopes as a general multi-account fallback.

Before implementation, define how local Owner mode and OIDC mode use distinct verifier configuration or a typed trust-mode discriminator. Do not weaken HMAC, Origin, CSRF or nonce replay protection to make the modes fit.

## 5. Why not use the OIDC session database as the canonical identity store?

| Option | Assessment |
|---|---|
| Add principals/tenants to `DCP_OIDC_SESSION_DB_PATH` | Rejected as default: separate auth-service deployment, no current Gateway session introspection, and OIDC session lifecycle is not the same as tenant/resource authority |
| Create a new identity SQLite DB | Rejected: introduces another DB, backup/restore/locking boundary and cross-store consistency problem without a demonstrated need |
| Add identity tables to `DCP_GATEWAY_DATABASE` | Preferred candidate: already Gateway-owned and durable, with existing migrations/audit/nonce lifecycle; requires verified target-host backup/restore and independent review |
| Move all domains into one DB | Rejected: violates separate domain DB ownership and creates unnecessary coupling |

If deployment topology later requires a shared transactional database, treat that as a separate approved adapter and migration project. Do not create cloud database resources as part of this ADR.

## 6. Required gates before runtime migration

- [ ] Run the read-only store inventory on the actual target host and retain restricted evidence.
- [ ] Confirm actual Gateway DB path, file permissions, WAL/journal state and all configured auxiliary stores.
- [ ] Demonstrate consistent backup of the Gateway DB and restore into an isolated temporary location; verify integrity and schema, without touching the original.
- [ ] Confirm the OIDC session DB is separately backed up and its deployment path/lifecycle documented.
- [ ] Independent review of trust-mode separation, issuer binding, principal uniqueness and no-privilege-escalation invariants.
- [ ] Specify additive schema versioning, idempotent migrations, rollback and legacy-unassigned quarantine.
- [ ] Add two-issuer same-subject tests, two-principal/two-tenant isolation tests, forged header/downgrade/replay tests and revocation tests.

## 7. Follow-up implementation order

1. **WSP-01B-Runtime-1:** read-only configured-store diagnostic (#185), then actual target-host run.
2. **WSP-01B-Runtime-2:** backup/restore rehearsal utility and evidence; do not mutate original stores.
3. **WSP-01B-Runtime-3:** trusted assertion v2 with issuer/audience binding and separate local-owner trust mode.
4. **WSP-01B-Runtime-4:** additive principal/external-identity/tenant/membership schema in the approved Gateway database.
5. **WSP-01B-Runtime-5:** principal resolution and idempotent personal-tenant admission, with no default platform authority.
6. **WSP-01C:** Workspace persistence and membership constraints.
7. **WSP-01D/E:** tenant-scoped Workspace API and button-driven UI.
8. **PST-01:** Project Studio after Workspace acceptance.

## 8. Non-claims

No identity database, schema, API, role mapping, issuer header, session, tenant or Workspace record is changed by this ADR. It does not enable OIDC deployment, all-account login, multi-account tenancy, cross-tenant isolation, cloud, production or Terminal execution.
