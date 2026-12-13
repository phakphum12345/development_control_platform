# Plugin Framework and External Website Integrations

## 1. Purpose and principles

Plugins connect DCP to provider APIs. A plugin is a constrained, versioned adapter, not arbitrary trusted code. External website integration must use documented provider APIs or approved webhook interfaces. Do not automate credential entry, scrape private pages, reuse browser cookies, bypass CAPTCHA/MFA, or evade provider rate limits.

## 2. Plugin lifecycle

`DISCOVERED → VALIDATING → QUARANTINED → REVIEWED → INSTALLED → CONFIGURED → ENABLED`

Other transitions: `DISABLED`, `UPDATE_PENDING`, `REVOKED`, `UNINSTALLED`. A manifest validation success does not imply publisher trust or permission to enable the plugin.

## 3. Manifest requirements

Every plugin manifest must declare:
- immutable plugin ID, display name, publisher identity and support contact;
- semantic version, API compatibility range and release provenance;
- provider domains, API base URLs and callback/webhook domains;
- authentication methods and exact requested OAuth scopes;
- operation IDs, HTTP methods, paths and capability IDs;
- data read/write/delete categories, sensitivity and retention;
- rate limits, pagination, timeout, retry and idempotency behavior;
- webhook event types and signature verification method;
- required runtime and network egress destinations;
- configuration schema, secret references and health-check contract;
- permissions requiring user or administrator approval;
- SBOM, signature, checksum and vulnerability status where available.

Reject unknown authority fields and unsafe defaults. Manifest schema must be versioned and strict.

## 4. Adapter interface

A provider adapter exposes typed operations:
- `validate_manifest`
- `validate_configuration`
- `test_connection` (read-only, minimal)
- `list_capabilities`
- `execute_operation` (allowlisted operation only)
- `normalize_error`
- `verify_webhook`
- `health`
- `revoke_or_disconnect`

No adapter receives unrestricted access to all connections or all tenant data. The host passes a scoped connection reference and short-lived capability grant.

## 5. OpenAPI import

OpenAPI 3.x documents may be imported to accelerate custom API integrations. Import is a specification workflow, not an execution shortcut.

Validation rules:
- bound document size, nesting, operation count and reference depth;
- reject remote `$ref` retrieval by default; support local references only unless separately allowlisted;
- reject or quarantine unknown `servers`, redirects, unsafe schemes and private/link-local IP destinations;
- require HTTPS except explicit local-development test mode;
- inspect every operation's method, path, request/response schema and auth declaration;
- classify operations as READ, WRITE, DELETE, ADMIN or UNKNOWN;
- disable WRITE/DELETE/ADMIN operations until reviewed and explicitly granted;
- generate typed clients from a pinned, reviewed specification version;
- pin schema digest and record provenance;
- never execute vendor-provided examples, callbacks, scripts or extensions.

OpenAPI `securitySchemes` describe authentication requirements but do not themselves grant a user authorization.

## 6. Execution isolation

Plugin code must not execute inside the Gateway request process. Prefer reviewed built-in adapters or an isolated worker with:
- no host filesystem by default;
- no access to DCP database files;
- explicit network egress allowlist;
- bounded CPU, memory, wall-clock and response size;
- read-only root filesystem where feasible;
- per-job credentials injected only for the operation lifetime;
- secret redaction and structured output validation;
- pinned dependencies and signed artifacts.

## 7. Network safety

All provider URLs are untrusted input, including redirects and DNS answers. Enforce:
- HTTPS and certificate validation;
- host allowlist tied to the approved plugin;
- deny loopback, link-local, private, multicast, metadata-service and reserved IP ranges unless a separately authorized local connector is in use;
- DNS resolution checks at connection time and redirect revalidation;
- no arbitrary proxy override;
- request/response size and timeout limits;
- no user-controlled URL passed directly to a privileged fetcher.

## 8. Webhooks and events

Webhook endpoints verify provider signatures over the exact raw request body, validate timestamps where supported, enforce delivery-ID idempotency and reject replay. Store minimal event metadata; do not trust event payload identity or tenant fields without resolving them through the connection and resource ownership model.

## 9. Plugin governance

- Catalog entry shows publisher, version, trust status, permissions, data access, update time and known advisories.
- Updates are pinned and reviewed; no silent auto-update of privileged plugins.
- Revocation disables new operations immediately and expires active grants.
- Uninstall preserves required audit history but removes connection secrets according to retention policy.
- Custom plugins begin in QUARANTINED state and require explicit owner review.
