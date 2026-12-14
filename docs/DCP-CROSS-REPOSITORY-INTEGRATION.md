# DCP Cross-Repository Integration Governance

**Status:** GOVERNANCE DESIGN / IN_PROGRESS  
**Canonical control-plane repository:** `phakphum12345/development_control_platform`

## 1. System ownership

| Repository / system | Responsibility | Data ownership boundary |
|---|---|---|
| development_control_platform | Shared Control Plane, identity context, policy, job orchestration, runner leases and control-plane audit | DCP principals, tenants/memberships, jobs, runners, leases and DCP artifacts |
| Drive-letter / Research OS | Research application and AI orchestration | Research OS domain data and research artifacts |
| VirtualCloud-ControlCenter | Cloud control client | Its own application settings/workspace; DCP API for control-plane operations |
| phakphum-calendar | Calendar/roster application | Calendar domain records and approvals; DCP does not own shift transactions |
| Apple/macOS worker | Optional execution provider | Job-scoped workspace and artifacts under DCP lease policy |

This table is an ownership decision and integration target; actual adapters and domain API availability must be verified against each repository.

## 2. Integration rules

- Integrate through versioned authenticated APIs, not direct cross-repository database access.
- Each receiving application remains authoritative for its domain data and business rules.
- DCP identity context does not automatically grant domain authorization.
- Map tenant and principal identifiers explicitly; never infer identity from email/display name.
- Use dedicated service identities with audience, scope, expiry and revocation.
- Define event schemas, idempotency, retry, replay and compatibility.
- Preserve independent domain databases even when identity is shared.
- Cross-repository operations require correlation IDs and audit ownership.

## 3. Integration acceptance

For every adapter document caller, receiver, endpoints, identity mapping, tenant mapping, scopes, data classes, schema version, retry rules, outage behavior, audit owner and test fixtures. Verify wrong-tenant, wrong-audience, replay and revoked-service requests fail closed.

## 4. Change governance

Breaking contracts require coordinated versioning and migration plans. A repository cannot unilaterally change another application's data schema or authorization behavior. Record cross-repo PR links and exact SHAs in the integration release evidence.