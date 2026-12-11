# WSP-01N — Audit and Security Event Contract

**Status:** DESIGN / IN_PROGRESS — implementation and tamper-resistance not yet accepted  
**Original design baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
**Current reconciliation:** `main@c3da7d84ec448ee23d5e72de0836a40ba06e9a4b` (2026-12-11) — design only; not implementation or security acceptance evidence  

## 1. Objectives

Provide attributable, tenant-aware evidence for security-sensitive decisions and lifecycle changes without turning logs into a secondary data-leak channel. Audit events must support investigation, compliance review, incident response and exact-SHA acceptance reconstruction.

## 2. Event envelope

Every security-relevant event should carry the following typed fields (field names are conceptual until reconciled with the implementation schema):

| Field | Requirement |
|---|---|
| `event_id` | Unique immutable identifier |
| `occurred_at` | UTC timestamp from trusted server clock |
| `event_type` | Versioned, bounded event name |
| `schema_version` | Explicit event schema version |
| `actor_kind` | principal, worker, service, system |
| `actor_id` | Stable internal identifier; never a raw credential |
| `tenant_id` | Canonical tenant for tenant-owned action; explicit platform scope for platform action |
| `resource_kind` | Bounded resource class |
| `resource_id` | Opaque internal resource identifier |
| `action` | Requested operation |
| `decision` | allow, deny, challenge, revoke, expire, quarantine |
| `reason_code` | Stable non-secret policy reason |
| `request_id` | Correlation ID propagated across Gateway and worker |
| `job_id` | Present for job-scoped execution |
| `lease_generation` | Present for worker-authorized action |
| `source` | Component/service that emitted the event |
| `integrity_metadata` | Sequence/hash/signature metadata where supported |

A missing tenant ID must not be interpreted as shared ownership. Platform-owned events require an explicit platform scope or owner-kind discriminator.

## 3. Event families

- Identity: login success/failure, issuer/audience rejection, session issue/refresh/revoke/expiry, account disable.
- Tenant and membership: tenant creation/suspension, membership grant/change/revoke, role/capability change.
- Authorization: allow/deny decisions for sensitive operations, policy version, denial category.
- Resource lifecycle: create/read-sensitive/export/update/delete/cancel/retry for jobs, projects, artifacts and infrastructure.
- Worker trust: enroll, attest, heartbeat, lease claim/renew/expire/reassign/revoke, job completion rejection.
- Migration: start, checkpoint, backfill, quarantine, checksum mismatch, resume, rollback, completion.
- Artifact integrity: upload accepted/rejected, digest mismatch, download authorized/denied, retention/deletion.
- Security operations: secret/key rotation, policy change, incident action, break-glass activation and closure.

## 4. Integrity, access and privacy

- Audit storage must be append-only at the application boundary; mutation/deletion requires a separately authorized retention or privacy workflow.
- Use sequence numbers and hash chaining or signed batches where appropriate; document key custody and verification procedure before claiming tamper evidence.
- Separate operational logs from security audit records.
- Restrict audit queries by tenant and role; global incident access requires explicit break-glass authority and creates its own audit event.
- Never store passwords, access tokens, private keys, raw session cookies, secret values or full authorization headers.
- Minimize personal data and request payloads. Prefer reason codes, opaque IDs and payload digests.
- Redact secrets before logs, traces, artifacts and exception serialization.
- Protect event streams and exports with the same tenant predicates as the originating resource.

## 5. Reliability and delivery semantics

- Emit the audit event in the same transaction as the protected state change where possible; otherwise use a transactional outbox or equivalent recoverable mechanism.
- Define event ordering scope (per resource, job, tenant or global) rather than assuming global ordering.
- Consumers must be idempotent by event ID and tolerate duplicate delivery.
- Preserve correlation IDs through Gateway, scheduler, worker and artifact/document workflows.
- Bound event size, retention and retry; prevent audit backpressure from causing a fail-open security path.
- If a mandatory audit write cannot be committed, deny or roll back the protected high-risk operation according to the documented policy.

## 6. Minimum adversarial tests

1. Tenant B cannot read Tenant A audit events, counts, cursors or exports.
2. A caller cannot forge actor, tenant, decision, source, timestamp or lease generation in a client payload.
3. Secrets and canary credentials never appear in audit payloads, logs, traces or artifacts.
4. A normal tenant administrator cannot alter or delete audit records.
5. Duplicate event delivery is idempotent; sequence gaps and integrity mismatches are detectable.
6. Protected mutation and mandatory audit write cannot diverge silently.
7. Break-glass access is time-bounded, scoped, attributable and itself audited.
8. Retention/deletion preserves legal and security policy without permitting arbitrary evidence erasure.

## 7. Acceptance evidence

Record schema version, storage implementation, transaction/outbox boundary, retention policy, key custody, integrity verification, access-control tests, fault-injection results and exact commit SHA. Until these are implemented and independently verified, this document remains a design specification only.