# Runtime Modes — Local, GitHub and Hybrid

## 1. Runtime selection

Runtime is an explicit property of each job or DAG step:

- `local`: execute on one registered and healthy Local Agent.
- `github`: dispatch an approved GitHub Actions workflow in a selected repository/ref.
- `hybrid`: execute a declared DAG across Local and GitHub steps with explicit artifact transfer edges.

There is no silent fallback. If the selected runtime is unavailable or unauthorized, the job becomes BLOCKED or FAILED with a reason. It must not silently switch from Local to GitHub or vice versa.

## 2. Capability discovery contract

A runtime probe returns:
- runtime ID and immutable agent/provider identity;
- platform and version where relevant;
- agent/adapter version;
- capability IDs and evidence source;
- last-seen timestamp and freshness window;
- health and availability;
- trust/attestation state where implemented;
- supported input/output types and resource bounds.

Probe output is evidence, not authority. The server validates it against registration, policy and freshness. Missing or forged evidence is UNKNOWN and fails closed.

## 3. Local runtime

### Local Agent requirements
- Explicit device registration and user/tenant ownership.
- Outbound authenticated connection to DCP; no public inbound listener required.
- Short-lived, audience-bound job leases with fencing tokens.
- Per-job workspace and explicit filesystem allowlist.
- Process/resource limits and OS-specific isolation acceptance before enabling execution.
- Minimal capabilities; no arbitrary administrator/root execution.
- Signed/versioned agent package and update/rollback policy.
- Heartbeat, health, clock-skew and revocation handling.
- Evidence includes agent identity/version, job/attempt ID, source digest and output digest.

### Safe initial scope
Local MVP is read-only discovery and preview, then non-privileged test tasks in an isolated disposable workspace after acceptance. Do not alter SSH, Chrome Remote Desktop, firewall, boot, service, package or user settings as part of agent installation. Do not enable Terminal templates before the existing cross-platform isolation gate is accepted.

### Local disconnection
On heartbeat loss: stop issuing new leases, allow existing lease expiry, mark runtime OFFLINE, preserve checkpoint and require a fresh preflight before resuming. Do not assume a disconnected process has terminated; process cleanup evidence is separate.

## 4. GitHub runtime

- Prefer a GitHub App with narrowly scoped repository permissions for durable integrations.
- In Actions workflows, prefer the built-in `GITHUB_TOKEN` with explicit job-level `permissions` when sufficient.
- A workflow must explicitly declare `workflow_dispatch` for manual dispatch.
- Validate repository, workflow file/ID, ref, input schema, allowed branch policy and requested capability before dispatch.
- Store workflow run ID, attempt, head SHA, ref, actor, event and provider URLs as evidence.
- Treat GitHub webhook payloads as untrusted until signature and delivery replay checks pass.
- Never use a broad personal access token as a default integration credential.
- Never use DCP to bypass branch protection, required checks, review or merge authority.

### Workflow dispatch
The GitHub Actions workflow dispatch API requires an enabled workflow configured for `workflow_dispatch`; fine-grained tokens require Actions write permission for dispatch. See the official [GitHub workflow REST API](PROVIDER_REFERENCE.md#1-github).

## 5. Hybrid runtime

A Hybrid job is a DAG, not a single opaque shell script. Each node declares:
- stable step ID and dependency IDs;
- runtime selector and required capabilities;
- input/output schema and maximum artifact size;
- source revision and plugin/runtime version;
- data classification and transfer rule;
- timeout, retry and cancellation behavior;
- approval requirements.

Cross-runtime artifacts must be content-addressed and integrity-checked. Transfer must use a DCP-approved storage boundary with tenant ownership, retention and access checks. Never place provider tokens or secrets in artifacts or job logs.

## 6. Scheduling and resource policy

Use existing DCP queue/scheduler/lease primitives after current-main source verification. Add policy for per-tenant concurrency, provider rate limits, local device availability, GitHub concurrency groups, quotas and cost ceilings. A scheduler decision cannot override identity or approval policy.

## 7. Runtime states

`UNREGISTERED → PENDING_APPROVAL → READY → BUSY → IDLE`; and terminal/degraded states `OFFLINE`, `REVOKED`, `QUARANTINED`, `UNHEALTHY`. State transitions are server-controlled and audited. Runtime selection alone does not register or enroll a device.

## 8. Offline and degraded behavior

- Local offline mode may allow explicitly configured read-only local diagnostics, but cannot bypass DCP policy for protected resources.
- GitHub jobs cannot start when provider authorization or repository access is stale.
- Provider outage is represented as UNAVAILABLE, not successful empty data.
- Recovery resumes only from a verified checkpoint and current authorization.
