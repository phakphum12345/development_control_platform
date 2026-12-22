# Application Control Center — Implementation Plan

**Repository:** phakphum12345/development_control_platform  
**Plan branch:** feature/application-control-foundation-20261130  
**Design baseline:** main at 911ce6147e7c08a6e782bbb85ee8a90e91a99051 (2026-11-30)  
**Status:** PLAN / NOT ACCEPTED FOR PRODUCTION — this document changes no runtime behavior.  
**Scope authorized:** DCP-managed applications and explicitly enrolled applications installed on Windows PCs; local PC control plus remote browser/iPhone control; per-user authorization and audit.  
**Operating protocol:** DCP-CEEP v2.0 (active from 2026-12-19); v1.0 is superseded historical guidance.

## 1. Product outcome

DCP becomes an Application Control Center, not merely a dashboard or a collection of links. An authorized user can:

1. Register and inspect applications managed by DCP (GitHub/local projects, build outputs, preview/runtime sessions).
2. Discover candidate applications installed on an enrolled PC, review the inventory, and explicitly approve which applications become controllable.
3. View application identity, installation/runtime location (appropriately redacted), version, process/service state, health, resource use, recent operations and audit history.
4. Request permitted lifecycle operations (open, start, stop, restart, update, rollback) through a typed application adapter.
5. Build, test, package, preview and retrieve artifacts through existing DCP Job/Runner/Artifact contracts.
6. Use the same authenticated control plane from the local PC, desktop browser and iPhone browser.
7. Delegate access per principal, tenant, application and capability without making every account an administrator.

A UI control is not considered implemented until its server-side operation, authorization, state reconciliation, audit event, failure behavior and acceptance test exist.

## 2. Scope and explicit non-goals

### Included

- DCP project/application catalog.
- Windows PC enrollment and an installed-application inventory candidate workflow.
- Explicit application adoption and per-application capability grants.
- Local agent communication with the DCP control plane.
- Authenticated remote requests from desktop/mobile browsers.
- Role- and tenant-aware API authorization.
- Typed adapters for supported application classes.
- Lifecycle state, operation history, logs and audit visibility.
- Responsive Application Library, Application Detail and Operations Console UI.

### Not authorized or not in the initial delivery

- Silent discovery enrollment, silent start/stop, arbitrary process termination or arbitrary shell execution.
- Automatically controlling every installed program. Discovery is inventory-only until the user adopts an application and grants capabilities.
- Elevation, service-account creation, driver/kernel changes, security-software manipulation, credential extraction or bypassing Windows UAC.
- Exposing a PC's inbound management port to the public Internet.
- Browser-held agent credentials, GitHub tokens, provider secrets or long-lived bearer tokens.
- Live cloud provisioning, paid resources, automatic provider fallback or production deployment.
- Enabling a control because a UI button exists or a mock adapter reports success.

## 3. Current-main reuse and verified boundaries

The 2026-11-30 main snapshot is 911ce6147e7c08a6e782bbb85ee8a90e91a99051. The existing repository already contains substantial building blocks; this plan must extend them rather than create a parallel stack.

| Existing component | Reuse | Boundary / remaining work |
|---|---|---|
| Dashboard dashboard/index.html | Navigation shell and current application/project tools | Current README describes an interactive toolkit with read-only/static limitations; redesign into real app-centric views without claiming unavailable operations |
| Local Project Registry tools/local_runner_agent/local_project.py | Explicit root enrollment, stable project/workspace identity and source fingerprints | It registers source projects, not every installed Windows application |
| Runtime Manager tools/local_runner_agent/runtime.py | Supervised local preview/runtime sessions, health, logs and stop lifecycle | It is not a generic Windows installed-app process/service manager |
| Job Control Plane tools/cloud_gateway/job_control.py | Durable jobs, idempotency, leases, events, logs and cancellation | Job lifecycle is not interchangeable with application lifecycle |
| Runner Agent | Host-side authenticated execution and reporting | Must not gain arbitrary browser-supplied commands; capability allowlists and execution opt-in remain |
| Local Auth Proxy tools/local_auth_proxy.py | Loopback owner authentication and a controlled Dashboard-to-Gateway proxy | Its current GET allowlist is narrow; new endpoints require explicit method/path/body/role/CSRF tests |
| OIDC / trusted proxy | Remote identity assertion and authenticated request boundary | Production ingress/account eligibility/tenant enforcement and actual deployment acceptance remain separate gates |
| Artifact Center | Authenticated artifacts and digest verification | Keep artifact provenance bound to app, job, immutable source and exact build result |
| Cloud Provider Manager | Provider-neutral abstraction and existing independent gates | Cloud provisioning stays disabled; not needed for initial local PC app controls |

