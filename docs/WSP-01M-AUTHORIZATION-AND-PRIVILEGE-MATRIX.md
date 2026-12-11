# WSP-01M — Authorization and Privilege Matrix

**Status:** DESIGN / IN_PROGRESS — must be reconciled with merged identity contracts and runtime policy  
**Original design baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
**Current reconciliation:** `main@c3da7d84ec448ee23d5e72de0836a40ba06e9a4b` (2026-12-11) — design only; not implementation or security acceptance evidence  

## 1. Purpose

Define a least-privilege authorization vocabulary for all-account, multi-tenant DCP. Authentication establishes a principal; it does not grant tenant membership, ownership, or administrative capability. Every authorization decision must be enforced server-side and bound to the resource owner.

## 2. Principal and tenant model

- Principal: stable local ID mapped to the verified OIDC `iss` + `sub` pair.
- Tenant: personal or organization boundary with an immutable tenant ID and explicit status.
- Membership: principal-to-tenant relationship with role, status, grantor, timestamps and revocation state.
- Resource owner: canonical tenant ID on the resource root; child resources inherit through verified parent relationships.
- Worker: execution identity with no standing tenant membership; it receives job-scoped authority only through a current lease.
- Service principal: non-human identity with explicit audience, application scope, tenant scope (where applicable), expiry and revocation.

## 3. Role definitions

### Tenant membership roles

| Role | Scope | Allowed | Explicitly not allowed |
|---|---|---|---|
| `member` | Own personal tenant and explicitly joined organization tenants | Use capabilities granted by that tenant; manage own permitted resources | Grant roles, administer other tenants, global operations |
| `tenant_admin` | One organization tenant | Manage that tenant's membership and settings within policy | DCP-global administration, other-tenant access, self-escalation |

### Workspace membership roles

The WSP-01A `workspace-membership.schema.json` contract defines `viewer`, `contributor`, `maintainer` and `tenant_admin` as workspace-scoped role values. These grants are constrained to the referenced workspace and its tenant; they do not create or imply a platform authority.

| Role | Scope | Allowed | Explicitly not allowed |
|---|---|---|---|
| `viewer` | Explicitly shared workspace/resource scope | Read explicitly shared resources | Mutations, membership changes, worker control |
| `contributor` | One granted workspace | Create and update resources within that workspace | Membership administration or global operations |
| `maintainer` | Assigned workspace | Manage workspace resources and collaborators within policy | DCP-global administration or cross-tenant access |
| `tenant_admin` | Workspace inside the admin's own tenant | Apply tenant-admin policy to that tenant's workspace | Any authority over another tenant or DCP-global controls |

Platform authorities (`platform.owner`, `platform.operator`, `platform.audit.read`) are separate from both tenant and workspace membership roles and must be explicitly granted in the trusted platform context. They are never inferred from ordinary login or tenant/workspace role. A tenant operator capability, if required, must be a separately scoped capability grant rather than a new global role.

Worker and service are actor kinds, not human membership roles:
- `worker`: active lease only; may operate on one leased job and its authorized evidence.
- `service`: explicit audience/scope grant; may call named versioned APIs only.

Roles are not interchangeable with identity-provider group names. A normal verified account receives only the least-privilege `member` admission path and explicit grants. No ordinary login is automatically a platform owner or operator.

## 4. Authorization decision sequence

For each protected operation:

1. Validate transport, session, CSRF/origin and request size constraints.
2. Verify the authenticated principal and active session; reject expired, revoked or disabled identities.
3. Resolve selected tenant from server-side session/request context.
4. Load current membership and status from authoritative storage.
5. Evaluate capability for the requested action and resource type.
6. Load the resource using a tenant-scoped key or query; never fetch globally and filter only in application memory.
7. For child resources, verify the full parent ownership chain.
8. For worker actions, validate job ID, tenant owner, lease token/generation, expiry and worker identity atomically.
9. Execute authorization and protected mutation in one transaction or equivalent serialization boundary.
10. Append an audit event with actor, tenant, action, resource class, decision, reason code and correlation ID; redact credentials and sensitive payloads.

