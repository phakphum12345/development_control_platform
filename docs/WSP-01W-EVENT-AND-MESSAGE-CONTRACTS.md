# WSP-01W — Event and Message Contracts

**Status:** DESIGN / IN_PROGRESS — broker, outbox and delivery guarantees require source verification  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Objectives

Define safe asynchronous communication across Gateway, scheduler, workers, artifact/document workflows and external applications. Events are data, not authority: consumers must revalidate current identity, ownership and lease state before side effects.

## 2. Envelope

A versioned event envelope should include:
- event ID and schema version;
- event type and UTC occurrence time;
- producer service identity;
- tenant scope or explicit platform owner-kind;
- aggregate/resource ID and aggregate version;
- correlation and causation IDs;
- actor kind/ID where attributable;
- job ID and lease generation where execution-scoped;
- bounded payload validated against a schema;
- integrity metadata where supported.

Do not include bearer credentials, private keys, full session tokens or unbounded document/project contents.

## 3. Delivery semantics

- State whether each stream is at-most-once, at-least-once or effectively-once through idempotent consumers.
- Do not claim exactly-once delivery without a proven end-to-end transaction model.
- Use a transactional outbox where an event must correspond to a committed state change.
- Consumers deduplicate by event ID and validate aggregate version/order.
- Define retry, dead-letter, poison-message, retention and replay policies.
- Replayed messages must not bypass current membership, policy or lease checks.
- Ordering guarantees must be scoped (per job/resource/tenant) and documented.

## 4. Tenant and worker safety

- Tenant ownership comes from the canonical resource record, not event payload claims.
- Child events inherit scope through a verified aggregate/resource relationship.
- A worker event is accepted only from an authenticated worker and current lease generation.
- Subscriptions, fan-out, filters, replay, metrics and dead-letter inspection are tenant-scoped.
- Platform-wide events require an explicit platform-owned discriminator and privileged subscriber.

## 5. Schema evolution

- Use explicit schema versions and compatibility policy.
- Reject unknown security-critical fields or unsupported versions.
- Additive changes require consumer compatibility tests.
- Breaking changes require version migration and replay strategy.
- Retain fixtures for old/new versions and malformed payloads.

## 6. Acceptance tests

- Forged tenant/actor/worker IDs in payloads do not grant access.
- Duplicate and out-of-order events are handled safely.
- Replay after membership revocation or lease expiry is denied.
- Cross-tenant subscribers cannot inspect event counts, cursors or payloads.
- Outbox and business transaction cannot diverge silently.
- Poison events are quarantined without leaking payloads to unauthorized operators.