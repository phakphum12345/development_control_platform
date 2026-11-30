# WSP-01B — Authoritative Store Inventory and Migration Gate

**Work package:** WSP-01B (inventory and migration-readiness slice)  
**Depends on:** WSP-01A contracts, PR #183  
**Source baseline inspected:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Status:** Store inventory recorded; migration implementation is NOT yet authorized by this slice.

## 1. Decision

Do not create a parallel identity database and do not add tenant ownership columns to every resource store in one unreviewed migration.

The current Gateway composes several independently configured SQLite stores. The initial tenancy authority should be designed as one canonical identity/tenant persistence boundary, while resource stores receive additive ownership references only through separately reviewed migrations. The exact canonical location and cross-store consistency model remain an explicit architecture decision before runtime code is written.

The WSP-01A schemas are contracts only. No principal, tenant, membership or Workspace records are currently provisioned by them.

## 2. Source-verified store inventory

The following inventory is based on `tools/cloud_gateway/server.py` composition and the store constructors/schemas inspected at the baseline above.

| Store / component | Default location or configuration | Current persisted data and keying | Ownership / classification | Required tenancy treatment |
|---|---|---|---|---|
| `RunnerStore` | `DCP_GATEWAY_DATABASE`, default `dcp-gateway.sqlite3` | `runners`, `audit`, `auth_nonces`; globally unique runner and idempotency IDs | Platform-global lifecycle + security nonce/audit | Keep platform lifecycle privileged; add tenant references only to tenant-owned requests after policy design; nonce table remains platform-global |
| `JobStore` | `DCP_GATEWAY_JOBS_DATABASE`, default `<gateway-db>.jobs` | `jobs`, `job_events`, `job_logs`; globally unique job/idempotency IDs | Currently global; no principal/tenant columns | Add nullable ownership and legacy classification additively; scope parent and all child reads/writes by tenant |
| `RunnerRegistry` | `DCP_GATEWAY_RUNNERS_DATABASE`, default `<gateway-db>.runners` | `local_runners`; global worker ID, OS, capabilities, liveness | Platform-global worker inventory | Worker-to-tenant grants belong in a separately governed relation; worker credential must not self-assign tenant |
| `ArtifactStore` | `DCP_GATEWAY_ARTIFACTS_ROOT`, default `<gateway-db>.artifacts` | `metadata.sqlite3` plus immutable artifact blobs; keyed by artifact and parent job IDs | Child resource of a job | Authorize through tenant-scoped parent job before metadata lookup or blob streaming; do not infer tenant from UUID |
| `OIDCSessionStore` | OIDC auth-service configured database path | OIDC transactions and sessions; session row currently stores subject, role, CSRF and expiry/revocation | Authentication infrastructure | Principal mapping must use validated issuer + subject; session-to-principal binding requires its own versioned migration and revocation tests |
| `TerminalTemplateStore` | `DCP_GATEWAY_TERMINAL_DATABASE`, default `<gateway-db>.terminal` | Inert imported command templates and review state | Platform-controlled catalog today | Keep platform review/Owner authority; no blanket tenant access |
| `TerminalGrantStore` | `DCP_GATEWAY_TERMINAL_GRANTS_DATABASE`, default `<gateway-db>.terminal-grants` | One-time grants bound to subject/session/project/workspace/job/worker | Privileged execution authorization | Keep disabled/read-only policy; bind future grants to independently authorized tenant/project only after resource ownership exists |
| `InfrastructureGateStore` | `DCP_GATEWAY_GATES_DATABASE`, default `<gateway-db>.gates` | Global cloud/VM feature gates and audit | Platform-global | Remain Owner/platform-authority controlled; tenant admin cannot enable |
| `InfrastructureStore` | `DCP_GATEWAY_INFRA_DATABASE`, default `<gateway-db>.infra` | Infrastructure inventory/lifecycle | Platform-global, provider gated | Keep globally privileged and fail-closed; no tenant-driven paid resource creation |
| `DocumentWorkflowStore` | `DCP_DOCUMENT_WORKFLOW_DATABASE` (optional) | Project-scoped write grants/proposals and journal | Owner-approved local project capability | Preserve exact project/path grants; tenant binding only after Local Project ownership and host boundary are independently designed |
| `LocalProjectRegistry` | `DCP_LOCAL_PROJECT_REGISTRY`; per-user local JSON registry in local mode | Enrolled filesystem roots, project IDs and snapshots | Host-local, owner-controlled | Never convert host paths into remote tenant resources; do not expose one user's local roots to other accounts |
| Preview/runtime managers | In-memory Gateway maps; workspace files under configured runner root | Runtime IDs, expiring capabilities, process/session state | Ephemeral child of a Job | Every operation must authorize tenant-scoped parent Job first; no direct runtime-ID authority |
| Local Auth Proxy sessions | Process-memory session map in local Owner mode | Local Owner session and preview cookies | Local single-user authentication boundary | Preserve compatibility; do not treat it as multi-account durable identity/session infrastructure |

## 3. Composition evidence

