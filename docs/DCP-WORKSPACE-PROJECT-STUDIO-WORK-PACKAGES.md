# DCP Workspace Center & Project Studio — Function / Workflow / Acceptance Work Packages

**Product baseline:** Master Product Specification on `docs/dcp-master-product-specification.md`  
**Source baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Planning status:** Work-package definition only; no runtime behavior is implemented by this document.  
**Delivery order:** Workspace Center (WSP) → Project Studio (PST) → Visual App Studio (VAS).  
**Safety:** Local-first; no automatic dependency installation, arbitrary shell, cloud provisioning, secrets mutation or production deployment.

## 1. Purpose and scope

This plan decomposes the first two product domains into atomic functions, end-to-end workflows, source/test traceability and acceptance gates. Workspace and Project Studio must be implemented before Visual App Studio because the visual editor requires stable project identity, workspace persistence, source snapshots, permissions, history and recovery.

A source file, route, schema, button or test declaration is not proof of a complete capability. Each acceptance row requires a working UI action, authenticated API, server-side authorization, persistent state, bounded adapter behavior, audit event, failure/recovery behavior, tests and exact-head evidence.

## 2. Evidence-backed current baseline

| Existing component | Source | Existing tests | Verified boundary / limitation |
|---|---|---|---|
| Local project root enrollment and registry | `tools/local_runner_agent/local_project.py` — `LocalProjectRegistry.enroll_root/list_roots/register_project/list_projects/get_project` | `tests/test_local_project_registry.py` | Explicitly enrolled local roots and registered projects; not a persistent multi-member Workspace |
| Immutable project snapshots and checkout | `LocalProjectRegistry.materialize_project/refresh_project/resolve_workspace` | `tests/test_local_project_snapshot.py` | Fingerprinted snapshot and writable build copy; no general project editor or full history |
| Project framework intelligence | `tools/project_intelligence.py` — `discover_project/detect_frameworks`; GitHub project inspection in `tools/cloud_gateway/github_app.py` | `tests/test_project_intelligence.py`, `tests/test_cloud_gateway_github_app.py` | Bounded read-only discovery; not SDK/Runner readiness or project scaffolding |
| Job lifecycle and recovery | `tools/cloud_gateway/job_control.py` — `JobStore` | `tests/test_cloud_gateway_job_control.py` and recovery suites | Durable jobs, leases, checkpoints, logs and cancellation; job is not a user Workspace |
| Runner execution workspace | `tools/local_runner_agent/workspace.py` — `WorkspaceManager` | `tests/test_local_runner_workspace.py` | Private per-job/per-worker workspace with quotas and cleanup; ephemeral execution scope |
| Local Project API | `tools/cloud_gateway/server.py` routes `/api/local-projects`, `/api/local-projects/roots`, `/api/local-projects/{project_id}` | `tests/test_cloud_gateway_local_projects.py`, `tests/test_local_auth_proxy_project_routes.py` | Authenticated, read-only local-project listing/detail; does not create a full Workspace aggregate |
| Job API | `tools/cloud_gateway/server.py` routes `/api/jobs`, job logs/events/artifacts/previews and cancel/resume | Job control, proxy route and browser tests | Build/runner job workflow; not project lifecycle or Workspace persistence |
| GitHub repository catalog/import foundation | `tools/cloud_gateway/github_app.py` — installation repository catalog, refs, commit resolution and bounded project inspection | `tests/test_cloud_gateway_github_app.py`, `tests/test_cloud_gateway_github_app_runtime.py` | Private installed-repository discovery and metadata inspection; no full Git clone/import lifecycle in the audited scope |
| Dashboard shell | `dashboard/index.html` | `tests/test_dashboard_contract.py`, browser smoke tests | 23 navigation views; static button count is not proof of backend wiring |

## 3. Work Package WSP-01 — Persistent Workspace Center

### 3.1 Domain model

