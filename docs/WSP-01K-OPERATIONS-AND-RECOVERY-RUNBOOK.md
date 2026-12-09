# WSP-01K — Tenant Security Operations and Recovery Runbook

**Status:** RUNBOOK DESIGN / IN_PROGRESS — no operational drill or production recovery is claimed  
**Baseline:** `main@a9407522c8ad9a92411868d9c431d93a94bf1e0e`

## 1. Operating principles

- Fail closed on unknown identity, membership, ownership, lease, audit or storage state.
- Preserve user data and evidence; never use broad cleanup as incident response.
- Separate tenant suspension, membership revocation, worker revocation and tenant deletion.
- Keep cloud provisioning, paid provider activity and deployment disabled unless separately approved.
- Do not re-enable multi-tenant traffic until integrity and authorization checks pass.

## 2. Routine health checks

Operators should inspect:
- identity resolver and session revocation health;
- unique DCP_OIDC_ENVIRONMENT_ID per deployment and session-store namespace consistency;
- membership store availability and consistency;
- migration ledger, checksum and quarantine queue;
- unscoped repository access findings;
- job/lease expiry, stale worker and retry backlog;
- artifact digest failures and orphan metadata;
- audit event continuity and integrity verification;
- tenant quota, queue fairness and storage pressure;
- backup age, checksum and restore drill status.

Every health result must distinguish PASS, FAIL, UNKNOWN and SKIPPED. Missing telemetry is UNKNOWN.

## 3. Containment actions

| Incident | First safe action | Do not do |
|---|---|---|
| Suspected cross-tenant leak | Disable affected route/operation or tenant access; preserve audit and request IDs | Do not delete evidence or globally reset data |
| Compromised principal | Revoke session/credential and active grants; assess affected resources | Do not transfer ownership automatically |
| Compromised worker | Revoke worker credential and fence active lease generations | Do not trust late completion or artifact upload |
| Artifact tampering | Quarantine artifact and dependent release; verify digest/provenance | Do not overwrite original evidence |
| Migration checksum mismatch | Stop migration and quarantine affected batch | Do not retry with modified checksum |
| Audit integrity failure | Restrict privileged operations and preserve raw evidence | Do not silently repair or truncate audit history |
| Backup/restore uncertainty | Keep service restricted and verify backup in isolation | Do not restore over the only source copy |

## 4. Migration operations

1. Verify target environment and approved maintenance window.
2. Capture and verify backup.
3. Verify migration ID/checksum and source schema version.
4. Run dry-run/reconciliation on disposable copy.
5. Apply resumable batch and record checkpoint/counts.
6. Inspect quarantine and conflicts.
7. Run integrity and two-tenant tests.
8. Obtain approval before enforcement/traffic switch.
9. Preserve rollback evidence and operator log.

## 5. Restore operations

Restore into isolation first. Reapply current membership revocations, session expiry, worker revocations, lease fencing, tenant ownership, quarantine and retention state before access. Verify DCP_OIDC_ENVIRONMENT_ID is unique to the restored environment; never restore a session database into a different environment namespace without explicit reauthentication. Verify artifact objects against metadata and digests. Reopen only after security smoke tests and explicit acceptance.

## 6. Incident evidence

Capture exact code/config SHA, PR/run IDs, request/correlation IDs, event IDs, tenant/resource references, timeline, containment action, backup ID and integrity results. Redact credentials and restrict evidence access.

## 7. Drill checklist

- [ ] Membership revocation during active session
- [ ] Worker credential compromise and lease fencing
- [ ] Cross-tenant artifact access attempt
- [ ] Migration interruption and resume
- [ ] Checksum mismatch and quarantine
- [ ] Backup restore with revoked membership/session
- [ ] Audit sequence/integrity gap
- [ ] Provider outage with no automatic fallback

Record actual duration, data loss, recovery deviations, owners and corrective actions. This runbook becomes operational only after a supervised drill is completed.