At the inspected baseline, `tools/cloud_gateway/server.py` composes:

- `RunnerStore(database_path)` and `JobStore(DCP_GATEWAY_JOBS_DATABASE or database_path + ".jobs")`.
- Terminal templates and grants in separate configured SQLite files.
- Optional Local Project Registry and Document Workflow stores.
- Preview manager only when a Runner workspace root is configured.
- Artifact metadata/blob storage beneath the configured artifact root.
- Runner registry, infrastructure gates and infrastructure inventory in their own configured stores.

The Gateway therefore does not have one relational transaction spanning all resource stores. A tenancy design must not claim cross-store atomicity or foreign-key enforcement where the current topology cannot provide it.

## 4. Migration constraints

1. **Inventory and backup:** enumerate actual configured paths at runtime in a read-only diagnostic; record schema versions, file sizes, WAL/journal companions, permissions and backup/restore procedure. Do not print secrets or database contents.
2. **Canonical authority:** choose and document the single authoritative principal/tenant/membership store. Prefer an existing Gateway-owned durable store only after its lifecycle, backup, migration and access model are proven. Do not silently add another identity database.
3. **Additive migration:** introduce explicit schema versioning and nullable ownership references; preserve every legacy ID and payload.
4. **Legacy quarantine:** records with no independently verified owner remain `legacy_unassigned`. They must not become visible to ordinary members through list, detail, logs, events, artifacts, preview, export, cancel or resume routes.
5. **No inferred ownership:** never assign based on current Owner role, local username, email, repository name, filesystem path, worker ID or first-login principal.
6. **Cross-store consistency:** define failure/retry behavior for partial migration across JobStore, ArtifactStore and other stores; use idempotent migration steps and a durable reconciliation ledger where needed.
7. **Rollback:** take a verified backup before schema changes; test restore into a separate temporary location; rollback must never expose quarantined data.
8. **Audit:** record actor, operation, old/new ownership state, evidence reference, migration version and timestamp without copying credentials or secret payloads.

## 5. Required pre-implementation gates

The following work remains before adding runtime schema or route behavior:

- [ ] Complete the Local Auth Proxy session and all route allowlist branches, including preview-cookie behavior.
- [ ] Complete exact schema inventory for every configured store, including OIDC session, document workflow and artifact metadata.
- [ ] Map every resource route and child route to its authoritative parent and current role/CSRF checks.
- [ ] Map critical tests, fixtures, skips and workflows to the route/store matrix; skipped browser/host tests are not PASS.
- [ ] Reconcile open PR dependencies and ensure the chosen tenancy contract is not contradicted by Application Control or other domain contracts.
- [ ] Approve the canonical identity-store location and backup/restore strategy before migration code.

The existing UB-00 audit remains **IN_PROGRESS** until these gates are closed. This is deliberate: adding a member role or tenant column before completing the inventory risks exposing global jobs, artifacts, previews, local projects or privileged controls across accounts.

## 6. Next implementation slices after the gates

1. **WSP-01B-Runtime-1:** versioned principal/tenant/membership persistence and migration/rollback tests in the approved canonical store.
2. **WSP-01B-Runtime-2:** trusted issuer+subject principal resolution and idempotent personal-tenant admission; no default platform authority.
3. **WSP-01C:** Workspace persistence and tenant-consistent membership constraints.
4. **WSP-01D:** Workspace API and route-level authorization tests.
5. **WSP-01E:** button-driven Workspace Center UI wired to the authenticated APIs.
6. **PST-01:** Project Studio only after Workspace ownership and authorization are accepted.

## 7. Explicit non-claims

This inventory does not implement or accept multi-account login, personal tenant provisioning, organization membership, tenant isolation, Workspace persistence/API/UI, job/artifact ownership, worker grants, cloud database topology or production deployment. No runtime, database, credential, secret, cloud resource or production setting is changed by this document.


## 8. Local Auth Proxy session and route crosswalk

Source inspected: `tools/local_auth_proxy.py` at the same main baseline.

### Session model

- `LocalAuthProxy.sessions` and `preview_sessions` are process-memory dictionaries protected by an in-process lock; they are not durable or shared across Gateway/Proxy replicas.
- `new_session()` creates a random session ID and CSRF secret. Authenticated sessions always use the one configured local Owner username.
- `get_session()` enforces a 12-hour process-local TTL and removes expired preview-session records.
- `sign_gateway()` signs the configured username with the literal Gateway role `owner`; this is not an OIDC principal mapping or normal-member admission path.
- Login verifies the configured local Owner credentials, rotates away the pre-auth session and creates a new authenticated session. Logout removes that session and revokes every associated preview cookie.
- Preview cookies are scoped to the exact Job/runtime content path, HttpOnly, Secure, SameSite=None, and bounded by both preview expiry and the parent session's remaining lifetime. Preview content can use the scoped cookie, but the Gateway must still authorize the parent Job/runtime operation.
- These properties are a local single-Owner compatibility path. They must not be widened into multi-account behavior by trusting a browser-supplied username, tenant ID, role or membership.

### Route families observed in the Proxy

