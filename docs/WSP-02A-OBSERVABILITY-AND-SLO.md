# WSP-02A — Observability and SLO Framework

**Status:** DESIGN / IN_PROGRESS — no operational SLO is declared as achieved  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Objectives

Make service health, security decisions, job execution and recovery observable without leaking tenant data. Metrics, logs and traces are separate data surfaces and must obey ownership and classification rules.

## 2. Signals

- **Metrics:** availability, request latency, error rate, queue age, job duration, lease expiry, worker readiness, artifact failures, migration progress, DB contention, quota use and provider health.
- **Logs:** structured, bounded, redacted events with correlation IDs and explicit tenant/resource scope where authorized.
- **Traces:** propagation across Gateway, scheduler, worker and artifact/document services; redact payloads and credentials.
- **Audit:** security-sensitive decisions and lifecycle events under WSP-01N, not replaced by ordinary application logs.

## 3. SLI candidates

For each service, define measurable SLIs such as successful authorized requests, p95/p99 latency, job completion within class-specific bounds, lease renewal success, artifact integrity success, migration completion and restore success. Exclude client-caused validation errors from availability only under a documented rule. Do not mask authorization denials or data-integrity failures.

## 4. SLO governance

- Set targets only after measuring workload and user expectations.
- Define measurement window, eligible traffic, exclusions and error-budget policy.
- Separate control-plane availability from provider availability and target-runner acceptance.
- Track tenant fairness and noisy-neighbor effects.
- Alert on security invariants (cross-tenant access, stale lease acceptance, audit loss) independently of availability SLOs.

## 5. Privacy and access

- Metrics labels must not contain raw tokens, emails, document contents or unbounded user identifiers.
- Tenant-scoped dashboards and logs require the same membership checks as source resources.
- Global operational access requires explicit platform authority and audit.
- Sampling must not discard mandatory security audit events.
- Retention and deletion must follow WSP-01P.

## 6. Acceptance

Publish signal inventory, dashboards/alerts, SLI definitions, SLO owner, measurement windows, alert tests, redaction tests, tenant access tests and incident runbooks. No SLO is accepted without measured production-like evidence.