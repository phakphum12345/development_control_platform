# WSP-01U — Gateway API Contract Requirements

**Status:** DESIGN / IN_PROGRESS — source route crosswalk and implementation contracts must be reconciled  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Goals

Provide stable, versioned and machine-testable contracts for Gateway and Local Auth Proxy APIs. A valid schema does not replace authentication, tenant authorization, resource ownership or business-rule enforcement.

## 2. Contract requirements

- Version public API surfaces explicitly; document compatibility and deprecation windows.
- Define method, path, request schema, response schema, status codes, error codes, authentication, tenant selector, capability, idempotency and rate limit for every route.
- Reject unknown fields on security-sensitive payloads unless explicitly versioned for forward compatibility.
- Bound request bytes, collection sizes, pagination, execution duration and response sizes.
- Use opaque resource IDs; never expose host paths, internal ports, credentials, lease tokens or secret storage locations.
- Use stable error envelopes with correlation ID and non-disclosing cross-tenant behavior.
- Define pagination as tenant-scoped and bind cursors to tenant, filter, sort and schema version.
- Specify CSRF/origin controls for browser-cookie authenticated mutations.
- Validate content type, encoding and file metadata; treat uploaded content as untrusted.
- Make idempotency and retry semantics explicit for mutating endpoints.

## 3. Route contract inventory

For each method/path record:
- handler and owning module;
- actor kind and authentication mechanism;
- tenant selector source and membership lookup;
- resource class and owner relationship;
- action/capability required;
- side effects and transaction boundary;
- request/response schemas and error mapping;
- rate/size/time limits;
- audit event;
- positive, negative and race tests.

The existing Gateway/Proxy route crosswalk is the starting inventory; refresh it against exact current source before implementation.

## 4. Error and information-disclosure rules

- Cross-tenant object IDs must not reveal existence.
- Validation errors may identify caller-controlled malformed fields but not hidden resource attributes.
- Authentication failure, authorization denial and missing resource should follow a documented consistent contract.
- Never include stack traces, SQL, host paths, internal network topology, secret values or provider credentials in client responses.
- Correlation IDs must not be treated as authentication tokens.

## 5. Compatibility and change management

- Additive changes require schema and consumer compatibility tests.
- Breaking changes require a new version or documented migration plan.
- Maintain generated/API contract fixtures where practical.
- Run compatibility tests against Dashboard, Local Auth Proxy, Gateway, Local Runner and external application adapters.
- Deprecation must include telemetry and removal evidence.

## 6. Acceptance tests

- Every route has a contract record and auth policy mapping.
- Invalid/oversized payloads are rejected before side effects.
- Unknown fields, stale versions, malformed cursors and invalid idempotency reuse are tested.
- Cross-tenant IDs and pagination cannot disclose data.
- CSRF/origin and wrong-audience requests are denied.
- API responses do not expose host paths, internal ports or secrets.
- Contract compatibility is tested on exact PR head.