| Method / route family | Proxy behavior | Current security boundary | Tenancy requirement |
|---|---|---|---|
| `GET /healthz` | Returns local Proxy/Gateway safe status | No identity payload | Keep bounded and credential-free |
| `GET /api/auth/session` | Creates or returns pre-auth/Owner session and CSRF token | In-memory single-Owner session | Replace only through a distinct durable multi-account session path; preserve local Owner mode |
| `POST /api/auth/login`, `POST /api/auth/logout` | Local Owner login/logout | Same-origin, pre-auth/authenticated CSRF; login throttled per client IP | OIDC admission must not reuse local username/password or grant Owner |
| `GET /api/jobs`, Job detail/logs/events/artifact descendants | Strict path/query allowlist then Gateway proxy | Authenticated local session; Gateway role checks | Authorize parent Job by tenant/principal before every child read/download |
| `POST /api/jobs`, cancel/resume | Strict route handling and body constraints | Same-origin + authenticated session + CSRF; Gateway preserves sensitive Owner checks | Member actions must be explicit capabilities and tenant-scoped; do not relax existing Owner checks globally |
| Preview list/start/status/content/stop | Separate Job/runtime route handling and scoped preview cookies | Authenticated session or exact scoped preview capability; cookie revocation on stop/logout | Resolve tenant-scoped parent Job before creating, reading or stopping any runtime |
| Artifact download | Dedicated bounded streaming path | Authenticated session, bounded response and forwarded Gateway identity | Parent Job authorization before artifact metadata/blob access |
| GitHub repository/ref/commit/project reads | Strict repository/ref path and query allowlist | Authenticated local session; Gateway repository authorization | Repository grants must be explicit tenant resources, not inferred from a user-provided repo string |
| Local Project/root routes | Read/list/detail routes through allowlist | Owner-only Gateway API and per-user local registry | Remain host-local; remote tenant members cannot enumerate or submit arbitrary host paths |
| Terminal templates/events/import/review/command preview | Read allowlist and explicit POST route patterns | Owner/approval and disabled execution boundaries | Keep platform-controlled until separate tenant template and execution policy is accepted |
| Infrastructure, cloud runners, Runner drain/enable, gates | Explicit route patterns and allowlists | Same-origin + CSRF; Gateway Owner/Operator and independent fail-closed gates | Platform-global; tenant admin must not gain infrastructure/paid-resource authority |
| Recon and other `/api/*` paths | Unlisted paths return 404 | Default-deny Proxy allowlist | New Workspace routes require explicit Proxy allowlist, session mode, CSRF and Gateway policy review together |

### Route-level acceptance still required

The route crosswalk above is source inventory, not a full route-by-route authorization proof. Before UB-00 closes, add a machine-readable route matrix with every Gateway handler path/method, Proxy exposure, role/capability, CSRF/origin requirement, parent-resource dependency, and corresponding positive/negative test. Include path normalization, query ordering, unknown methods, stale sessions, logout/preview revocation, direct Gateway access, and child-resource IDOR cases.

The Proxy must never be treated as the only authorization boundary: Gateway authorization must independently reject unauthorized requests even if a route is forwarded. Likewise, a Gateway endpoint is not browser-reachable unless the Proxy allowlist explicitly exposes it.



## 9. Application Control dependency reconciliation (PR #180 / #181)

The two open Application Control drafts were reviewed against the Master Product Specification and this tenancy boundary.

| PR | Current scope observed | Alignment | Dependency / acceptance rule |
|---|---|---|---|
| #180 — Application Control Center plan | APPCTRL-00 through APPCTRL-12, DCP-managed apps and explicitly adopted Windows apps, button-driven UI, local/remote operations, typed adapters, audit and recovery | Aligned with the product lifecycle and governance goals; explicitly states tenant isolation and trusted device/remote control are prerequisites | Keep implementation staged. APPCTRL-02 registry CRUD and all member-visible app data depend on accepted principal/tenant authorization. Remote control remains disabled until identity ingress, tenant isolation and device trust acceptance |
| #181 — Application Control domain schema | Draft 2020-12 contracts for application, device, installation, application grant, operation and event records; includes tenant/principal identifiers and typed operations | Aligned as a data-contract slice; rejects arbitrary shell/argv operation payloads in tests | A `tenant_id` field is not proof of membership or authorization. Server must resolve active principal, tenant membership, app grant and device grant from authoritative storage. No API/UI/runtime execution is implemented by this schema PR |

Observed exact-head CI for both drafts at review time: #180 passed Validate Control Plane, Local-first Minimal Emulator and Cross-platform Recovery (3/3); #181 passed the same three workflows (3/3). These runs validate their exact historical heads only; they do not validate a future combined branch or authorize merge.

**Required ordering:** WSP identity/tenant authority and Workspace ownership must be accepted before Application Control registry/member access is implemented. Application Control may continue with independent typed adapter design and platform-global administrative contracts, but must not create a parallel principal/tenant model or treat its schema identifiers as authorization.

No source changes, PR state changes, merges or runtime activation were made during this reconciliation.