Introduce a persistent Workspace aggregate distinct from:
- Local Project Registry enrollment;
- temporary Runner/Job workspace;
- preview-retained workspace;
- GitHub repository catalog entry.

Proposed entities (versioned contracts and storage migrations required before runtime acceptance):

| Entity | Required fields / invariants |
|---|---|
| Workspace | stable ID, tenant ID, owner principal, name, description, kind, lifecycle state, created/updated timestamps, version |
| WorkspaceMember | workspace ID, principal ID, role/grants, invited/accepted/revoked state, actor and timestamps |
| WorkspaceProjectLink | workspace ID, project ID, relationship type, primary flag, created by |
| WorkspaceResource | workspace ID, resource type/ID, scoped metadata, access policy |
| WorkspaceSnapshot | workspace ID, immutable snapshot ID/digest, source references, manifest, created by, retention |
| WorkspaceEnvironment | workspace ID, environment ID, target, toolchain profile, readiness state; secrets referenced by opaque IDs only |
| WorkspaceActivity | append-only actor/action/resource/result event with correlation ID |
| WorkspaceRecoveryPoint | workspace ID, snapshot references, integrity digest, recovery metadata and restore status |

All records must be tenant-scoped. No implicit membership, role elevation, or cross-tenant resource lookup. Legacy unassigned data remains inaccessible until an explicit audited ownership decision.

### 3.2 Atomic functions and acceptance

| Function ID | User capability / operation | Workflow | Acceptance criteria |
|---|---|---|---|
| WSP-001 | List My Workspaces | Open Workspace Center → resolve identity and memberships → return only authorized workspaces → render loading/empty/error states | Positive owner/member reads; cross-tenant list denial; pagination and stable ordering; no host paths or secrets leaked |
| WSP-002 | Create Personal Workspace | Click Create → validate name → policy/tenant check → persist aggregate → append audit event → open workspace | Idempotency; duplicate/retry behavior; creator receives only default least-privilege grant; failed persistence leaves no partial aggregate |
| WSP-003 | Create Organization Workspace | Select organization → verify membership and create permission → persist → audit | Reject non-member, forged tenant and unauthorized role; no implicit organization creation or admin grant |
| WSP-004 | Open Workspace | Select workspace → authorize membership/resource scope → load projects/resources/activity → set active context | Direct URL/API access cannot bypass authorization; revoked member denied immediately; unknown and unauthorized IDs do not disclose existence |
| WSP-005 | Resume Workspace | Select recent workspace → validate state and recoverable references → restore UI context → reconcile interrupted jobs separately | Resume after browser restart; expired job lease does not corrupt Workspace; offline/unavailable resources show explicit state |
| WSP-006 | Rename / Update Workspace | Edit properties → show validation → authorize update → optimistic version check → persist and audit | Concurrent stale update returns conflict; unauthorized update denied; history retains actor and previous version |
| WSP-007 | Archive Workspace | Confirm impact → authorize → mark archived → retain recovery metadata → audit | No destructive delete; active jobs/preview references handled explicitly; archived workspace is hidden from normal list but recoverable |
| WSP-008 | Restore Workspace | Choose archived workspace/recovery point → validate digest and access → restore state → audit | Tampered snapshot rejected; restore is idempotent or safely conflict-detected; original archive evidence retained |
| WSP-009 | Manage Members | Invite/add → validate principal and role grant → notify/record pending → accept → audit | No self-escalation; invalid role rejected; revocation takes effect on subsequent API requests; membership changes are attributable |
| WSP-010 | Manage Workspace Permissions | View effective grants → propose scoped grant/revoke → policy check → persist → audit | Deny privilege escalation; explicit resource scope; revoked grants invalidate cached authorization |
| WSP-011 | View Workspace Projects | Open Projects tab → query links under workspace scope → show project status | Projects from other tenants never appear; orphan links are handled safely; no path disclosure |
| WSP-012 | View Workspace Files | Open Files → list only workspace-authorized project snapshot entries → filter/search | No arbitrary host path; symlink/special-file protections; secret files excluded or redacted; pagination/limits enforced |
| WSP-013 | View Branches and Versions | Select project → read source provider refs/history → correlate immutable commit/snapshot | Provider unavailable is UNKNOWN, not empty/success; commit identity and source provenance retained |
| WSP-014 | Manage Environments | Add/edit environment profile → validate target/toolchain metadata → save non-secret config → audit | Secrets never stored in plaintext or returned to browser; unsupported target blocked with reason; no cloud resource created |
| WSP-015 | View Workspace Activity | Open Activity → query append-only events with filters → render actor/action/result | Event ordering and pagination stable; caller cannot forge or edit audit events; tenant filter enforced at storage query |
| WSP-016 | Create Workspace Snapshot | Request snapshot → freeze source references → fingerprint → store immutable manifest → audit | Digest verifies; source mutation during capture fails closed; secrets excluded; retention and size limits enforced |
| WSP-017 | Backup Workspace | Select backup profile → authorize → capture metadata/snapshot references → persist backup artifact and provenance | Backup is restorable and integrity checked; failure leaves previous backup intact; no external cloud upload unless separately approved |
| WSP-018 | Recover Workspace | Select recovery point → preview impact → validate ownership/digest → restore into scoped target → audit | Dry-run preview; path traversal/symlink defenses; conflict detection; no overwrite without explicit confirmation |
| WSP-019 | Workspace Search | Enter query → search authorized workspace/project/file metadata → return bounded results | Search cannot reveal inaccessible names/counts; input length and result limits enforced; secrets excluded |
| WSP-020 | Workspace Notifications | Subscribe to workspace events → authorize subscription → deliver only scoped notifications | Revocation stops future delivery; no cross-tenant event leakage; reconnect/replay uses cursor and deduplication |