Important existing limits:
- The static dashboard is not itself an authorization boundary.
- Local Project Registry enrollment is not installed-app adoption.
- A process being present is not proof that it belongs to an adopted application.
- A Runner being online is not proof that application lifecycle operations are safe.
- Existing static RuntimeManager process supervision is not a general-purpose Windows process controller.
- Multi-account architecture is documented separately; Issue #174 tracks tenant isolation. Application controls must not bypass that work or infer that tenant isolation is already complete.

## 4. Target architecture

~~~text
Desktop / Mobile Browser (PWA)
          |
          | HTTPS + OIDC session + CSRF
          v
DCP Authenticated Control API
          |
          +---- Principal / Tenant / Membership / App Grants
          |
          +---- Application Registry
          |        +-- DCP-managed project records
          |        +-- adopted installed-app records
          |
          +---- Application Operations (typed commands + idempotency)
          |        +-- policy decision
          |        +-- durable operation state/events
          |        +-- audit record
          |
          +---- Agent / Runner Registry
                    |
                    | outbound authenticated channel; no public inbound PC port
                    v
             Enrolled Windows PC Agent
                    |
                    +-- inventory provider (read-only)
                    +-- adopted-app adapter
                    +-- process/service observation
                    +-- supported lifecycle handlers
                    +-- health/log/resource provider
                    |
                    v
             Windows OS / Approved Application

DCP Job API / Scheduler / Runner / Artifact Center
          |
          +---- Build / Test / Package / Preview adapters
~~~

The DCP control plane remains the source of identity, authorization, operation policy and audit. The PC agent is a constrained executor/observer, not an authority source. The agent authenticates independently and receives only short-lived, scoped operation leases. Browser clients never connect directly to the PC agent.

## 5. Application identity and data model

The implementation should introduce versioned schemas and migrations only after the data model is reviewed. Candidate logical records:

- applications: immutable application_id, tenant ID, display name, kind, source, status, created/updated timestamps.
- application_sources: project/repository identity, immutable source revision or snapshot digest, provider metadata.
- application_installations: installation ID, enrolled device ID, normalized install identity, detected version, install scope, observation timestamp.
- application_adoptions: application ID, installation ID, approving principal, approved capabilities, approval timestamp and revocation timestamp.
- devices: device ID, principal/tenant binding, agent version, platform, enrollment/revocation state, last-seen time and capability manifest.
- application_operations: operation ID, application/device IDs, requested typed action, actor, policy decision, idempotency key, state, timestamps, result/error code and reconciliation state.
- application_events: append-only operation lifecycle events.
- application_grants: principal/tenant/application capability grants with issuer, expiry and revocation.
- audit_events: actor, tenant, target, action, decision, reason code, operation ID, timestamp and safe evidence references.

Do not persist raw secrets, command-line strings containing credentials, environment secret values or unnecessary personal data. Avoid storing full process command lines by default because they can contain secrets. Use normalized executable identity, signer/publisher metadata when available, file version, path class and a digest.

Application identity must not rely on display name alone. An installed-app identity should include device ID, normalized installation source/identifier, executable or package identity, publisher/signature metadata where available, and a stable record ID. Ambiguous matches remain UNKNOWN and cannot be controlled.

## 6. Installed-PC discovery and adoption

### Discovery is read-only

The first PC agent milestone inventories only supported, non-sensitive application metadata. Candidate Windows sources may include registered uninstall entries and supported package inventory APIs. The exact providers and fields must be documented and tested before implementation.

- No recursive full-disk scan.
- No reading application data, browser profiles, documents, credentials, tokens or user content.
- No executing discovered binaries to identify them.
- No automatic enrollment/adoption.
- Exclude or mark protected OS components, security tools, drivers, services and ambiguous entries as not controllable.
- Apply size, time, record-count and path bounds; normalize and redact paths before remote display.
- Show discovery timestamp and inventory freshness.
- Discovery failure or incomplete inventory is UNKNOWN, not an empty inventory.

