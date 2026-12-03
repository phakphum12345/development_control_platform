# WSP-01T — Provider Routing and Failover Policy

**Status:** DESIGN / IN_PROGRESS — no provider activation or automatic failover authorized  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Scope

Define how DCP selects execution and AI providers without conflating user preference, platform capability, tenant authorization, cost approval and provider availability. Provider routing is a control-plane policy decision, not permission to provision infrastructure or incur spend.

## 2. Routing inputs

A routing decision may consider:
- authenticated principal and active tenant membership;
- explicit application/tenant capability grant;
- job class and required runtime/OS capabilities;
- provider enrollment and verified health;
- data classification and geographic/processing restrictions;
- user-selected provider preference;
- configured budget and rate limits;
- provider policy version and credential availability.

Client-supplied provider IDs, capability claims, budget state and health are never authoritative.

## 3. Routing rules

1. Resolve eligible providers from server-side registry and policy.
2. Exclude providers that are disabled, unhealthy, unverified, out of budget, unsupported or unauthorized for the data class.
3. Honor an explicit user selection only within the eligible set.
4. If no provider is eligible, return a bounded actionable failure; do not silently choose another provider.
5. Automatic failover remains OFF unless separately designed, authorized and tested.
6. Preserve job identity, tenant ownership, data policy and idempotency across any approved retry/failover.
7. Never send tenant-confidential data to a provider without explicit policy and data-processing approval.

## 4. Cost and infrastructure safety

- Cloud provisioning, VM creation, cloud deployment and paid resource creation remain OFF by default.
- Provider health checks must not create billable resources.
- A routing decision must not provision, scale or enable an adapter.
- Budget enforcement occurs server-side before the provider call and records the policy decision.
- UI state must reflect backend-confirmed provider state; UNKNOWN must not be rendered as ON.

## 5. Failure and retry behavior

Classify failures as transient, permanent, policy-denied, credential-denied, budget-denied, data-policy-denied or unknown. Retry only when the operation is idempotent and the failure class permits it. Never retry a policy denial by switching provider. Record provider, model/runtime version, policy version, attempt and correlation ID without logging credentials or sensitive payloads.

## 6. Acceptance tests

- Disabled or unapproved providers are never invoked.
- User cannot select an ineligible provider or override tenant/data policy.
- Budget denial happens before provider invocation.
- No implicit fallback occurs on timeout, outage, auth failure or model error.
- Cross-tenant routing cannot reuse another tenant's provider grant or credentials.
- Retries preserve idempotency and tenant ownership.
- Provider outage and health UNKNOWN fail closed.

## 7. Evidence boundary

This policy does not authorize cloud provisioning, paid provider calls, automatic fallback or secrets changes. Acceptance requires mocked policy tests, provider-call spies, audit evidence and explicit authorization for any future live provider test.