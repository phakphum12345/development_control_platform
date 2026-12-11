# Test and Acceptance Strategy

## 1. Test principles

Tests must prove both intended behavior and absence of forbidden side effects. A passing unit suite does not prove provider authorization, tenant isolation, OS isolation or production readiness. Use synthetic accounts, disposable repositories, isolated test tenants and disposable workspaces. Never use production credentials or mutate the user's live host during acceptance.

## 2. Test layers

| Layer | Coverage | Evidence |
|---|---|---|
| Static/schema | Plugin manifest, OpenAPI, API schemas, config and policy validation | Validator output, fixtures |
| Unit | Planner, state machine, adapter normalization, idempotency, retry | Test report |
| Contract | Provider adapters and DCP API request/response parity | Contract test report |
| Integration | Gateway, identity, store, audit, queue and vault boundaries | Isolated integration results |
| Adversarial | Tenant escape, SSRF, OAuth replay, malformed webhook, token leakage | Negative test report |
| Runtime | Local Agent and GitHub Actions behavior | Exact runtime and workflow evidence |
| Browser/UI | Responsive, accessibility, route and async-state behavior | Playwright/browser artifacts |
| Recovery | Worker disconnect, provider outage, restart, stale lease and checkpoint restore | Recovery report |
| Security | Threat controls, dependency/provenance, secrets scan | Security audit |
| End-to-end | User connect → preview → approve → execute → verify → revoke | Traceable E2E evidence |

## 3. Required test cases

### Identity, tenant and permission
- Missing, expired, wrong-issuer and wrong-audience sessions are denied.
- Caller-supplied tenant/role/owner fields are ignored or rejected.
- Cross-tenant connection/job/artifact/approval IDs return safe denial.
- Membership revocation races with job creation, dispatch, lease renewal and artifact access.
- Platform-owned and tenant-owned namespaces cannot collide.
- Child events/logs are scoped through the parent job in the storage query/transaction.

### OAuth and credential lifecycle
- State missing, malformed, expired, replayed or mismatched is rejected.
- PKCE verifier/challenge mismatch is rejected where applicable.
- Redirect URI, issuer, audience and provider identity substitution are rejected.
- Missing scopes are reported; no implied privilege is granted.
- Tokens never appear in response, logs, exception text, artifacts or browser storage.
- Refresh token rotation, concurrent refresh and revocation races are safe.
- Disconnect blocks new work immediately, including cached-token paths.

### Plugin and OpenAPI
- Unknown manifest fields, duplicate IDs, invalid versions and unsigned/untrusted publisher state are rejected or quarantined.
- Oversized/deep documents and recursive references are bounded.
- Remote references and unsafe server URLs are blocked by default.
- SSRF tests cover loopback, private, link-local, metadata, IPv6, DNS rebinding and redirect chains.
- WRITE/DELETE/ADMIN operations are disabled until reviewed and granted.
- Malformed provider responses cannot crash the API or poison job state.
- Plugin crash, timeout and resource exhaustion are isolated.

### Runtime and orchestration
- Local Agent spoofing, stale lease, replayed fencing token and revoked identity are denied.
- GitHub workflow not enabled for dispatch or missing permission is blocked.
- Workflow ref/input allowlists are enforced.
- Hybrid DAG cycle, missing edge, invalid artifact schema and over-limit artifact are rejected.
- Duplicate idempotency key does not create duplicate external side effects.
- Provider 429/5xx, timeout and Retry-After behavior is bounded.
- Cancellation does not report process termination without evidence.
- Worker restart reconciles provider run state before retry.

### Evidence and audit
- Evidence is bound to exact plan digest, plugin version, runtime, job/attempt and source SHA.
- Tampered digest, stale timestamp and wrong run ID fail verification.
- Audit events are append-only or integrity-protected and omit secrets.
- Missing evidence cannot yield SUCCEEDED.
- Checkpoint corruption and stale revisions fail closed.

### UI and accessibility
- Runtime states and errors are textually distinguishable, not color-only.
- Keyboard-only flow covers connect, runtime select, preview, approval and cancel.
- Screen-reader announcements reflect async state.
- Mobile and desktop layouts preserve all critical controls.
- A changed plan invalidates a prior approval.
- Duplicate submit is blocked or safely idempotent.

## 4. Cross-platform acceptance

Local Agent acceptance must be performed on disposable Windows and Linux environments for the declared supported versions. Report each platform separately as PASS, FAIL, SKIPPED or UNKNOWN. Do not use CI simulation as proof of target-host acceptance. Do not alter SSH, Chrome Remote Desktop, firewall, boot or unrelated services on the user's personal machines.

## 5. Release gates

### Gate A — Documentation and design
- All docs linked and reviewed.
- Architecture/source ownership verified.
- Requirements and issue mapping approved.
- No duplicate Core/scheduler/identity/secret store introduced.

### Gate B — Read-only/configuration MVP
- Catalog and runtime discovery work with no external writes.
- Plugin/OpenAPI validation is bounded and quarantines unknown input.
- Preview is deterministic and side-effect-free.
- Audit and tenant authorization are enforced.

### Gate C — Provider connection
- At least one provider integration passes OAuth/security lifecycle acceptance.
- Tokens are encrypted, scoped and revocable.
- No secret leakage in logs, UI or artifacts.

### Gate D — GitHub runtime
- Workflow dispatch/observation uses least privilege.
- Exact workflow/ref/input policy is enforced.
- Webhook signature/replay handling is accepted.
- Repository branch protections remain untouched.

### Gate E — Local runtime
- Device registration, identity, leases and revocation pass.
- Process isolation and cleanup acceptance pass on target hosts.
- No privileged execution by default.
- Explicit owner approval required for any new host-impacting capability.

### Gate F — Hybrid runtime and general availability
- Artifact transfer and provenance pass.
- Cross-runtime cancellation/recovery pass.
- Accessibility, load, incident response and operations runbooks are complete.
- Independent security review is complete.

## 6. Evidence bundle

For each release candidate capture:
- repository, base/head SHA and changed files;
- issue and PR links;
- workflow/run/job identifiers and exact check states;
- test counts and skipped/unknown classification;
- provider sandbox account and permission scope (never token);
- runtime/agent versions and platform;
- plan, artifact and evidence digests;
- review and approval references;
- known limitations and residual risks.

## 7. Definition of done

A feature is done only when its own acceptance gate passes on the exact source revision, its docs and tests match implementation, unresolved security blockers are addressed, and post-merge verification is complete. A green CI result alone is not sufficient for provider, Local Agent, OS isolation or account-authorization acceptance.