### Adoption is explicit

A user reviews a candidate and adopts it into an authorized tenant/application workspace. Adoption records the exact installation identity and the capabilities granted. Revocation disables new operations and requires safe reconciliation of any in-flight operation.

### Initial supported capability tiers

1. Observe: metadata, process presence, health, version and safe logs where supported.
2. Open: launch a known executable/package through a typed adapter with a validated target; never arbitrary command text.
3. Lifecycle: start/stop/restart only for application types with an explicit, reviewed adapter and safe ownership model.
4. Update/rollback: later phase, only when package source, signature, rollback material and recovery path are verified.

Do not expose Stop/Restart for an arbitrary process merely because its PID was discovered. Process identity must be bound to an adopted application instance and verified against PID reuse, executable identity and start time. Service control requires a separate privileged adapter and is outside the initial unprivileged agent.

## 7. Remote control and device security

- PC agent initiates outbound connections to a configured HTTPS DCP endpoint; no router port-forwarding or public inbound listener.
- Use TLS certificate validation and a dedicated device identity. Prefer short-lived, audience-bound credentials with rotation and revocation.
- Bind each device to an eligible principal and tenant through a server-side enrollment approval.
- Each operation is checked against current account state, tenant membership, device status, app adoption, capability grant, operation policy and current app/device state.
- Agent receives a bounded typed operation lease, not shell text or arbitrary executable/argv from the browser.
- Agent validates operation ID, target application identity, allowed capability, expiry, replay/idempotency and local policy before execution.
- Agent reports observed before/after state; an accepted request is not a completed operation.
- Network loss transitions the operation to UNKNOWN until reconciliation. Never blindly repeat a non-idempotent operation.
- Remote sessions require session expiry, logout/revocation, CSRF protection for browser mutations, rate limits and audit.
- Remote control must remain disabled until the production identity ingress and Windows agent trust/rotation/revocation acceptance are proven.

## 8. Authorization model

Use server-side authorization on every request and every operation. UI visibility is not enforcement.

| Role (illustrative) | Read inventory | Adopt app | Open app | Lifecycle control | Manage grants/devices | Infrastructure |
|---|---:|---:|---:|---:|---:|---:|
| Viewer | Granted apps only | No | No | No | No | No |
| Member | Granted apps | Own/authorized | Granted capability | Explicit app grant only | Own device request | No |
| Operator | Tenant apps | Per tenant policy | Granted capability | Explicit app grant and policy | Limited tenant scope | No by default |
| Owner | Tenant administration | Yes | Yes | Yes, within safety policy | Tenant administration | Separate explicit infrastructure gates |

These are role ceilings, not automatic grants. A Member does not become an Owner; an Owner in one tenant does not automatically administer another tenant. Device enrollment, app adoption and grants must carry tenant scope. Cross-tenant access is denied unless an explicit, reviewed sharing contract exists. Issue #174 remains a prerequisite for broad multi-account production use.

## 9. Application Control UI

### Main navigation

- Overview
- Applications
- Installed on Devices
- Devices & Agents
- Operations
- Builds & Artifacts
- Monitoring
- Access & Policies
- Audit
- Settings

### Application Library

Each card/row should show name, app type, source/device, version, last-seen time, health, controllable capabilities and a truthful state: READY, DEGRADED, OFFLINE, BLOCKED or UNKNOWN. Do not show fake runtime metrics or fabricated status.

### Application Detail

Tabs: Overview, Runtime, Operations, Logs, Builds, Artifacts, Access, Audit, Settings. Actions appear only when both adapter capability and server-side grant are present. Disabled actions explain the missing gate. Every operation displays requester, target, confirmation requirement, expected effect and resulting evidence.

### Operations Console

Show queued/running/reconciling/succeeded/failed/cancelled/unknown states, timestamps, safe output, actor, device and app identity. A timed-out request is UNKNOWN until reconciled. Destructive or disruptive operations require an explicit confirmation bound to the exact app/device/action.

### Responsive behavior

Desktop uses a persistent navigation rail and detail workspace. iPhone uses a compact navigation pattern, readable operation cards and touch targets. Responsive UI must not weaken confirmation or authorization. PWA caching is static-shell-only; private API responses and operation results are never cached by the service worker.

