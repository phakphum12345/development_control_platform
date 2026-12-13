# Product Requirements — Universal Automation Center

## 1. Goals

1. Provide one DCP Dashboard location to create, inspect, approve and audit automation jobs.
2. Let a user select Local, GitHub or Hybrid execution for each job, subject to verified runtime capability and policy.
3. Connect external websites/services through provider-supported authorization and least-privilege API adapters.
4. Allow a plugin to be installed, configured, enabled, disabled, updated and disconnected without changing the DCP Core.
5. Reuse DCP identity, tenant authorization, job store, scheduler/lease primitives, audit, policy and CEEP evidence.
6. Provide a safe configuration/discovery/preview MVP before enabling consequential external or host actions.

## 2. Non-goals

- Replacing GitHub, GitLab, cloud providers or their native workflow engines.
- Scraping websites, automating login forms, collecting passwords/cookies or bypassing provider access controls.
- Providing arbitrary shell/terminal execution from the cloud control plane.
- Automatically enrolling self-hosted runners, changing branch protection, approving one's own PR, or bypassing review gates.
- Creating a second identity provider, tenant store, scheduler, job database, audit subsystem or secrets manager.
- Applying VRAM ZRAM/swap/pagefile settings as part of the Automation Center MVP.
- Claiming that a configured plugin or selected runtime is connected, healthy or authorized without fresh evidence.

## 3. Users and actors

- **End user:** selects runtimes, connects accounts and requests jobs within personal/tenant authority.
- **Tenant administrator:** manages tenant-scoped plugin availability and connection policies.
- **Platform operator:** manages global plugin catalog, provider metadata, system health and safety policy.
- **Reviewer/approver:** approves high-impact actions where policy requires independent approval.
- **Worker/Agent:** executes only leased, scoped jobs; it is not an identity or policy authority.
- **Plugin maintainer:** publishes signed/versioned adapter packages and security metadata.
- **Auditor:** reads permitted evidence without gaining execution authority.

## 4. Core user journeys

### UJ-01 — Connect a provider account
1. User selects a provider from Plugin Center.
2. DCP displays publisher, requested scopes, data access, actions and retention.
3. User starts provider authorization.
4. Provider redirects to a registered callback; DCP validates state, issuer, audience and PKCE where supported.
5. DCP stores encrypted tokens bound to user, tenant, provider and plugin.
6. DCP performs a minimal read-only connection test and displays granted scopes and expiry.
7. User can revoke/disconnect at any time.

### UJ-02 — Run a Local job
1. User selects Local runtime and a registered device.
2. DCP verifies agent identity, health, capabilities and lease eligibility.
3. User reviews the action plan and requested filesystem/process capabilities.
4. Policy authorizes the request; any required approval is collected.
5. DCP issues a short-lived job lease.
6. Agent executes inside its accepted isolation boundary and returns signed/verified evidence.
7. DCP validates completion and records audit/checkpoint state.

### UJ-03 — Run a GitHub job
1. User selects a repository and workflow.
2. DCP resolves repository access from the connected GitHub identity.
3. DCP validates workflow allowlist, branch/ref, inputs and Actions permission.
4. User confirms consequential dispatch if required.
5. DCP dispatches the workflow and records provider run identifiers.
6. DCP polls or receives verified webhooks and reports terminal status.

### UJ-04 — Run a Hybrid job
1. User defines a directed acyclic graph (DAG) of steps and artifact edges.
2. Each step has an explicit runtime, capability set, input contract and output contract.
3. DCP checks that every cross-runtime artifact edge has an approved transfer policy.
4. DCP previews the full DAG, cost, data movement and approvals.
5. DCP schedules only ready steps; downstream steps wait for verified upstream evidence.
6. Cancellation or failure propagates according to declared policy.

### UJ-05 — Add a website API plugin
1. User chooses a catalog plugin or imports an OpenAPI document.
2. DCP validates schema size, references, servers, auth declarations and operation count.
3. All operations are untrusted and disabled until reviewed and explicitly enabled.
4. User binds a provider connection and selects allowed operations.
5. DCP performs contract validation and a safe read-only smoke test.
6. Write operations remain approval-gated and scope-limited.

