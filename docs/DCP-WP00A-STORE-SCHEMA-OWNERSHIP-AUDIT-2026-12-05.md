# WP00-A — Store / Schema / Ownership / Audit Trace (2026-12-05)

**Baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`  
**Scope:** Source-level inspection of selected persistence boundaries reached by Gateway routes. This is not a tenant-isolation acceptance, migration plan, or runtime security test.

## Evidence rules

- Source line anchors refer to the exact blobs below. Refresh them if the main source changes.
- “No tenant column found” means the inspected CREATE TABLE definitions do not declare a tenant/account/organization key; it does not prove that no external filesystem or deployment boundary exists.
- A role check, UUID, project ID, worker ID, or globally unique resource ID is not equivalent to a verified tenant predicate.
- Audit coverage is credited only where the inspected write path explicitly inserts an audit/event row. Such a row is not automatically a complete, tamper-resistant security audit.
- Candidate tests identify test modules that exercise the subsystem. Exact per-operation positive/negative coverage still requires method-level assertions and adversarial cases.

## 1. Source baseline

| Component | Current-main source | Blob SHA |
|---|---|---|
| Gateway dispatch | `tools/cloud_gateway/server.py` | `91849151083f66ed2b611270f18ce5a34869c98a` |
| Local Auth Proxy | `tools/local_auth_proxy.py` | `23fd3e72c197a36b48bd9d103c968978af770358` |
| Job persistence | `tools/cloud_gateway/job_control.py` | `c89f0e233ab62586f7846523290218310502e3dd` |
| Artifact persistence | `tools/cloud_gateway/artifacts.py` | `597498d8f8447cb04d43c934bc90bc957aff7f49` |
| Runner registry | `tools/cloud_gateway/runner_registry.py` | `f388a6244112f9c2192ab0ec53633b874b6df161` |
| Infrastructure persistence | `tools/cloud_gateway/infrastructure.py` | `223ab18c51c2f0222da3211cf457e8e5d12e2ce6` |
| Infrastructure gates | `tools/cloud_gateway/infrastructure_gates.py` | `c6759ed1cac5fbbf45b3fabf62d94424a84d1181` |
| Document Workflow | `tools/document_workflow/gateway.py` | `8d2069a2cb9a88768723f8c67945a2b7f8dff19b` |
| Terminal grants | `tools/cloud_gateway/terminal_grants.py` | `b2a17e099a9239a66c41e3207bdc9e8e6c80edfc` |

## 2. Persistence and ownership crosswalk

| Domain | Persistence definition / methods | Identity or ownership data visible | Tenant / resource ownership finding | Audit evidence | Candidate tests |
|---|---|---|---|---|---|
| Jobs | `job_control.py:34–55` tables `jobs`, `job_events`, `job_logs`; `create:133+`, `get:283–285`, `claim:357–401`, `heartbeat:494+`, `cancel:508+`, `finish:527+` | Job ID, repository/commit, payload (including project/workspace for local/Terminal sources), active worker/lease, idempotency fingerprint | The `jobs` table has no declared tenant/account/org/owner column. `get(job_id)` is global by ID; `list_recent(limit)` is not tenant-filtered in this store. Project identifiers are source metadata, not a demonstrated tenant predicate. **UNKNOWN / material gap** | `job_events` records lifecycle events such as queued/running/checkpoint/cancel/finish. This is operational lifecycle history, not proof of actor-attributed security audit or tenant boundary. | `tests/test_cloud_gateway_job_control.py`; Gateway/Proxy route tests |
| Artifacts | `artifacts.py:47–58`; `store:104–158`, `list_for_job:160–171`, `get:173–197`, `open:199+`; Gateway `server.py:592–621` | Artifact ID, parent job ID, worker ID, name, storage key, size, SHA-256 | No tenant/owner column in artifact metadata. **Gateway download branch authenticates Owner/Operator then calls `artifacts.open(artifact_id)` directly; this branch does not load the parent Job or compare its owner/project/tenant before streaming. Confirmed source-level parent-authorization gap on this baseline.** | No actor/tenant audit table is declared in the inspected artifact schema. Hash/ETag verifies bytes, not authorization. | `tests/test_cloud_gateway_artifact_download.py` currently covers Owner success, unauthenticated denial, Viewer denial and tamper rejection; no cross-owner/tenant parent-job denial test found in this module. Also `tests/test_cloud_gateway_artifacts.py`; `tests/test_local_auth_proxy_project_routes.py` |
| Runner registry | `runner_registry.py:44–53`; `register:96+`, `heartbeat:120+`, `get:135+`, `list_workers:142+` | Worker ID, status/capability/last-seen fields; credential verifier supplies worker identity at Gateway boundary | No tenant/account/org/owner column in inspected `local_runners` table. Worker identity proves which credential was presented, not which tenant may administer or view the worker. **UNKNOWN** | No actor-attributed audit table found in this store definition. | `tests/test_cloud_gateway_runner_registry.py`; `tests/test_runner_agent_gateway_e2e.py` |
| Infrastructure resources | `infrastructure.py:117–142`; `get:154+`, `create:176+`, `list_resources:234+`, `events:241+` | Resource ID, provider ID, target OS, image/template, state, metadata | Inspected resource schema has no tenant/account/owner key. Resource-ID lookup and list need an explicit caller/tenant filter at service boundary. **UNKNOWN** | `infrastructure_audit` has resource_id/event/detail_json/created_at but no actor/tenant column; the inspected store write methods do not accept actor. Lifecycle events exist, but actor attribution is absent at this persistence boundary. | `tests/test_cloud_gateway_infrastructure_api.py`; `tests/test_cloud_gateway_infrastructure.py` |
| Infrastructure gates | `infrastructure_gates.py:34–48`; owner validation `91+`, audit insert `104+`, event read `109+` | Gate key, enabled state, actor, timestamps | Owner role is checked by caller/service; no tenant dimension visible in the inspected gate schema. Whether gates are intentionally global is a product policy decision that must be explicit. | `infrastructure_gate_audit` stores gate, enabled, actor and timestamp. Explicit actor-attributed event evidence exists; completeness/immutability still unverified. | `tests/test_cloud_gateway_infrastructure_gates.py` |
| Document Workflow | `document_workflow/gateway.py:90–128`; project resolver `160–175`; grant `223+`; proposal `325+`; approval `406–464` | Project ID, grant/proposal IDs, granted_by/actor, path/prefix, content digests, expiry/revocation | Project ID is the primary scope in grants/proposals and project registry resolves the project path. This is stronger project-level scoping than the generic Job/Artifact stores, but no tenant/account membership mapping is established in this module. **Project scope visible; tenant membership UNKNOWN** | `document_workflow_events` records grant/revoke/proposal/write events with project, actor and path/digest fields. Explicit audit-like event trail exists; actor authority and tamper resistance remain unverified. | `tests/test_document_workflow_gateway.py`; `tests/test_document_workflow_writer.py`; Dashboard lifecycle contract |
| Terminal grants | `terminal_grants.py:64–84`; issue `99+` | Subject, session, project, workspace, snapshot digest, template/digest, action, expiry, job, worker, consumed/revoked timestamps | Grant is bound to subject/session/project/workspace and later job/worker. No tenant/account column is visible; upstream project membership and tenant binding remain UNKNOWN. | The inspected grant table is a stateful authorization record, not a separate actor-attributed audit event stream. Issue/revoke/consume event completeness needs verification. | `tests/test_terminal_grants.py`; `tests/test_cloud_gateway_runner_terminal_grant.py` |

## 3. High-priority trace findings

1. **Artifact download has a confirmed parent-authorization gap in the inspected Gateway branch.** At `server.py:592–621`, the route checks signed Proxy identity and Owner/Operator role, then calls `artifacts.open(artifact_id)` and streams bytes. It does not load the parent Job or compare caller ownership/project/tenant before streaming. ArtifactStore's global ID lookup does not provide that predicate. The current artifact-download test module covers authenticated success, unauthenticated denial, Viewer denial and tamper rejection, but no cross-owner parent-job denial. Treat as HIGH PRIORITY; do not claim tenant isolation.
2. **Job and child-resource ownership is not represented in the inspected JobStore schema.** The store provides global ID and recent-list methods. The route/service layer must supply and test an explicit authorization predicate or the architecture must define an intentional single-tenant boundary. Current evidence does not prove either.
3. **Runner credential identity is not tenant authorization.** A worker-specific bearer can authenticate a worker, but the registry schema has no tenant field. Worker-to-job lease checks and owner-to-runner administration must be kept as separate authorization relations.
4. **Infrastructure audit exists, but resource ownership does not follow from audit.** The inspected lifecycle audit rows are not actor-attributed. Confirm every mutation path emits a complete actor/resource/outcome event and that list/get/events/actions are scoped consistently.
5. **Infrastructure lifecycle events are not actor-attributed in the inspected store.** The `infrastructure_audit` schema omits actor/tenant fields and store mutation methods do not accept an actor. Keep this distinct from the gate audit, which does persist actor.
6. **Document Workflow is project-scoped, not proven tenant-scoped.** The project ID is carried through grants, proposals and event rows. A project registry lookup alone does not prove that the authenticated actor belongs to the tenant that owns the project.
7. **Global gate semantics need an explicit decision.** The gate audit records actor and state, but the schema does not express tenant scope. Decide whether these are intentionally platform-global controls or tenant-specific controls; do not infer from current UI.

## 4. Required follow-up work (documentation-only until separately approved)

| Work item | Required evidence | Current disposition |
|---|---|---|
| WSA-01 Job ownership contract | Authenticated principal → tenant/project → job predicate; list/get/log/event/cancel/resume/preview negative tests | OPEN — UNKNOWN |
| WSA-02 Artifact parent authorization | Add an explicit authorization predicate before stream; cross-owner denial and no-byte-leak tests | CONFIRMED SOURCE GAP — HIGH PRIORITY; remediation not applied in this docs-only tranche |
| WSA-03 Runner ownership contract | Credential worker identity, lease owner, tenant and administrative actor modeled separately; wrong-worker/cross-tenant tests | OPEN — UNKNOWN |
| WSA-04 Infrastructure ownership | Resource tenant/owner predicate across list/get/events/create/lifecycle/delete; denied mutation has no provider side effect | OPEN — UNKNOWN |
| WSA-05 Document Workflow membership | Principal-to-project/tenant membership enforced at grant, proposal, inspect, revoke and approve | OPEN — UNKNOWN |
| WSA-06 Audit coverage | Enumerate every privileged mutation and prove actor, tenant, resource, outcome and correlation are persisted | OPEN — PARTIAL |
| WSA-07 Schema strategy | Decide single-tenant boundary vs multi-tenant keys, migration/backfill/index/uniqueness and rollback; separate approval before DB/schema change | BLOCKED — design decision and approval required |

## 5. Acceptance and safety boundary

- This tranche adds source evidence and explicit gaps; it does not change runtime code, database schema, authorization behavior, secrets, credentials, cloud resources, runner enrollment, Terminal execution, or deployment settings.
- No tenant-isolation PASS is claimed.
- No schema migration or security-policy patch is authorized by this inventory.
- WP00-A remains **IN_PROGRESS** until route-by-route predicates, audit coverage, method-level positive/negative tests, workflow evidence and open-PR reconciliation are complete.