## 10. Delivery plan and separate PR boundaries

Every PR is based on the then-current main (unless an explicitly reviewed dependency is unavoidable), narrowly scoped, Draft initially, and has exact-head CI plus focused tests. Do not stack implementation PRs on an unmerged feature branch without documenting the dependency and merge order.

| WP / PR slice | Deliverable | Required acceptance | Runtime state |
|---|---|---|---|
| APPCTRL-00 — plan and source baseline | This architecture/implementation plan, current-main reuse map, dependency and acceptance register | Link check, plan review, verify no runtime behavior changed | No feature enabled |
| APPCTRL-01 — application domain contract | Typed app/device/installation/adoption/operation schemas, state machine, API/OpenAPI contract, migration strategy | Schema validation, backward-compatibility tests, invalid-state/property tests, idempotency model review | Contract only |
| APPCTRL-02 — registry API | DCP project catalog adapter plus server-side application registry CRUD/read API; no installed-app scan yet | tenant isolation tests, ownership checks, pagination, validation, audit, stale-source handling | Read-only |
| APPCTRL-03 — Windows agent enrollment | Device identity, enrollment approval/revocation, health heartbeat, capability attestation | replay, expiry, rotation, revocation, impersonation, offline/reconnect tests | Observe only |
| APPCTRL-04 — installed-app inventory | Bounded read-only inventory providers and candidate review UI | privacy field allowlist, protected-app exclusions, path/signature ambiguity, large inventory, incomplete scan UNKNOWN | Discovery only |
| APPCTRL-05 — adoption and grants | Explicit adoption, per-app capability grants and revocation | cross-tenant denial, stale grant, actor/tenant mismatch, revocation during in-flight operation | No process control |
| APPCTRL-06 — local observe/open adapters | Read-only process/app status and typed Open for one narrowly supported app class | PID reuse, executable substitution, argument injection, path swap, user-session boundaries, audit and Windows host acceptance | Observe/Open only after gates |
| APPCTRL-07 — lifecycle adapters | Start/Stop/Restart for specifically approved application classes | process-tree containment, race/replay, ownership, timeout/cancel, crash recovery, no collateral process termination, target-host acceptance | Per-adapter opt-in |
| APPCTRL-08 — remote operations | Outbound agent channel, lease protocol, mobile/browser operations UI | OIDC, CSRF, TLS, credential rotation/revocation, reconnect/UNKNOWN reconciliation, iPhone and desktop E2E | Remote disabled until all gates pass |
| APPCTRL-09 — app build/release lifecycle | Bind existing Job/Runner/Artifact pipeline to app records and immutable source provenance | exact-SHA build/test evidence, artifact digest/download, authorization, rollback provenance | Build-only first |
| APPCTRL-10 — monitoring and recovery | Health/resource/event aggregation, backup/restore and safe rollback workflow | metric provenance, stale data, retention, recovery drills and audit | Read-only monitoring first |
| APPCTRL-11 — UI/UX completion | Unified design system, application-centric navigation, responsive detail and operations screens | visual regression, keyboard/accessibility, responsive desktop/iPhone, browser smoke and no dead controls | No extra authority |
| APPCTRL-12 — production readiness | Security review, tenant isolation, operational runbooks, disaster recovery, signed agent update path | complete threat model, target-host matrix, exact-head CI, production-like E2E, revocation/rollback drills and explicit owner approval | Still gated pending approval |

## 11. Operation state machine

Minimum states:

- requested: request accepted for policy evaluation.
- denied: policy denied; no side effect permitted.
- queued: authorized and durably recorded.
- leased: assigned to one authenticated device/agent with expiry.
- running: agent reports execution started for the exact operation.
- reconciling: result is uncertain; query observed state before retry.
- succeeded: desired state independently observed and evidence stored.
- failed: operation failed and observed state is known.
- cancel_requested: cancellation requested, not yet confirmed.
- cancelled: agent confirms safe stop and final state is reconciled.
- unknown: state cannot be safely determined; no automatic retry.

All mutations require idempotency keys and immutable operation IDs. State transitions are validated server-side and recorded append-only. Only the active lease holder may report execution results. A late report from an expired/replaced lease is rejected or retained as non-authoritative diagnostic evidence.

## 12. Security threat model and adversarial acceptance

Tests must cover at minimum:

