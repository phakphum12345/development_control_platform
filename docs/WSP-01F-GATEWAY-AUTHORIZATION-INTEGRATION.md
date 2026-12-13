# WSP-01F — Gateway Authorization Integration

**Status:** DESIGN / IN_PROGRESS — route enforcement is not claimed  
**Baseline:** `main@a9407522c8ad9a92411868d9c431d93a94bf1e0e`  
**Inputs:** WSP-01A–01D (canonical contract gate #232 closed; ownership inventory PR #224 merged), DCP-WP01B Gateway/Proxy Route Crosswalk; runtime prerequisites #248/#233 remain open

## 1. Goal

Connect verified identity and tenant membership to every protected Gateway and Local Auth Proxy operation. Authorization must occur at the data-access boundary, not only in the UI or route wrapper.

## 2. Required request context

The server constructs a typed immutable request context containing:
- principal ID resolved from verified issuer+subject; OIDC session also carries exact configured issuer, client audience and deployment environment namespace;
- active session ID, authentication time, configured issuer/client audience and trusted deployment environment namespace;
- selected tenant ID (selector only);
- current membership status and role/capabilities;
- request/correlation ID;
- actor kind (human, worker, service);
- policy version and authorization decision metadata.

Never trust client-supplied principal, role, worker identity, membership status or owner ID.

## 3. Route inventory template

Every route must have one row in the implementation crosswalk:

| Field | Required value |
|---|---|
| Method/path | Exact registered route and HTTP method |
| Handler | Source module and callable |
| Actor | Principal, worker, service or system |
| Authentication | Session/token/worker credential contract |
| Tenant selector | Session, explicit path selector or derived parent |
| Resource | Resource class and canonical owner relationship |
| Action/capability | Read/create/update/delete/cancel/retry/export/etc. |
| Store call | Tenant-scoped repository method |
| Transaction | Membership + resource operation serialization boundary |
| Audit | Event type and correlation |
| Negative tests | ID substitution, role denial, revoked membership, no disclosure |
| Side effects | Queue, file, provider, worker, infrastructure or event operation |

## 4. Enforcement pattern

1. Authenticate and validate session/token.
2. Resolve tenant selection and fresh membership.
3. Resolve resource by tenant-scoped key.
4. Evaluate action capability.
5. Perform protected operation in the same transaction/serialization boundary.
6. Emit required audit event.
7. Return a non-disclosing response.

Child resources (logs/events/artifacts) must join through their canonical parent owner. Background tasks must carry a server-issued context and revalidate authorization at execution time.

## 5. Route families to cover

- identity/session/tenant/membership;
- runner registration, status and lifecycle;
- job creation, listing, claim, heartbeat, status, cancel, retry and completion;
- job logs, events, streams and exports;
- artifact upload, metadata, preview, range and download;
- infrastructure list/inspect/start/stop/delete and idempotency;
- document projects, grants, proposals and workflow actions;
- local project registration, snapshot, build, preview and test;
- health/diagnostic/metrics endpoints that may reveal tenant metadata.

Refresh the list against exact current source; the existing crosswalk is not assumed complete for newly added routes.

## 6. Acceptance

Every registered protected route and side-effect path must map to an explicit capability and tenant-scoped store method. Tests must cover allowed owner, allowed share, wrong tenant, revoked membership, insufficient role, missing context, stale session, wrong worker lease, pagination and no-disclosure errors. A route is not accepted merely because the UI hides it.