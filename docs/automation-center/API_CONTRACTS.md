# API Contracts

## 1. Contract principles

- All public DCP endpoints are versioned under `/api/v1` until a reviewed breaking-change policy exists.
- Every request is authenticated and authorized by existing DCP Gateway/session and tenant policy.
- Client-supplied tenant IDs, roles, ownership claims and provider identities are never authoritative.
- Use strict request schemas, bounded payloads, typed responses and explicit unknown-field rejection for authority-bearing objects.
- State-changing requests require idempotency keys and concurrency/revision controls.
- Return correlation IDs and structured errors; never return secret values.
- Long-running work returns a job ID; clients poll or subscribe to job state rather than holding HTTP requests open.

## 2. Proposed resource endpoints

| Method | Path | Purpose | Default |
|---|---|---|---|
| GET | `/api/v1/automation/overview` | Runtime/plugin/job summary | Read |
| GET | `/api/v1/automation/runtimes` | List registered runtimes and capabilities | Read |
| POST | `/api/v1/automation/runtimes/{id}/probe` | Request read-only health/capability probe | Side-effect-free |
| GET | `/api/v1/automation/plugins` | List catalog and installed plugins | Read |
| POST | `/api/v1/automation/plugins/validate` | Validate manifest/OpenAPI document | No install |
| POST | `/api/v1/automation/plugins` | Install reviewed plugin metadata | Approval/policy |
| POST | `/api/v1/automation/plugins/{id}/enable` | Enable an installed plugin | Policy-gated |
| POST | `/api/v1/automation/plugins/{id}/disable` | Disable a plugin | Write |
| GET | `/api/v1/automation/connections` | List caller-authorized connection metadata | Read |
| POST | `/api/v1/automation/connections/{provider}/authorize` | Start provider authorization | Redirect initiation |
| GET | `/api/v1/automation/connections/callback/{provider}` | Complete registered OAuth callback | CSRF/state protected |
| POST | `/api/v1/automation/connections/{id}/test` | Minimal read-only connection test | Provider call |
| DELETE | `/api/v1/automation/connections/{id}` | Revoke/disconnect | Write |
| POST | `/api/v1/automation/plans/preview` | Validate a job/DAG and produce plan | Pure |
| POST | `/api/v1/automation/jobs` | Create and queue an approved job | Write |
| GET | `/api/v1/automation/jobs` | Paginated scoped job list | Read |
| GET | `/api/v1/automation/jobs/{id}` | Job detail/status | Read |
| POST | `/api/v1/automation/jobs/{id}/cancel` | Request cancellation | Write |
| GET | `/api/v1/automation/jobs/{id}/evidence` | Retrieve scoped evidence references | Read |
| GET | `/api/v1/automation/approvals` | List pending approvals | Read |
| POST | `/api/v1/automation/approvals/{id}/decision` | Approve/reject under policy | Independent approval |

These are proposed contracts, not confirmed existing routes. Route ownership and collision checks against current Gateway/Proxy dispatch must precede implementation.

## 3. Job creation request (conceptual)

```json
{
  "schema_version": "1",
  "idempotency_key": "client-generated-unique-value",
  "runtime": "hybrid",
  "plan": {
    "steps": [
      {
        "id": "inspect",
        "runtime": "local",
        "plugin": null,
        "operation": "workspace.inspect",
        "inputs_ref": "input:workspace",
        "outputs": ["inventory"]
      },
      {
        "id": "ci",
        "depends_on": ["inspect"],
        "runtime": "github",
        "plugin": "github.actions",
        "operation": "workflow.dispatch",
        "inputs_ref": "artifact:inventory",
        "outputs": ["workflow_run"]
      }
    ],
    "artifact_edges": [
      {
        "from": "inspect.inventory",
        "to": "ci.input",
        "classification": "internal",
        "transfer_policy": "approved-artifact-store"
      }
    ]
  },
  "approval_reference": null
}
```

This example is illustrative only. The server derives actor and tenant from verified identity and rejects any attempt to supply authority or secret fields. Runtime, plugin and operation identifiers must resolve to allowlisted catalog entries.

## 4. Response and error model

Use RFC 9457 Problem Details or a consistent equivalent. Error fields should include stable `type`, `title`, `status`, safe `detail`, `instance`, `code`, `correlation_id` and optional field violations. Do not include stack traces, provider tokens, raw authorization headers or cross-tenant existence information.

Suggested codes: `AUTH_REQUIRED`, `FORBIDDEN`, `TENANT_SCOPE_INVALID`, `RUNTIME_UNAVAILABLE`, `PLUGIN_QUARANTINED`, `CONNECTION_REVOKED`, `SCOPE_MISSING`, `PLAN_INVALID`, `APPROVAL_REQUIRED`, `REVISION_CONFLICT`, `IDEMPOTENCY_CONFLICT`, `RATE_LIMITED`, `PROVIDER_UNAVAILABLE`, `EVIDENCE_INVALID`.

## 5. Security and concurrency

- Use secure session cookies and CSRF protection for browser state-changing routes.
- OAuth callback uses one-time state and exact registered redirect URIs.
- Enforce authorization at the route and protected-resource transaction boundary.
- Use ETags or explicit revision fields for updates; stale writes return conflict.
- Idempotency records are scoped to principal/tenant and operation.
- Pagination uses opaque cursors bound to the same scope and filter.
- Apply per-user, per-tenant and per-provider rate limits.
- Restrict CORS to configured DCP origins.
- Do not permit caller-defined callback URLs or arbitrary provider base URLs.

## 6. Webhooks

Webhook ingress must:
- validate signature against a provider-specific secret reference;
- verify timestamp/replay window when provider supports it;
- enforce unique delivery ID;
- bind provider installation/account to an existing connection;
- normalize payload into a typed internal event;
- reject oversized, malformed or unsupported events;
- avoid trusting tenant or actor fields supplied by the provider payload.

## 7. API lifecycle

OpenAPI definitions must be generated from implemented routes and tested for parity. Breaking changes require versioning or a reviewed migration. Deprecations must include date, replacement and compatibility tests. No API endpoint should expose a generic `execute arbitrary URL`, `run command` or `proxy with user token` capability.
