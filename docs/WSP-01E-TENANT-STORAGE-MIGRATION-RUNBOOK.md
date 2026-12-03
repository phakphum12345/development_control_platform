# WSP-01E — Tenant-Scoped Storage Migration Runbook

**Status:** DESIGN / IN_PROGRESS — no live database migration is authorized or accepted  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
**Predecessor:** WSP-01D resource ownership inventory (PR #224; pending dependency chain)

## 1. Scope

Turn the WSP-01D ownership inventory into a repeatable, store-by-store migration process. This runbook applies to RunnerStore, JobStore (jobs/events/logs), ArtifactStore, RunnerRegistry, Scheduler/leases, InfrastructureStore, OIDCSessionStore, DocumentWorkflowStore and Local Project Registry. Actual store paths and schemas must be re-inventoried on the implementation branch before changes.

## 2. Hard safety rules

- Do not open or mutate a live user database during development.
- Use disposable copies and in-memory fixtures first.
- Never infer tenant ownership from email, display name, path, current login or “first user”.
- Never assign unresolved data to a default tenant.
- Quarantine NULL, orphaned, conflicting, duplicate or unprovable ownership.
- Preserve backups and source data; no destructive cleanup as part of migration.
- No multi-account exposure until all stores and route families are enforced.

## 3. Per-store execution order

| Order | Store / resource | Migration requirement | Acceptance |
|---|---|---|---|
| 1 | Principal, tenant, membership | Stable issuer+subject mapping; unique constraints; active/revoked states | Duplicate identity and membership tests |
| 2 | RunnerStore | Explicit tenant or platform owner-kind for tenant-created runner records | Tenant-scoped get/list/update/idempotency |
| 3 | JobStore | Immutable tenant_id on job root; tenant-scoped job methods | Cross-tenant CRUD, retry, cancel, list |
| 4 | Job events/logs | Verified parent-job ownership; optional composite constraints | Child record cannot escape job tenant |
| 5 | ArtifactStore | Job→tenant ownership; lease-bound upload; scoped metadata/open/download | IDOR, tamper, range and stale lease tests |
| 6 | RunnerRegistry | Explicit platform inventory vs tenant-scoped registration model | No implicit global user visibility |
| 7 | Scheduler/leases | Lease inherits tenant from job; fencing generation and expiry | claim/renew/expire/reassign races |
| 8 | InfrastructureStore | Tenant owner or explicit platform-owned discriminator | Tenant-scoped inspect/stop/delete/audit |
| 9 | OIDCSessionStore | Session identifies principal; tenant membership checked separately | Revocation, expiry and tenant switching |
| 10 | Document workflow | Project owner tenant and grant checks | Cross-tenant proposal/grant/read/write denial |
| 11 | Local project registry | Explicit tenant ownership before multi-account exposure | Path and project ID substitution denial |

## 4. Migration ledger

Each migration must record:
- immutable migration ID and version;
- checksum of migration code/configuration;
- source and target schema versions;
- start/completion timestamps and execution identity;
- per-table scanned, migrated, quarantined and rejected row counts;
- checkpoint/cursor and resumability state;
- pre/post integrity summaries;
- backup identifier and restore test reference;
- errors and operator disposition.

A migration ID replay with a different checksum must fail. A completed migration must be idempotent. Partial migration must resume from verified checkpoint or fail closed.

## 5. Backfill algorithm

1. Snapshot source and verify backup.
2. Enumerate records and authoritative owner evidence.
3. Resolve exactly one tenant per tenant-owned root.
4. Write owner assignment using deterministic mapping and uniqueness checks.
5. Quarantine ambiguous/orphan/conflicting records with reason and evidence references.
6. Validate row counts, foreign keys, unique constraints and per-tenant aggregates.
7. Compare source/target digests where meaningful.
8. Run tenant-isolation tests against migrated copy.
9. Obtain migration acceptance before making tenant_id mandatory.
10. Retain rollback/restore evidence and audit trail.

## 6. Rollback and recovery

- Schema changes should be additive and backward-compatible during rollout.
- Do not delete legacy columns or source records until a separately reviewed contract phase.
- Rollback code only when schema compatibility permits; otherwise restore a verified backup or apply a reviewed forward-fix.
- Preserve quarantine decisions and migration ledger.
- On checksum mismatch, missing backup, integrity mismatch or uncertain owner mapping, stop and quarantine.

## 7. Required tests

Test empty store, legacy schema, duplicate identities, NULL ownership, orphan children, conflicting owner evidence, interrupted backfill, replay, checksum mismatch, disk-full/transaction failure, restore, concurrent writes and migration while services are stopped/restarted. Verify no cross-tenant row becomes visible.

## 8. Acceptance boundary

Acceptance requires a disposable copy of every target store, deterministic migration and resume evidence, verified backup/restore, quarantine review, integrity report and exact SHA. This runbook does not authorize migration of production or user databases.