- Unauthenticated and wrong-tenant access to application/device/operation IDs.
- Member/Viewer privilege escalation, forged tenant/principal/role headers and stale/revoked sessions.
- Agent impersonation, stolen/replayed/expired credentials, credential rotation and device revocation.
- Browser-origin/CSRF failures, duplicate idempotency keys with conflicting payloads and replayed operations.
- PID reuse, process name spoofing, executable replacement, reparse points/symlinks, path traversal and TOCTOU races.
- Argument injection, shell metacharacters, environment leakage, secret-bearing command lines and log redaction.
- Attempts to stop protected/system/security processes, processes owned by another user/session or unrelated descendants.
- Agent crash, network partition, clock skew, duplicate delivery, delayed response and UNKNOWN reconciliation.
- Oversized inventory, malformed registry entries, inaccessible paths, partial scan and stale observations.
- UI tampering, direct API calls bypassing hidden/disabled controls, service-worker cache leakage and mobile session expiry.

A passing unit test is not Windows target-host acceptance. A GitHub-hosted Windows workflow is not automatically proof of the user's supported PC configuration. Host acceptance must record OS build, agent/runtime versions, exact tested commit, test outcomes, cleanup, process ownership evidence and evidence digest.

## 13. Definition of Done

A feature is DONE only when all relevant conditions hold:

1. Source code and API contract are implemented on a reviewable branch.
2. Authorization is enforced server-side, including tenant, device, app and capability scope.
3. Negative/adversarial tests prove denial and absence of side effects.
4. Exact-head CI passes all required checks; skipped, stale, pending or missing evidence is not PASS.
5. Supported Windows host acceptance is complete for OS-dependent behavior.
6. Operation results are independently reconciled; timeout/network loss is not reported as success.
7. Audit evidence records actor, tenant, target, action, decision, operation ID and outcome without secrets.
8. Browser/mobile E2E and accessibility/responsive checks pass for UI slices.
9. Documentation, OpenAPI, test inventory, implementation status and continuity ledger are updated.
10. Runtime feature flags remain OFF until the exact feature's acceptance and separate activation approval are complete.

No merge bypass, no production deployment, no cloud provisioning, no privileged service changes and no global process-control enablement are authorized by this plan.

## 14. Immediate execution order

1. Complete APPCTRL-00 plan PR and reconcile review feedback.
2. Start APPCTRL-01 contract/schema PR from the latest main after APPCTRL-00 is merged or explicitly accepted as a dependency.
3. In parallel, source-audit current OIDC/tenant, Local Auth Proxy and Local Project Registry contracts to define the narrowest safe integration points.
4. Implement registry read-only before Windows inventory.
5. Implement device enrollment and read-only inventory before any app operation.
6. Implement adoption/grants before Open or lifecycle commands.
7. Keep remote control OFF until device trust, production identity and tenant isolation are accepted.
8. Deliver the redesigned app-centric UI against real API states, never placeholder success data.

**Current authorization:** plan and feature-branch implementation work are authorized. Merge, deployment, production identity configuration, secret changes, privileged agent installation, global discovery, process/service control and remote execution activation remain separately gated.


## 15. User interaction contract — button-driven, not copy/paste

The primary product interaction is an action-oriented control surface. Do not design the main Application Control Center as a documentation page, command prompt, collection of text boxes, or a screen that asks the user to copy commands into another application.

### Application controls

- Application Library is a set of application cards/rows with identity, device/project, observed status, granted capabilities and last operation.
- Application Detail presents direct actions as buttons: Open, Start, Stop, Restart, Build, Test, Preview, Update and Rollback only when that exact adapter and capability are implemented and accepted.
- Buttons call authenticated DCP API operations. They never run local browser JavaScript as a substitute for a server operation, and never instruct the user to paste a command into PowerShell.
- The UI must not show an action as available merely because it is visually designed. The backend must return the capability and current policy decision; the server rechecks authorization at request time.
- Each action has a clear disabled state and reason (unsupported adapter, no grant, device offline, acceptance pending, app identity ambiguous, or policy denied).
- Confirmation is required for disruptive actions and binds to the exact app, installation/device, operation and requested action. A generic "Are you sure?" is insufficient.
- Operation progress, result, failure and uncertainty are shown in the same application view, with a link to audit evidence. A network timeout is UNKNOWN/reconciling, never a fabricated success.
- The default workflow is: select app → inspect status → press an authorized action button → confirm if required → observe operation progress → see reconciled result. No command-copy step.