### 3.3 WSP-01 implementation slices

- WSP-01A: identity/tenant ownership contract, schema and migration design.
- WSP-01B: Workspace repository/store, transactions, optimistic concurrency and audit events.
- WSP-01C: authenticated API handlers and Local Auth Proxy allowlist; deny-by-default route tests.
- WSP-01D: Workspace Center UI with button-driven list/create/open/rename/archive/restore.
- WSP-01E: member/grant management and cross-tenant adversarial matrix.
- WSP-01F: project/resource linking, activity and notifications.
- WSP-01G: snapshot, backup and recovery with integrity evidence.
- WSP-01H: browser/desktop/iPhone responsive acceptance and end-to-end resume.

**WSP-01 DoD:** all applicable WSP-001..020 functions have UI/API/storage/authorization/audit/failure tests; migrations and rollback are tested; exact-head CI passes; tenant-negative tests pass; browser acceptance covers create → add project → close browser → resume → archive → restore. No cloud provisioning is required for local-first acceptance.

## 4. Work Package PST-01 — Project Studio

### 4.1 Domain model

Project is a durable development resource linked to one or more Workspaces. It has stable identity independent of its source repository, local path, branch or current Runner job.

| Entity | Required fields / invariants |
|---|---|
| Project | stable ID, tenant ID, workspace links, name, description, lifecycle state, framework/runtime/target declarations, version |
| ProjectSource | source kind (template/GitHub/local/imported archive), provider identity, repository/ref/commit or local enrollment reference, provenance |
| ProjectSnapshot | immutable source digest, manifest, file inventory, exclusions, generated timestamp, source revision |
| ProjectEnvironment | framework/runtime/SDK constraints, target matrix, non-secret config and opaque secret references |
| ProjectDependency | package ecosystem, declared dependency/lockfile evidence, compatibility and trust state |
| ProjectBranch | provider/ref identity, commit SHA, default/current branch metadata |
| ProjectVersion | immutable source snapshot, actor, change summary and parent version |
| ProjectOperation | import/scaffold/refresh/validate/build/test operation, state, logs, result and audit correlation |

