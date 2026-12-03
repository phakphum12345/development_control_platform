# WSP-01V — Service-to-Service Trust

**Status:** DESIGN / IN_PROGRESS — no cross-repository service trust acceptance claimed  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Purpose

Define authenticated, authorized and auditable calls between DCP and domain applications. DCP is the shared Control Plane; it must not become a backdoor into another application's domain database.

## 2. Service identity

Each service identity must have:
- immutable service principal ID and owning application/team;
- explicit issuer, audience, scopes and permitted API versions;
- credential type, storage owner, expiry and rotation policy;
- allowed network/service endpoints where applicable;
- revocation and incident response path;
- audit correlation and key ID metadata.

Service identities are distinct from human users and workers. No ambient trust based on network location, repository name or shared secret is permitted.

## 3. Trust contract

- Authenticate each call and validate issuer, audience, signature, expiry, scope and revocation.
- Authorize the requested resource/action and tenant scope at the receiving service.
- Propagate user delegation only with an explicit, verifiable actor/tenant context; never accept arbitrary forwarded identity headers.
- Bind service tokens to one audience and short lifetime.
- Use replay protection/idempotency for callbacks and event delivery.
- Apply least-privilege timeouts, payload limits, network policy and rate limits.
- Keep application-domain data under the domain service's own database and authorization rules.

## 4. Cross-repository boundaries

DCP may provide identity context, policy decisions, job orchestration, runner leases and artifact references through versioned APIs. Research OS, Virtual Cloud Control Center and Calendar retain ownership of their own application-domain data. A DCP service token must not imply direct SQL access to those databases.

Each integration must identify:
- caller and receiver;
- data owner and data classification;
- authentication and authorization protocol;
- tenant mapping and membership source;
- schema/version and compatibility;
- retry, idempotency and replay rules;
- audit and incident ownership;
- outage and revocation behavior.

## 5. Acceptance tests

- Wrong issuer/audience/scope and expired/revoked service tokens are denied.
- Caller cannot forge user, tenant, role or actor claims.
- A service cannot access an unregistered application or database.
- Replayed callbacks and duplicate events are idempotent.
- Revocation blocks subsequent requests within the documented bound.
- Domain data access remains through the owning application's API.
- Cross-tenant service requests are denied at the receiving service.