### Terminal is the explicit exception

Terminal Studio is the only area where script/command templates are presented. It is still a curated, button-driven library, not a raw shell editor:

- Present scripts as searchable category cards/list rows with a human-readable name, description, supported OS, prerequisites, risk/mutation class, network policy, timeout/output bounds, and current execution status.
- Each script has buttons such as **Details**, **Preview**, and (only after acceptance) **Run**. Run is a real app-authorized Job action with confirmation, status, output, cancellation and audit; Preview never claims to execute.
- No arbitrary Shell/PowerShell/CMD/Bash input, no raw executable/argv/cwd/environment fields, and no instruction to copy-paste generated commands into a terminal.
- Each script description must state: purpose, what it reads/changes, prerequisites, supported platforms, expected result/evidence, whether network is used, whether approval is needed, and recovery/rollback behavior where relevant.
- Imported script packs remain inert until separately reviewed, registered in the trusted catalog, and authorized. Approval/review alone is not execution permission. Script files are not executed on import.
- Search/filter and category navigation must be available; avoid a single long dropdown as the primary library experience.
- A Run button is visible/enabled only when the template, platform isolation, project/workspace scope, Runner capability, user grant and exact-head/host acceptance all pass.

### Current catalog inventory — source-audited on main

The current built-in catalog in `tools/cloud_gateway/terminal_catalog.py` contains exactly seven entries:
1. **Git status** — inspect changed/untracked files in the assigned project; read-only.
2. **Git diff** — inspect tracked working-tree changes; read-only.
3. **Recent Git history** — inspect a bounded number of recent commits (limit 1–50); read-only.
4. **Inspect a commit** — inspect one exact full commit SHA; read-only.
5. **Compare working tree to commit** — compare against one exact full commit SHA; read-only.
6. **Python version** — inspect the Python interpreter version; read-only.
7. **Node.js version** — inspect the Node.js runtime version; read-only.

All seven are network-denied, workspace-bound, output/time-bounded, and currently `execution_enabled=false`. Therefore the current honest UI state is **Preview only; no script can currently run**. The API/authorization/Job path exists but fails closed, and the OS isolation acceptance is not complete for supported hosts. Do not imply these seven have run successfully from the Dashboard.

The repository documentation describes additional future command categories (PowerShell diagnostics, DCP health, framework detection, Node/Python/Flutter build and test, browser tests, dependency installation, security scans). These are not all present in the current built-in catalog. Add each only as a separate template with a reviewed executable adapter, typed parameter schema, risk class, platform coverage, tests and acceptance evidence. Do not label a category as available until its templates are actually registered and tested.

### Initial curated catalog expansion sequence

Add templates in small independently tested groups, all remaining disabled until acceptance:
- **DCP diagnostics:** service/API health, agent/runner status, safe bounded log summary, version and configuration-presence checks (never secret values).
- **Toolchain diagnostics:** Python, Node.js, Git, Flutter/Dart, Java/Gradle, .NET, PowerShell versions and readiness checks only when the corresponding trusted executable adapter exists.
- **Repository inspection:** status, diff, branches, bounded log, commit inspection, changed-file summary and safe validation checks.
- **Project validation:** language/framework detection and existing repository test/lint/type-check commands with fixed targets and bounded resources.
- **Build/preview:** fixed build targets and preview health checks, separate from test and release actions.
- **Security/evidence:** dependency audit, secret-presence scan that does not disclose values, artifact digest/provenance verification and acceptance-evidence collection.
- **Mutation/network tasks:** dependency installation, format/write operations, package publishing, deploy and destructive cleanup are separate risk tiers and remain disabled pending dedicated policy, approval, isolation and rollback acceptance.

This interaction contract supersedes any mockup or UI proposal that relies on command copying, generic text-entry controls or non-functional action buttons.


## Current-main source reconciliation — 2026-12-19

**Observed source baseline:** `main@501693dbea995ef22628609585f291cd656a2d79`. This addendum supersedes stale candidate-PR status statements for the current implementation inventory; the dated 2026-11-30 design baseline above remains historical.

### Merged contract foundation

