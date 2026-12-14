# WSP-01P — Data Classification, Retention and Deletion

**Status:** DESIGN / IN_PROGRESS — retention implementation and deletion acceptance not yet verified  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Principles

- Collect and retain only data needed for an explicit product, security or operational purpose.
- Apply tenant ownership and authorization to primary data, replicas, caches, indexes, logs, events, exports and backups.
- Treat deletion as a controlled lifecycle with legal, security and recovery constraints, not an untracked file removal.
- Never let missing tenant ownership imply public, shared or platform-wide visibility.
- Do not expose sensitive content through metrics, traces, error messages or support tooling.

## 2. Proposed classification

| Class | Examples | Default handling |
|---|---|---|
| Public | Published docs and public metadata | Public only when explicitly designated |
| Internal | Operational configuration, non-secret topology | Authenticated staff/system access; avoid public endpoints |
| Tenant-confidential | Projects, jobs, logs, events, artifacts, documents, workspace metadata | Tenant-scoped access; no cross-tenant inference |
| Sensitive | Identity claims, personal data, membership, audit records, security findings | Least privilege, minimized fields, explicit retention |
| Secret | Passwords, bearer tokens, private keys, provider credentials | Secret store only; never log or artifact |

Classification attaches to data objects and derived copies. A less restrictive classification cannot be inferred from a child record or export.

## 3. Data inventory requirements

For each data class and store, document:
- canonical owner and tenant relationship;
- purpose and source;
- data fields and sensitivity;
- storage locations including SQLite, filesystem, cache, queue, logs, traces and backups;
- authorized readers/writers and service identities;
- retention trigger and period;
- deletion, legal hold and backup expiry behavior;
- encryption and integrity controls;
- recovery and evidence requirements.

## 4. Retention lifecycle

1. Define retention by data class and purpose; do not invent one global duration for all records.
2. Record creation, last-use, expiry and legal-hold metadata where required.
3. Expire ephemeral credentials, preview sessions, temporary workspaces and job-scoped capabilities at their defined lifecycle boundary.
4. Retain security/audit evidence only for the approved period and restrict access.
5. Delete tenant data through an authenticated, tenant-scoped workflow with idempotent checkpoints.
6. Ensure derived data, search indexes, caches, exports and object storage are included.
7. Track backup expiry separately; document when deleted data ages out of backups.
8. Preserve only the minimum tombstone/audit metadata needed to prove deletion and prevent resurrection.

## 5. Deletion and tenant lifecycle

- Tenant suspension blocks new access and execution; it does not silently delete data.
- Membership revocation removes the principal's access but does not transfer resource ownership.
- Tenant deletion requires explicit authority, dependency inventory, legal-hold check, backup plan and a recoverable deletion manifest.
- Shared/platform-owned resources require an explicit owner-kind and separate lifecycle policy.
- Orphaned or ambiguous legacy records are quarantined for owner review; never auto-assign or auto-delete.
- Restore operations must reapply tenant ownership, revocations and retention state before access is re-enabled.

## 6. Required adversarial tests

- Cross-tenant access to backups, exports, search, caches, logs and metrics is denied.
- Revoked membership cannot retrieve retained data through old cursors, URLs or download handles.
- Tenant suspension blocks job scheduling and artifact/document access.
- Deletion retries are idempotent and do not delete another tenant's records.
- Restore does not resurrect revoked sessions, expired leases or deleted membership.
- Quarantine records remain inaccessible to ordinary tenant users.
- Retention expiry does not erase evidence under an active approved hold.

## 7. Acceptance

Publish a data inventory, classification map, retention schedule, deletion state machine, backup-expiry policy, restore tests and exact-SHA evidence. This document is a policy proposal, not a claim that current stores implement all controls.