### 4.2 Atomic functions and acceptance

| Function ID | User capability / operation | Workflow | Acceptance criteria |
|---|---|---|---|
| PST-001 | Create Project | Workspace → Create Project → choose source/template → validate policy → create stable project identity → link workspace → audit | Idempotent creation; stable IDs; no partial project on failure; workspace permission checked |
| PST-002 | Browse Templates | Open template gallery → filter framework/platform → inspect template manifest and trust | Only reviewed templates listed as executable; compatibility and limitations explicit; no code execution during browse |
| PST-003 | Scaffold from Template | Select template → preview file manifest/diff → confirm → generate into isolated project snapshot → validate → audit | Path traversal/symlink/overwrite protection; deterministic output; no lifecycle scripts or dependency install by default |
| PST-004 | Import from GitHub | Select installed repository → choose branch/tag/commit → resolve immutable commit → inspect tree → preview scope → approve import → snapshot | Private installation scope enforced; commit SHA pinned; truncated/unsafe tree fails closed; no arbitrary public repo access |
| PST-005 | Import from Local Folder | Select enrolled root/project → verify enrollment and fingerprint → preview manifest/exclusions → confirm → immutable snapshot | Never accept arbitrary browser-supplied host path; source changed since registration requires refresh; secrets excluded; symlinks rejected |
| PST-006 | Import Existing Application | Choose supported archive/source adapter → validate format and file limits → inspect → preview → approve → snapshot | Unsupported formats rejected with reason; archive traversal, links, oversized files and special entries rejected |
| PST-007 | Refresh Project Source | Select source → compare current source fingerprint/ref → show diff → approve new snapshot → preserve prior version | No silent overwrite; stale source detected; immutable prior snapshot retained; refresh failure preserves last good state |
| PST-008 | Project Registry | Search/list/filter projects by workspace, source, framework and status | Tenant/workspace filters enforced server-side; stable pagination; unknown status not presented as healthy |
| PST-009 | Project Explorer | Open project → browse snapshot tree → lazy-load bounded directories → show source metadata | No absolute host path; bounded entries/depth; symlink and secret handling tested |
| PST-010 | Project Overview | Open overview → aggregate source, framework, branch, build/test/preview and recent activity | Each status has source timestamp and evidence; stale/unavailable states explicit; no fabricated readiness |
| PST-011 | Project Settings | Edit name/description/framework declarations/targets → validate → save versioned settings | Framework declaration is not proof of installed SDK; invalid target blocked; optimistic concurrency |
| PST-012 | Framework Selection | Choose detected or manual framework → show evidence and confidence → confirm | Detection is read-only; unknown stays unknown; manual override audited; toolchain readiness checked separately |
| PST-013 | Runtime Selection | Choose runtime version → resolve compatible Runner/SDK → explain availability | Only registered/verified runtimes selectable; no automatic install; incompatible selection blocked |
| PST-014 | Target Platform Selection | Select target → query framework + SDK + architecture + Runner capability registry | Only verified compatible targets enabled; unsupported target includes actionable reason; no universal platform claims |
| PST-015 | Environment Configuration | Configure profiles/variables → secret fields reference vault handles → validate | No secret values in logs, snapshots, diffs or model context; scope by environment; no secret mutation without authorization |
| PST-016 | Dependency Inspection | Parse manifests/lockfiles → report packages, version constraints, scripts and risks | Inspection never installs; untrusted lifecycle scripts flagged; parser limits and malformed manifests tested |
| PST-017 | Dependency Installation Request | Select approved dependency plan → show exact package manager/argv/network/effects → require grant → execute isolated job | Disabled by default until sandbox/network policy acceptance; no raw shell; cancellation/cleanup and provenance tested |
| PST-018 | Branch Catalog | Query source provider branches/tags → display immutable current commit | Provider access scoped; pagination; duplicate/malformed refs rejected; no write permissions required for read |
| PST-019 | Branch Switch | Select branch/ref → resolve commit → preview source change → create new snapshot/worktree → update active project context | No destructive checkout in original local folder; uncommitted local changes protected; branch and commit provenance recorded |
| PST-020 | Project Version History | List snapshots/versions → compare manifests/digests → inspect actor and source | Immutable history; missing provider history is explicit; no false claim of Git history if only snapshots exist |
| PST-021 | Project Access Control | View effective project grants → grant/revoke scoped role → audit | Tenant boundary enforced; project role cannot exceed workspace/tenant authority; revocation takes effect immediately |
| PST-022 | Project Archive / Restore | Confirm archive → detach active operations safely → retain snapshots → restore on request | No data loss; restore verifies digest and permissions; active jobs and preview sessions reconciled |
| PST-023 | Project Build Handoff | Select build profile/target → preflight → pin snapshot → submit typed Job → display progress/logs/artifacts | Existing bounded build adapters reused; no auto dependency install; job references exact project snapshot; output directory and CLI exit both checked |
| PST-024 | Project Test Handoff | Select test profile → validate runner/target → submit job → report test evidence | Test file presence is not PASS; results bind commit/snapshot, runner, environment and command; skipped tests remain skipped |
| PST-025 | Project Preview Handoff | Select artifact → check preview capability → start authenticated preview → show URL/status → stop | Static preview distinguished from dev server/SSR/HMR; session permission enforced; stop and expiry tested |
| PST-026 | Project Export | Choose source snapshot/artifact → preview file list → authorize export → generate integrity manifest | Secrets excluded; digest verified; bounded size; no implicit external upload |
| PST-027 | Project Compare | Select two snapshots/branches → compute bounded diff → render files/metadata changes | Path-safe diff; deleted/renamed files explicit; large diffs truncated with warning; access checked for both sides |

