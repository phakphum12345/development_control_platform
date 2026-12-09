# Virtual RAM Data Model

This is a version-1 desired-configuration contract. It records user intent only; it does not represent detected host state, compatibility, activation, or effective memory policy.

## Top-level fields

| Field | Type | Meaning |
|---|---|---|
| schema_version | integer, fixed at 1 | Contract version |
| config_id | UUID | Stable configuration identity |
| revision | bounded integer | Monotonic config revision |
| preset | enum | Version 1 supports `custom` |
| deployment_surfaces | unique enum array | Optional client surfaces |
| interfaces | unique enum array | UI, CLI, REST and automatic-control interface selection |
| modes | unique enum array | Manual, automatic, scheduled and adaptive mode selection |
| capabilities | unique enum array | Independently selected capability identifiers |
| governance | strict object | Preview, config backup, rollback, audit-log viewing and permission-management UI preferences only |

The `audit_log_view` and `permission_management_ui` flags control optional user-facing features only. They cannot disable mandatory DCP audit recording, authentication, tenant checks or authorization on protected operations. Version 1 intentionally has no free-form metadata field; provenance must be derived from trusted DCP context and must not be caller-supplied.

## State separation

Desired configuration is separate from capability discovery. The following are not interchangeable:
- **Desired** — selected by the user in this document.
- **Detected** — observed by a trusted, read-only platform adapter (future issue).
- **Compatible** — evaluated against detected evidence and platform constraints.
- **Configured** — persisted configuration revision.
- **Active** — an explicitly authorized runtime state (not implemented in this contract).
- **Effective** — verified host state after an approved operation (not implemented).

A selected feature is not enabled. Unknown detection evidence must not be treated as support.

## Memory semantics

- Physical RAM is host physical memory and must not be conflated with disk-backed virtual memory.
- Linux ZRAM is compressed block storage backed by physical RAM; it consumes RAM and may itself be configured as swap.
- Linux disk-backed swap and Windows pagefile are storage-backed paging mechanisms.
- Application memory cache is bounded application-managed cache, not extra physical RAM.
- SSD health and I/O pressure are observations, not authorization to change storage policy.

## Security boundary

The version-1 schema contains no free-form metadata or provenance fields. Identity, tenant, actor and audit provenance are resolved from trusted DCP context, never from user-supplied configuration. Future descriptive metadata requires a separate schema revision and explicit storage, backup, redaction and output-escaping policy.