- PR #180 (this implementation plan) merged on 2026-12-05; merge commit `3e4b325ef6588e89d3a438ae6bff81e78a6c9ad2`.
- PR #181 (typed Application Control domain schema and tests) merged on 2026-12-14; merge commit `9f6d062b8a3fc50c83bebb6ce8e175cc5de4d4b9`.
- `schemas/application-control.schema.json` is present on main. Draft 2020-12 v1 currently defines six closed record types: application, device, installation, application grant, typed application operation and application event. The schema constrains identity, source references, platform/capability enums, grant state, typed action/operation state and event attribution. It explicitly describes data contracts only; it does not authorize or execute operations.
- `tests/test_application_control_schema.py` is present on main with schema validity, DCP-managed and installed-app records, typed operation acceptance, rejection of shell/argv and unknown fields, unsupported capabilities and invalid operation/identity coverage. The test suite is contract validation, not runtime acceptance.

### Current runtime inventory and non-claims

Targeted source searches on the observed main SHA found:
- no `ApplicationRegistry` symbol;
- no `/api/applications` route;
- no runtime occurrence of the planned `application_adoptions` or `application_operations` stores (those names remain in this design plan);
- schema and test references for `application_id`, but no dedicated registry/operations service surfaced.

The existing Local Project Registry is for explicitly enrolled project sources; it is not installed-application discovery/adoption. RuntimeManager supervises bounded project preview/runtime sessions; it is not a general Windows installed-app process/service controller. Job Control Plane is for jobs and leases; its lifecycle must not be confused with application lifecycle. These components are reuse boundaries, not proof that app adoption, per-app grants, device enrollment, process control, remote agent operations or reconciliation are implemented.

### Delivery status after reconciliation

| Slice | Current evidence | Remaining gate |
|---|---|---|
| APPCTRL-00 plan | PR #180 merged; this plan is current design reference | Keep design claims distinct from implementation |
| APPCTRL-01 domain contract | PR #181 merged; schema and contract tests exist on main | Keep one canonical schema; add source-to-API traceability and close inventory gaps |
| APPCTRL-02 registry API | No dedicated registry/read API found in targeted source search | #484: tenant-owned store/API, current membership and resource authorization, audit |
| APPCTRL-03 Windows agent | Schema can represent devices/installations; no agent implementation was found in this audit | Separate enrollment/attestation/revocation and read-only inventory gates |
| APPCTRL-04 adoption/grants | Grant record schema exists; runtime enforcement/adoption not evidenced | Explicit adoption and per-app grants with revocation and isolation tests |
| APPCTRL-05 observe/open/lifecycle | Typed operation record exists; no app operation handler/agent execution was found | Reviewed typed adapters, state reconciliation, audit and Windows host acceptance |
| APPCTRL-06 remote operations | Architecture only | Outbound device trust, short-lived lease, revocation and browser/mobile acceptance |
| APPCTRL-07 build/release and UI | Reuse #241/#242/#244; no full application lifecycle E2E is claimed | Exact-SHA artifact provenance, Dashboard flows, UXQA and release gates |

The atomic delivery issues #483–#487 now track source reconciliation, registry/authz, import/version/revocation, preview/provenance and Dashboard E2E respectively. They do not authorize production deployment, external publication, cloud provisioning, arbitrary shell, process termination or host mutation. Device discovery begins read-only; control requires explicit adoption, scoped grants, independently reviewed adapters and target-host evidence.


## Current-main source reconciliation — 2026-12-22

**Observed source baseline:** `main@d3b073cb11d29f917e7912f652ee5684726de9d2`. The earlier 2026-12-19 source snapshot remains historical; this addendum re-anchors the bounded APPCTRL finding to current main.

A commit-range comparison from the prior APPCTRL evidence baseline `501693dbea995ef22628609585f291cd656a2d79` to current main found no changes to `schemas/application-control.schema.json` or `tests/test_application_control_schema.py`. The intervening changes include other Work Playlist, Gateway, ARPS, COMPAT, RCEP, workflow and VRAM work; they are not evidence of an Application Control registry or runtime implementation.

The source finding remains bounded: the merged plan/schema foundation exists, while a dedicated tenant-owned application registry/store, adoption enforcement, installed-app/device trust and application operation runtime remain unverified. PR #501 adds a closed-record schema regression test; it is not runtime acceptance. Child Issues #484–#487 and parent #249 remain open.
