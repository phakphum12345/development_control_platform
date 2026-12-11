# Security Threat Model

## 1. Security objectives

Protect user accounts, tenant data, provider tokens, local devices, repositories, job integrity, artifacts and audit evidence. Prevent cross-tenant access, privilege escalation, arbitrary code/network execution, unauthorized provider writes and false success reporting.

## 2. Assets

- DCP session and identity assertions;
- tenant membership and resource ownership;
- provider access/refresh tokens and API keys;
- plugin manifests, packages and signing provenance;
- Local Agent identity, lease and workspace;
- GitHub repository/workflow authority;
- job plans, inputs, artifacts, checkpoints and evidence;
- approval records, audit events and policy configuration.

## 3. Trust boundaries

1. Browser/client → DCP Gateway.
2. DCP control plane → job store/queue/audit/credential vault.
3. DCP → Local Agent.
4. DCP → GitHub API/Actions.
5. Plugin worker → external provider.
6. Webhook sender → webhook ingress.
7. Hybrid runtime → artifact store.
8. Plugin publisher/OpenAPI document → plugin validation and registry.

## 4. Threat register

| Threat | Example | Required controls |
|---|---|---|
| Tenant escape | Guess another connection/job ID | Fresh membership, scoped query, parent-child ownership tests |
| Token theft | Token leaks in logs or browser storage | Vault, redaction, short leases, no token return |
| OAuth CSRF/mix-up | Replayed or substituted callback | State, PKCE, exact redirect, issuer validation |
| SSRF | OpenAPI server targets metadata IP | Egress allowlist, DNS/IP/redirect validation |
| Malicious plugin | Plugin exfiltrates secrets | Quarantine, signed packages, sandbox, capability grants |
| Supply-chain compromise | Dependency/package tampering | Pinned versions, SBOM, signature/provenance, review |
| Agent takeover | Stolen Local Agent credential | Device-bound identity, revocation, short lease, fencing |
| Arbitrary execution | User supplies shell or URL | Typed allowlisted operations, OS isolation, no generic command API |
| Webhook replay | Repeated delivery triggers duplicate job | Signature, timestamp, delivery ID and idempotency |
| Confused deputy | DCP uses broad app token for user request | Explicit connection selection, per-operation scopes |
| Cross-runtime data leak | Sensitive artifact copied to GitHub | Classification, transfer policy, digest and approval |
| Approval bypass | Plan changes after approval | Approval binds immutable plan digest |
| Race condition | Revoked connection used by in-flight job | Transactional status check, lease fencing, revocation tests |
| False success | Worker reports done without evidence | Server-side evidence verification |
| Denial of service | Retry storm or huge API response | Quotas, bounded payloads, timeouts, backoff |

## 5. Mandatory security invariants

- No secret is stored in source, issue text, PR diff, browser local storage, job artifacts or logs.
- No user-supplied tenant/role/owner claim is authoritative.
- Every resource access is tenant-scoped at the storage boundary.
- Every external operation is tied to a provider connection, plugin version, declared capability and fresh authorization.
- Every job step has an explicit runtime and bounded lease.
- Unknown plugin, URL, scope, runtime or capability evidence fails closed.
- No arbitrary URL fetch, shell, SQL, PowerShell or browser-session proxy endpoint.
- A revoked connection cannot authorize new work.
- A stale approval cannot authorize a changed plan.
- Cancellation is not reported as process termination without cleanup evidence.
- The Automation Center cannot alter repository branch protection or bypass PR review/checks.
- VRAM host apply remains excluded unless a separate VRAM work package and explicit approval authorize it.

## 6. OAuth and API credential controls

Follow current OAuth security best practice. Prefer authorization-code flow with PKCE, exact redirect URIs, state validation, issuer validation and least-privilege scopes. Do not use password grant or implicit grant. API keys are an exception, not a default. Rotate and revoke credentials, and preserve non-secret audit history.

## 7. Local Agent controls

- Outbound-only authenticated control channel.
- Device identity and tenant owner scope.
- Short-lived leases with fencing.
- Explicit filesystem/workspace and operation allowlists.
- Resource limits, isolation and process-tree cleanup evidence.
- No automatic privilege elevation.
- No exposure of SSH/CRD or unrelated host services.
- Agent revocation and quarantine on integrity/health failures.

## 8. Plugin/network controls

- Plugins execute outside the Gateway process.
- Strict egress policy, TLS validation and redirect revalidation.
- Block private, loopback, link-local, metadata and reserved IP ranges by default.
- Limit request/response sizes, concurrency and execution time.
- Parse OpenAPI with bounded depth and no uncontrolled remote references.
- Verify webhook signature and replay protection.
- Treat provider responses and manifests as untrusted data, never as instructions to the DCP agent.

## 9. Audit and incident response

Record actor, tenant, plugin, connection reference, operation, resource scope, decision, plan digest, approval, runtime, lease, result and timestamp. Do not record secret values or full sensitive payloads.

Incident actions include disabling a plugin, revoking a connection, quarantining an agent, stopping new dispatch, invalidating leases, preserving evidence and notifying affected owners. Emergency stop must not erase audit history.

## 10. Security review gates

Before enabling any write-capable plugin or Local execution:
- threat model reviewed;
- permission matrix approved;
- negative tenant tests pass;
- credential storage and revocation tests pass;
- SSRF/network tests pass;
- sandbox/isolation acceptance passes;
- supply-chain provenance is available;
- audit/evidence integrity passes;
- independent review is complete.
