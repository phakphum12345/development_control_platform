# DCP Runner Collaboration & Execution Protocol (RCEP)

**Status:** DESIGN / PLANNED — not an implementation or authorization to enable execution  
**Applies to:** Runner Management and Runner Detail pages only  
**Operating protocol:** DCP-CEEP v2.0 (active from 2026-12-19); v1.0 is superseded historical guidance

## 1. Purpose

Provide a predictable, explicit control surface for connecting to an installed local or backend Runner while preventing connection detection from silently authorizing file writes or command execution.

RCEP is a Runner interaction protocol. It extends the existing DCP control plane and must not create a second enrollment, policy, job, or cloud-provisioning system.

## 2. Core invariants

1. **Auto-Connect is not Auto-Execute.** Detection and connection may establish availability and read-only status only.
2. **Installed is not Enrolled. Enrolled is not Connected. Connected is not Authorized.** These states must be displayed independently.
3. **No implicit writes.** A connection, selected mode, prior approval, or successful previous task never grants blanket write permission.
4. **No implicit execution.** A connected or healthy Runner cannot run commands until the current request passes authorization and policy.
5. **Write and execution are separate grants.** Backend execution permission does not grant source-file write permission; file-write permission does not grant command execution.
6. **Per-request scope.** Approval is bound to the task, project/workspace identity, source SHA, operation type, and bounded resource/time limits. Do not persist broad approval across unrelated requests.
7. **Fail closed.** Missing, stale, ambiguous, or unverifiable identity, policy, capability, or evidence blocks the operation.
8. **Revoke and cancel.** Disconnect, cancellation, lease loss, or grant expiry must prevent new work and invoke the existing bounded job/process cleanup path.
9. **No automatic installation or provisioning.** Tool installation, cloud provisioning, VM creation, secrets changes, deployment, push, and merge remain outside this protocol unless separately authorized under their existing gates.
10. **Reuse the control plane.** Use the existing Runner Registry/enrollment, Gateway authorization/policy, scheduler, job lifecycle, provider routing, audit, and cleanup contracts.

## 3. Runner page experience

The controls belong on the Runner Management / Runner Detail page, not the general DCP home page.

The page must show separate, evidence-backed status fields:

- Installation: detected / not detected / unknown
- Enrollment: enrolled / not enrolled / expired / unknown
- Connection: connected / disconnected / reconnecting / error
- Availability: healthy / busy / draining / offline / unknown
- Capabilities: reported capabilities with source and freshness
- Authorization: no grant / request pending / approved for scoped operation / expired / revoked
- Active job: job ID, state, project binding, and cancellation availability where applicable

A green connection or health state must never be presented as proof of authorization.

## 4. Explicit user-selectable actions

### 4.1 Connect Only

- Establish or inspect the Runner connection and report health, enrollment, capabilities, and current jobs.
- Read-only inspection only.
- No source changes, file writes, command execution, installation, or provisioning.

### 4.2 Collaborative Development

- Permit bounded source inspection and task analysis.
- Produce a plan and proposed diff before changing files.
- A write operation requires a separate, explicit approval for the exact task, project/workspace, source SHA, paths, and intended change.
- Show the diff and test evidence; do not silently commit, push, merge, or deploy.

### 4.3 Backend Execution

- Submit only an explicitly approved, typed operation through the existing Job Control Plane.
- Bind approval to the exact project/workspace, source SHA, Runner identity, operation/template, and bounded runtime/resource policy.
- Use structured argument arrays and fixed approved operation contracts; do not accept arbitrary shell command strings.
- Capture job ID, exit code, bounded/redacted output, tool/environment facts, source SHA, timestamps, and cleanup result.
- This action does not authorize file writes outside the operation's separately approved contract.

### 4.4 Disconnect / Disable

- Stop new task admission and revoke pending or active grants where supported.
- Cancel active jobs through the existing lifecycle; report cleanup as PASS only with evidence.
- Preserve enrollment and local data unless a separate explicit operation authorizes changing them.

