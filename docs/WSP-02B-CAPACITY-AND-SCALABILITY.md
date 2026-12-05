# WSP-02B — Capacity and Scalability Controls

**Status:** DESIGN / IN_PROGRESS — no scale-out topology or capacity target is accepted  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Objectives

Prevent resource exhaustion and noisy-neighbor behavior while preserving tenant isolation and predictable local-first operation. Scale-out must not break SQLite consistency, lease ownership, idempotency or audit ordering.

## 2. Capacity dimensions

Measure and bound:
- concurrent requests and per-route rate;
- active/queued jobs and queue age;
- workers by platform/capability;
- CPU, memory, disk, workspace and artifact bytes;
- log/event volume and retention;
- DB connections, lock contention and transaction duration;
- provider calls, token/compute budgets and external API quotas;
- migration duration and backup/restore throughput.

## 3. Tenant fairness

- Define per-tenant quotas and burst policy server-side.
- Apply limits before expensive work or resource allocation.
- Prevent one tenant from exhausting global worker slots or artifact storage.
- Ensure list/search/report endpoints cannot bypass limits or leak aggregate information.
- Use fair scheduling and starvation monitoring where multi-tenant queues exist.
- Quota changes require audit and explicit authority.

## 4. Scale-out prerequisites

Before adding replicas or distributed workers, document:
- shared transactional state and consistency model;
- lease fencing and clock assumptions;
- idempotency and outbox semantics;
- artifact storage consistency and integrity;
- session and revocation propagation;
- migration/backup strategy;
- observability and failure-domain boundaries.

Do not horizontally scale independent ephemeral SQLite stores and assume shared state. A single-instance durable-volume topology or a tested shared database adapter must be an explicit decision.

## 5. Load and resilience tests

Test steady state, bursts, queue saturation, large payloads, slow workers, worker churn, provider outage, DB contention, artifact pressure, noisy tenants and recovery after process restart. Verify quotas do not permit cross-tenant starvation or bypass authorization.

## 6. Acceptance

Publish measured capacity envelope, test environment, bottlenecks, quota policy, scaling decision, failure modes and exact-SHA evidence. No numerical throughput promise without measurements.