### 4.3 PST-01 implementation slices

- PST-01A: project identity, source/provenance contracts and workspace relationship.
- PST-01B: template registry and safe scaffolding adapter.
- PST-01C: GitHub import pinned to immutable commit and bounded tree inspection.
- PST-01D: Local Folder import, fingerprint refresh and snapshot lifecycle.
- PST-01E: project registry, explorer, overview and settings UI/API.
- PST-01F: framework/runtime/target capability discovery and readiness explanation.
- PST-01G: dependencies, environment configuration and secret-reference policy.
- PST-01H: branch/version history, compare, archive and restore.
- PST-01I: build/test/preview handoff through existing typed Job/Runner contracts.
- PST-01J: export, browser/iPhone responsive behavior and full acceptance.

**PST-01 DoD:** create from template, import from GitHub and Local Folder, refresh changed source, inspect project, configure supported target, build/test/preview a pinned snapshot, compare versions, export and restore. Every transition has permission, audit, error/retry and exact-evidence tests. Dependency install remains separately gated.

## 5. Cross-domain workflow and acceptance journey

| Journey ID | User journey | Required function sequence | End-to-end acceptance |
|---|---|---|---|
| E2E-WSP-01 | New personal workspace | WSP-001 → WSP-002 → WSP-004 → WSP-015 | Workspace persists across browser restart; unauthorized tenant cannot enumerate it |
| E2E-WSP-02 | Shared workspace | WSP-003 → WSP-009 → WSP-010 → WSP-015 | Member can access granted resources; revocation blocks next request and notification |
| E2E-PST-01 | New project from template | WSP-004 → PST-002 → PST-003 → PST-008 → PST-010 | Preview manifest, create snapshot, reopen and verify same project identity/digest |
| E2E-PST-02 | GitHub project import | WSP-004 → PST-004 → PST-008 → PST-012 → PST-014 | Pinned commit and provenance visible; private repository access enforced |
| E2E-PST-03 | Local project import | WSP-004 → PST-005 → PST-007 → PST-009 | Explicit root enrollment, fingerprint mismatch rejection, secret exclusion and snapshot immutability |
| E2E-PST-04 | Build/test/preview | PST-010 → PST-014 → PST-023 → PST-024 → PST-025 | Same snapshot SHA carried across build/test/preview; evidence and artifacts inspectable |
| E2E-REC-01 | Recovery after interrupted work | WSP-016 → WSP-017 → WSP-018 → WSP-005 | Restore digest verifies; workspace resumes; job recovery remains a separate state machine |