## 5. Authorization model

Treat these as distinct capabilities:

| Capability | Meaning | Default |
|---|---|---|
| runner.discover | Detect installed Runner metadata | Read-only |
| runner.connect | Establish connection / read health | Explicit connection policy |
| runner.inspect | Read bounded status and project metadata | Read-only |
| project.propose | Produce a plan or patch proposal | No write |
| project.write | Apply an approved diff to scoped paths | Deny until per-request approval |
| job.execute | Execute an approved typed job | Deny until per-request approval |
| runner.disconnect | Stop admission and disconnect | Available to authorized owner |

Authorization must be enforced by the Gateway/server policy, not only by disabled UI buttons. The UI must not manufacture or persist grants.

## 6. Lifecycle

1. Discover Runner without executing project code.
2. Validate Runner identity, enrollment, freshness, and advertised capabilities.
3. Connect and expose read-only status.
4. User selects an explicit action.
5. Build an operation request with exact scope and evidence preconditions.
6. Gateway evaluates principal, policy, Runner state, project/workspace binding, source SHA, operation type, and limits.
7. If required, obtain a distinct approval for write and/or execution.
8. Submit through the existing job lifecycle.
9. Record bounded logs, outcome, source SHA, authorization provenance, and cleanup evidence.
10. Expire/revoke the grant and return to a non-authorized state.

Any state transition that cannot be verified is UNKNOWN or FAIL, never inferred as PASS.

## 7. Audit requirements

Each authorized action must record:

- authenticated actor and authorization decision;
- Runner identity, enrollment identity, and capability snapshot/freshness;
- selected action and operation type;
- project/workspace identity and exact source SHA;
- approved paths or typed operation/template;
- approval reference, policy version, expiry, and limits;
- job ID, timestamps, exit status, bounded/redacted output references;
- cancellation, revocation, and cleanup outcome.

Never record secret values or unrestricted environment contents.

## 8. Implementation phases and exit criteria

| Phase | Deliverable | Exit criteria |
|---|---|---|
| RCEP-0 | Source inventory and contract mapping | Existing Runner Registry, enrollment, Gateway policy, job lifecycle, audit and cleanup integration points are mapped to source and tests |
| RCEP-1 | Runner page status and action selector | Statuses are independent; Connect Only remains read-only; no misleading authorization state |
| RCEP-2 | Server-side authorization | Negative tests prove connect/installed/healthy state cannot authorize writes or execution |
| RCEP-3 | Scoped collaboration writes | Diff-first, path/SHA-bound approval; denial on stale SHA, out-of-scope path, expiry, replay, or revoked grant |
| RCEP-4 | Backend execution | Typed approved jobs only; no arbitrary shell; cancellation, bounded logs, lease fencing and cleanup evidence |
| RCEP-5 | Host acceptance | Supported local/backend Runner acceptance with adversarial tests and exact-SHA evidence |

Do not mark a phase complete based on UI presence or unit tests alone. Real host acceptance remains a separate evidence gate.

## 9. Required regression matrix

- Installed but not enrolled: no authorization.
- Enrolled but disconnected: no execution.
- Connected and healthy: inspection only until explicit approval.
- Connect Only selected: file-write and execute requests are denied.
- Collaborative Development selected: proposal allowed; write denied until separate scoped approval.
- Backend Execution selected: typed job denied without a current job grant.
- Write grant cannot be reused as an execution grant, and vice versa.
- Stale source SHA, changed path, wrong Runner, expired grant, replayed grant, wrong tenant/workspace, and revoked grant are denied.
- Disconnect, cancellation, Runner lease loss, timeout, and restart do not leave unauthorized work running.
- Logs are bounded and redact credentials/secrets.
- No automatic install, cloud provisioning, VM creation, deployment, push, or merge occurs.

## 10. Non-goals

