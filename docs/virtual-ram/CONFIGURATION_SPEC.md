# VRAM Configuration Contract Specification

**Version:** 0.1.0-draft | **Schema target:** `schemas/virtual-ram-config-v1.schema.json` (planned, not yet created)

## 1. Contract rules

- JSON-compatible, versioned and strictly validated.
- Stable capability identifiers; clients must not invent unknown IDs.
- Explicit desired state separate from detected/compatible/configured/active/effective state.
- Version 1 has no free-form metadata or caller-supplied provenance fields. Credentials, private keys, passwords, tokens, shell commands and executable paths are prohibited from the contract.
- No arbitrary filesystem paths as structured fields in the MVP.
- Schema migration is explicit and lossless where possible; unknown future versions fail closed.
- Every update carries an expected revision and yields a new immutable revision/digest.
- Metadata strings are untrusted display-only text, never authority or executable input; consumers must escape them for the output context and apply explicit logging/forwarding rules.

## 2. Proposed top-level model

| Field | Type | Rule |
|---|---|---|
| schemaVersion | integer | Required; initial value 1 |
| configId | UUID | Stable configuration identity |
| revision | integer | Monotonically increasing |
| presetId | enum/string | Built-in or user-owned named preset |
| platformTarget | enum | windows, linux, or portable |
| capabilities | object/map | Stable capability IDs and desired settings |
| modes | object | manual, automatic, scheduled, adaptive selections |
| interfaces | object | graphical, cli, rest, automatic-control selections |
| deployments | object | standalone, research-os, dcp-panel, universal-core selections |
| governance | object | preview, backup, rollback, audit, permission preferences |
| policy | object | Bounded, declarative, non-executable preferences |
| createdAt/updatedAt | timestamp | UTC |
| provenance | server-derived context | Actor/device/source are resolved from trusted DCP identity and evidence; never accepted from caller config |

Exact field names and constraints are subject to schema review and current DCP conventions. Descriptive metadata, if later required, needs a new schema revision plus explicit redaction, storage, backup, restore and output-escaping policy.

## 3. Capability state

Each capability record contains:
- `id`: stable identifier;
- `desired`: user intent (enabled/disabled);
- `detected`: true/false/unknown;
- `compatibility`: compatible/unsupported/unknown/blocked;
- `configured`: configured/not-configured;
- `active`: active/inactive/unknown;
- `effective`: effective/ineffective/unknown;
- `evidenceRef`: opaque reference to validated probe evidence;
- `reasonCodes`: machine-readable blockers and explanation.

Do not store mutable runtime telemetry as authoritative configuration.

## 4. Presets

- Custom: preserve every individually selected capability and option.
- Balanced/Performance/Low-resource/Safe: future convenience profiles only; they are defaults, not hard-coded policy authorities.
- Preset application is a proposed config diff; user reviews and confirms config persistence.
- Unknown or unsupported options remain visible with explicit state; they are not silently removed.
- A preset cannot enable host mutation.

## 5. Validation

Reject:
- unknown schema versions or unknown fields;
- duplicate capability IDs;
- invalid enums, negative sizes, overflow and unreasonable sampling intervals;
- mutually incompatible mode combinations;
- privilege, command, script, shell, credential or arbitrary path fields;
- a claimed compatible/active state without trusted evidence;
- stale revision or unrecognized preset ownership;
- config larger than the configured bounded payload size.

## 6. Persistence and recovery

- Use the DCP-approved configuration store after #299 confirms authoritative storage and transaction boundaries.
- Atomic commit or temp-write/replace semantics appropriate to the selected store.
- Optimistic concurrency: update requires `expectedRevision`.
- Bounded revision history; retention policy documented and tested.
- Backup envelope includes schema version, revision, content digest, created timestamp and provenance.
- Restore validates signature/integrity where supported, schema, tenant/device scope and policy before commit.
- Rollback creates a new revision containing prior valid values; it does not rewrite history.
- Config backup/restore is isolated from DCP production DB backup and never captures OS memory state.

## 7. Preview contract

Preview is pure and deterministic for identical input, evidence and policy version. Output contains:
- previewId and expiry;
- input revision and config digest;
- platform/evidence digest and freshness;
- normalized proposed config diff;
- typed recommendations and blockers;
- risk classification;
- required approvals (none for configuration-only save; host operation is out of scope);
- explanation and policy version.

Preview must not include executable shell commands, arbitrary file paths, elevation requests or side-effecting instructions.

## 8. Audit events

Minimum fields: event ID, timestamp, actor/principal, tenant/device scope, action, config ID/revision, before/after digest, decision, reason codes, policy version and evidence digest. Exclude secret values and unnecessary process arguments. Actor, tenant, device and source provenance are derived from trusted DCP context, never copied from user-supplied configuration.

## 9. Open decisions

Finalize exact JSON Schema, identifier naming, limits, encryption-at-rest expectations, retention, store integration, migration semantics and audit event schema after source inventory #299. This draft is not a substitute for schema tests.