If identity, membership, policy, storage, lease or audit dependencies are unavailable, protected operations fail closed.

## 5. Capability matrix

| Capability | member | viewer | contributor | maintainer | tenant_admin | platform authority | worker | service |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Read own permitted project/job | Yes | Shared only | Granted workspace | Assigned workspace | Tenant policy | Explicit platform scope | Leased job only | Explicit API scope |
| Create tenant job | Granted | No | Granted workspace | Assigned workspace | Tenant policy | Explicit platform scope | No | Explicit API scope |
| Cancel/retry job | Own + policy | No | Own + policy | Assigned scope | Tenant policy | Explicit platform scope | No (only report completion) | Explicit API scope |
| Read job logs/events | Own/shared | Shared only | Granted workspace | Assigned workspace | Tenant policy | Explicit platform scope | Leased job only | Explicit API scope |
| Download artifact | Own/shared grant | Shared grant | Granted workspace | Assigned workspace | Tenant policy | Explicit platform scope | Lease-scoped upload/read only | Explicit API scope |
| Manage membership | No | No | No | No | Own tenant only | Explicit platform policy | No | No |
| Assign tenant roles | No | No | No | No | Limited tenant roles; cannot grant platform authority | Explicit audited scope | No | No |
| Enroll/revoke runner | No | No | No | Assigned workspace scope only | Tenant policy | Explicit platform authority | Self-attestation only | Explicit API scope |
| Provision infrastructure | No by default | No | No | No | No by default | Separate approval + gates | No | Explicit disabled-by-default grant |
| Change global security policy | No | No | No | No | No | Separate owner/break-glass process | No | No |
| Read audit events | Own permitted scope | No by default | Granted scope | Assigned scope | Own tenant | Explicit platform scope | Own execution trace only | Explicit API scope |

“Tenant policy” and “explicit scope” require concrete capabilities and server-side enforcement; they are not blanket permissions.

## 6. Denial and information-disclosure behavior

- Cross-tenant resource IDs must not disclose whether a resource exists. Use a consistent not-found/denied contract appropriate to the API.
- Lists, counts, search, filters, pagination cursors, exports, websocket/SSE subscriptions, metrics and cleanup tasks must carry tenant scope before data is read or aggregated.
- Do not return role membership, tenant names, worker IDs, artifact metadata or existence hints to unauthorized callers.
- Audit logs may record the internal denial reason but must not expose it to the caller when it would disclose another tenant's state.

## 7. Revocation and concurrency semantics

- Define the serialization point for membership revocation and protected operations.
- A protected write must observe membership state at its commit boundary, not only at request entry.
- Lease operations must use a monotonically increasing generation or equivalent fencing token.
- Lease expiry/reassignment invalidates all prior worker authority, including late logs, result completion and artifact upload.
- Document workflow grants must be checked at the protected transaction boundary.
- Race tests must cover revoke-vs-write, revoke-vs-download, lease-expiry-vs-upload, reassignment-vs-completion and duplicate idempotency keys across tenants.

## 8. Implementation mapping and acceptance checklist

- [ ] Map every Gateway/Proxy route to actor, tenant selector, resource class, action and capability.
- [ ] Map every store method to a tenant-scoped query/write.
- [ ] Map background workers, schedulers, cleanup, exports and event streams to the same policy.
- [ ] Verify identity contract and resolver constraints agree.
- [ ] Verify role grant/revocation cannot be self-escalated.
- [ ] Add two-tenant HTTP tests for all protected route families.
- [ ] Add race tests for membership and lease serialization.
- [ ] Verify errors, logs, traces and metrics do not leak cross-tenant data.
- [ ] Record exact-head CI and target-host evidence before acceptance.

This matrix is a design contract, not evidence that the current Gateway enforces these roles or capabilities.