## 5. Functional requirements

| ID | Requirement | Acceptance evidence |
|---|---|---|
| UAC-FR-001 | Runtime selection supports Local, GitHub and Hybrid | API/UI contract tests |
| UAC-FR-002 | Runtime selection is explicit per job | Persisted job plan and audit event |
| UAC-FR-003 | Runtime capability discovery is read-only | Probe tests and side-effect assertions |
| UAC-FR-004 | Plugin catalog exposes publisher, version, capabilities and trust state | Manifest validation tests |
| UAC-FR-005 | Plugin lifecycle supports install/enable/disable/update/remove | State transition tests |
| UAC-FR-006 | Provider connections are user/tenant scoped | Cross-tenant negative tests |
| UAC-FR-007 | OAuth state/PKCE/issuer/callback validation is enforced when applicable | OAuth adversarial tests |
| UAC-FR-008 | API-key providers use explicit secure entry and rotation | Secret-store tests |
| UAC-FR-009 | OpenAPI import is validated and non-executable by default | Parser fuzzing and safe-default tests |
| UAC-FR-010 | Jobs support idempotency, dependency DAGs and cancellation | Job-store and scheduler tests |
| UAC-FR-011 | Hybrid artifact movement is declared and auditable | Transfer policy tests |
| UAC-FR-012 | Job evidence binds source revision, plugin version and runtime | Evidence integrity tests |
| UAC-FR-013 | Approvals are independent where policy requires | Approval and self-approval negative tests |
| UAC-FR-014 | Disconnect/revoke prevents new token use | Revocation race tests |
| UAC-FR-015 | UI exposes status and blocker reasons without implying unsupported capability | UX and contract tests |
| UAC-FR-016 | All state-changing API calls use idempotency and concurrency controls | Replay/concurrency tests |
| UAC-FR-017 | Audit and authorization cannot be disabled by user preference | Policy invariant tests |
| UAC-FR-018 | VRAM is displayed through its own Core contract only | Integration boundary tests |

## 6. Non-functional requirements

- **Security:** least privilege, tenant isolation, no secrets in source/logs, fail-closed validation, secure token lifecycle.
- **Availability:** provider outages are isolated; job state is recoverable; no unbounded retries.
- **Performance:** dashboard lists are paginated; provider calls are bounded and rate-limit aware; UI does not synchronously wait for long jobs.
- **Scalability:** job dispatch is queue-based; per-tenant and per-provider concurrency limits are enforced.
- **Portability:** Local Agent supports explicitly accepted Windows and Linux versions; unsupported platforms report UNKNOWN/UNAVAILABLE.
- **Accessibility:** keyboard operation, semantic labels, focus handling, contrast and screen-reader status announcements.
- **Observability:** structured logs, trace/correlation IDs, metrics, health and audit events without token or sensitive payload leakage.
- **Maintainability:** stable plugin API versions, compatibility policy, migrations and deprecation windows.
- **Data minimization:** persist only fields required for the stated workflow and retention policy.

## 7. Capability and state vocabulary

Never collapse these states:

- **selected:** user requests the capability.
- **declared:** plugin/runtime manifest says it supports the capability.
- **detected:** fresh probe found evidence.
- **compatible:** policy and platform constraints permit it.
- **authorized:** identity has the required provider and DCP permissions.
- **configured:** user supplied valid configuration.
- **available:** runtime/provider is currently reachable.
- **active:** capability is currently executing.
- **effective:** evidence confirms the requested effect.
- **unknown/unavailable/denied:** explicit non-success states.

## 8. Release acceptance

The first release may be accepted as a read-only/configuration MVP when catalog browsing, runtime discovery, provider metadata validation, job preview, audit, and safe connection-state UI are tested. It must not claim write execution or account integration until the corresponding provider and security gates pass.