RCEP does not enable arbitrary terminal/PTY access, general untrusted-code execution, automatic dependency installation, cloud resource provisioning, provider activation, production deployment, or OS isolation by assertion. Existing isolation and execution gates remain authoritative.

## 11. Relationship to DCP-CEEP

RCEP defines Runner-specific interaction and authorization semantics. DCP-CEEP v2.0 is the active repository-wide execution, evidence, continuity, reporting, and merge protocol; v1.0 is retained as a historical record. Every RCEP phase must be delivered through DCP-CEEP v2.0 work packages and merge gates.

## 12. RCEP-0 source inventory

The initial source-to-contract inventory is recorded in [RCEP-0 — Runner Source Mapping](DCP-RCEP-0-SOURCE-MAPPING.md). RCEP-0 is complete as a bounded inventory phase only. The mapping confirms existing Registry, enrollment, heartbeat, scheduling, Job lifecycle, Dashboard Local Runner Fleet, and narrow Terminal grant foundations, while recording the missing installation discovery, general project-write grant, general execution authorization, tenant-bound Runner authority, and target-host acceptance. These gaps remain closed gates for later phases.

## 13. RCEP-1 implementation checkpoint

The first RCEP-1 UI slice is recorded in [DCP-RCEP-1-UI-ACCEPTANCE.md](DCP-RCEP-1-UI-ACCEPTANCE.md).

- Connect Only is the default selected presentation mode and performs no write or execution action.
- Collaborative Development is proposal-only in this slice; no source write is available.
- Backend Execution and Disconnect remain disabled because the corresponding server-side authorization and lifecycle contracts are not implemented.
- Installed, Enrollment, Connection and Authorization are displayed as UNKNOWN / NO GRANT until the existing APIs or a future authenticated Agent status contract can provide independent evidence.
- Existing Drain / Enable controls remain scheduler-admission controls and must not be relabeled as Disconnect.
- Mode selection is presentation-only and does not call a backend endpoint or create authority.

This checkpoint does not complete RCEP-1 host discovery, RCEP-2 authorization, RCEP-3 writes, RCEP-4 execution, or RCEP-5 target-host acceptance.


## 14. RCEP-2 authenticated host preflight reporting checkpoint

**Status:** Implemented as an opt-in, authenticated Agent report in PR #204; pending exact-head CI and independent review. This is not an independent attestation of host integrity.

- The Agent collects the existing read-only host preflight and reports a bounded schema over its existing Runner bearer-authenticated Gateway channel.
- `--enroll-only` first records an offline Runner registry entry, then submits the preflight report. It does not heartbeat, claim, or execute jobs.
- Execution-enabled Agent startup refreshes the report after authenticated registration and before entering the heartbeat/claim loop.
- Gateway accepts reports only from a known Runner credential and only after that worker has enrolled/registered.
- Registry performs strict schema, host and capability consistency checks; it stores only an allow-listed tool inventory.
- Android SDK filesystem paths are removed before transmission and again at the registry boundary.
- Registry exposes separate report timestamp, registry state, and heartbeat-derived connection state. An offline enrollment is not displayed as a live connection.
- Dashboard labels the inventory as agent-reported, displays registry/connection separately, and continues to show Authorization as NO GRANT.
- The report does not grant project-write, terminal, backend execution, cloud provisioning, or platform authority. It is not used as a new source of scheduling authority; the existing verified capability allow-list remains the scheduling input.

### RCEP-2 exit criteria still required

1. Exact-head required CI passes on the final PR head.
2. Adversarial tests cover invalid schema, unknown worker, credential absence, capability mismatch, host mismatch, path redaction, and offline-versus-live status.
3. Host acceptance on Windows, Linux, and macOS confirms the actual Agent sends a report without exposing host paths or secrets.
4. Reviewer confirms the report is treated as self-reported inventory, not remote attestation or proof of secure isolation.
5. RCEP-2 must not enable any write or execution mode; those remain separate future phases and grants.
