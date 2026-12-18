# WSP-01Z — Disaster Recovery and Restore

**Status:** DESIGN / IN_PROGRESS — no RPO/RTO or restore success is claimed  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Scope

Cover DCP control-plane state, identity and membership records, job metadata, runner registry, audit events, artifacts, document workflow state, configuration and required key material. Application-domain data remains owned and recovered by its domain application.

## 2. Recovery objectives

Each service owner must define and approve:
- Recovery Time Objective (RTO);
- Recovery Point Objective (RPO);
- maximum acceptable data loss;
- service dependencies and recovery order;
- backup frequency, retention, encryption and custody;
- restore authority and incident escalation.

Do not invent numerical targets until workload and operational requirements are measured.

## 3. Backup requirements

- Inventory databases, filesystem objects, metadata, indexes, queues, configuration and key dependencies.
- Use consistent snapshots or application-aware backup for transactional stores.
- Encrypt backups and restrict access independently from production credentials.
- Verify checksums and backup completeness.
- Separate backup credentials from runtime credentials.
- Retain restore manifests with schema version, exact source SHA and timestamps.
- Protect backups from tenant-crossing access and accidental deletion.

## 4. Restore sequence

1. Declare incident and freeze unsafe writes if required.
2. Verify backup identity, integrity and custody.
3. Restore into an isolated environment first.
4. Apply schema compatibility and migration ledger checks.
5. Reconcile tenant ownership, quarantines, membership revocations, session expiry and lease state.
6. Revoke stale worker/session credentials and prevent expired leases from resuming.
7. Verify artifact digests and provenance references.
8. Run authorization, cross-tenant and integrity smoke tests.
9. Obtain owner approval before reopening traffic.
10. Record actual recovery time, data point and deviations.

## 5. Recovery hazards

- Restoring a database without matching artifact objects.
- Reintroducing revoked memberships or sessions.
- Resurrecting expired worker leases or idempotency records.
- Losing migration checksums or quarantine decisions.
- Restoring secrets without the corresponding key version.
- Restoring one service while dependent services remain at incompatible versions.

## 6. Acceptance drills

Run scheduled restore drills on isolated target-equivalent environments. Verify database and artifact consistency, cross-tenant isolation, revocation state, audit continuity, migration resume and application-domain ownership. Publish measured RTO/RPO only after repeated evidence.

The single-database SQLite backup primitive has integrity/FK checks, a SHA-256 manifest and a temporary restore rehearsal. A verified restore operation now checks the manifest size/digest and SQLite metadata before restoring into private same-directory staging, verifying the restored database, and atomically publishing to a new destination without overwrite. Synthetic tests cover interrupted/corrupt backup, failed rehearsal, restore-to-new-location, destination overwrite refusal, digest mismatch and interrupted restore cleanup. The manifest hash is not a signature. This remains local single-database evidence only; it does not prove encrypted backup/key custody, multi-store recovery-point consistency, target-equivalent restoration, artifact/object-store reconciliation, measured RTO/RPO or a production recovery drill.