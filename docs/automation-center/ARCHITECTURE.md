# Architecture and Ownership

## 1. Architectural model

The Universal Automation Center is a **control-plane feature** inside DCP. It coordinates existing domain services and execution adapters; it must not duplicate their authority.

```text
DCP Dashboard / CLI / REST clients
              |
        DCP Gateway
              |
  Identity + Tenant Authorization
              |
  Policy / Approval / Audit
              |
 Automation Center API + Planner
              |
 Existing Job Store / Queue / Lease / Checkpoint
       /              |               \
 Local Adapter    GitHub Adapter    Plugin Runtime
       |              |               |
 Local Agent     GitHub Actions   Provider APIs
       \____________ Evidence ____________/
                       |
                 DCP Evidence Store
```

The diagram is conceptual. Every box must be mapped to current-main source and tests before implementation. A diagram is not evidence that a component exists.

## 2. Planes and boundaries

### Control plane
- Authenticates the caller through existing DCP identity/session mechanisms.
- Resolves tenant and membership from trusted server-side identity.
- Evaluates permissions, policy, approval and rate limits.
- Validates runtime and plugin manifests.
- Creates typed job plans and schedules existing job primitives.
- Issues bounded leases and verifies returned evidence.
- Owns audit and continuity records.

The control plane must not execute user OS commands, run arbitrary plugin code in the API process, or store provider credentials in job payloads.

### Execution plane
- Local Agent executes accepted local tasks.
- GitHub Actions executes repository workflows.
- Plugin adapters call external provider APIs through a constrained outbound network boundary.
- Workers receive only a job-scoped lease and the minimum required capabilities.
- Workers do not make tenant, identity, approval or merge decisions.

### Provider plane
External websites and services remain authoritative for their own account permissions, API behavior, rate limits, revocation and data. DCP cannot claim that provider-side state is complete unless it has fresh evidence.

## 3. Ownership matrix

| Concern | Canonical owner | Automation Center responsibility |
|---|---|---|
| User identity/session | Existing DCP identity/session services | Consume verified principal only |
| Tenant membership | Existing tenant authorization | Require fresh authorization at protected operation |
| Permissions/policy | DCP policy/Gateway | Declare required actions and enforce policy |
| Audit | Existing DCP audit subsystem | Emit typed events and evidence references |
| Jobs/leases/checkpoints | Existing DCP job lifecycle primitives | Orchestrate via approved interfaces |
| Plugin catalog | Automation Center domain | Own plugin metadata and trust state |
| Provider credentials | DCP encrypted credential boundary | Bind/retrieve scoped references, never expose secrets to UI |
| Provider account | External provider | Respect consent, scopes, rate limits and revocation |
| Local OS execution | Explicitly accepted Local Agent boundary | Submit scoped plan; never run commands in cloud |
| GitHub workflow | GitHub Actions | Dispatch and observe only authorized workflow |
| VRAM memory policy | VRAM Core under #298 | Present status and call VRAM contract |
| Research OS domain policy | Research OS | Integrate through published API, no direct DB access |

## 4. Reuse decisions

Before coding, inspect current main for the exact implementations and API boundaries of:
- Gateway request dispatch, verified identity, tenant authorization, CSRF and route permissions.
- JobStore, child event/log ownership, leases, idempotency, cancellation, retries and checkpoint integrity.
- Existing local runner discovery/preflight and process-isolation acceptance.
- Existing dashboard navigation, route handlers and accessibility patterns.
- Audit sinks, evidence artifact validation and CEEP workflows.
- Research OS integration and data ownership.

Reuse only after verifying current source and tests. Do not infer that a similarly named component provides the required isolation or tenant guarantee.

## 5. Component responsibilities

- **Automation Center API:** typed request/response boundary; no provider-specific business logic.
- **Runtime Registry:** declared and detected runtime capabilities, version and trust state.
- **Plugin Registry:** signed/versioned manifests, compatibility, publisher and lifecycle.
- **Connection Manager:** references provider connections and scope metadata; secret bytes remain in vault boundary.
- **Planner:** pure validation of job DAG, permissions, runtime requirements and data transfer edges.
- **Dispatcher:** submits ready steps to existing job queue/worker lease APIs.
- **Provider Adapters:** typed API calls with bounded network policy and normalized errors.
- **Evidence Verifier:** checks provenance, job/run identity, digest, timestamps and source revisions.
- **UI:** calls APIs; it is never a security boundary.

## 6. Tenant and resource ownership

Every persisted connection, plugin installation, job, artifact, approval and evidence record must have explicit owner scope. Tenant scope is derived from verified server-side identity and fresh membership checks, never from user-controlled headers, email, repository names or arbitrary request fields.

Legacy or ambiguous records are quarantined; do not backfill them into a tenant by inference. Child events/logs/artifacts must be accessed through a scoped parent resource query or transaction.

## 7. Network and data flow

- Provider API traffic originates from a controlled adapter/worker egress path.
- Browser redirects return only authorization codes and state; access tokens never appear in redirect URLs.
- Local Agent initiates outbound authenticated connections; do not require public inbound ports.
- Hybrid artifact transfers use an explicit allowlist, content type/size bounds, malware/content scanning where appropriate, digest verification and retention policy.
- Webhooks are untrusted until signature, timestamp, delivery ID and replay checks pass.
- Plugin-supplied URLs are untrusted and must pass SSRF/DNS/IP/redirect controls.

## 8. Failure isolation

A provider outage must not corrupt DCP job state. A Local Agent disconnect must expire its lease and preserve checkpoint state. A plugin crash must not crash the API process. A malformed provider response must be quarantined as a failed step with redacted evidence. Retry is bounded and idempotency-aware.

## 9. Deployment topology

Initial target: DCP control plane + existing DCP storage/queue + separately isolated Local Agent + GitHub-hosted Actions + provider API adapters. A separate plugin execution sandbox may be introduced only after its isolation and supply-chain controls are accepted. Do not deploy a new cloud service, create paid resources or enroll runners without explicit approval.