## 6. Required security and quality gates

1. Authentication and server-side authorization for every read/write route; no UI-only controls.
2. Tenant/principal isolation tests for list/get/create/update/delete/archive/restore/search/files/activity/events and storage queries.
3. Path traversal, symlink, hardlink, special-file, ZIP traversal, race and size/depth quota tests.
4. Optimistic concurrency, idempotency, transaction rollback and crash/restart recovery tests.
5. Secret redaction in UI, API, logs, snapshots, artifacts, diffs, notifications and AI context.
6. Import is inspection-only until explicit execution authorization; no package lifecycle script runs during import.
7. Exact source commit/snapshot, workflow run, job, runner identity, toolchain, command, output and artifact digest attached to acceptance.
8. Browser, desktop and iPhone browser acceptance; mobile layout must not remove desktop/browser functionality.
9. Cloud resources, paid provisioning, production deployments and secret changes remain OFF unless separately authorized.
10. Required CI and DCP-CEEP authority/provenance/security review pass before merge.

## 7. Dependency order and release gates

`Workspace identity and tenant scope` → `Workspace persistence and membership` → `Project identity and provenance` → `Import/scaffold and immutable snapshots` → `Project explorer/settings` → `Framework/target readiness` → `Build/test/preview handoff` → `Visual App Studio`.

Visual App Studio MUST NOT start as a full product implementation until WSP-01 and PST-01 provide stable project/workspace APIs, versioned snapshots, scoped write transactions, undo/recovery, access control and conflict detection. A visual canvas prototype may be developed separately, but it cannot be represented as accepted App Studio capability.

## 8. Traceability status and next audit task

This document closes the planning decomposition for the first two product domains only. It does not close the product-wide traceability gap. The master traceability matrix must be expanded from its current first-pass row into atomic requirement records for all 42 modules, then linked to actual handler/function, API route, schema/storage, UI action, tests, workflow/job, exact evidence and release gate.

The next implementation deliverable is WSP-01A (identity/tenant-scoped Workspace contracts and migration design), followed by WSP-01B. Project Studio runtime work must wait for the required Workspace foundations. No code, database, credentials, cloud or production state is changed by this plan.


## 9. Execution status — 2026-11-30

| Slice | PR | Evidence | Status / boundary |
|---|---:|---|---|
| WSP-01A Identity/Tenant contract | #183 | Exact-head CI 3/3; `test_workspace_identity_contracts.py` | PARTIAL — schema contracts only |
| WSP-01B source inventory | #184 | Exact-head CI 3/3; store, Proxy, Gateway route, schema and test crosswalk | SOURCE AUDIT COMPLETE — target-host and independent review gates remain |
| WSP-01B Runtime-1 store diagnostic | #185 | Exact-head CI 3/3; 1,129 tests, 8 diagnostic tests pass | CODE COMPLETE — target-host command not yet run |
| ADR-WSP-01B identity authority | #186 | Exact-head CI 3/3 | PROPOSED — issuer protocol and migration not implemented |
| WSP-01B Runtime-2 backup rehearsal | #187 | Exact-head CI 3/3; 1,139 tests, 10 backup tests pass | CODE COMPLETE — target-host run pending; single database only |

**Current next step:** finish #187 exact-head CI, then implement trusted issuer/audience binding and explicit local-Owner trust-mode separation. Do not implement principal/tenant schema migration until the target-host inventory and backup/restore rehearsal are verified. Keep PST-01 behind accepted Workspace ownership and authorization.
