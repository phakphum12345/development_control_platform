# WSP-03R2 — Durable Tenant Submission Intent and Recovery

**Status:** implementation candidate; requires exact-head CI, independent review, and an explicitly approved offline schema migration before any live use.  
**Scope:** canonical tenant repository grant DB + tenant JobStore; no Runner execution, Terminal activation, live migration, or GitHub resource mutation.

## Contract

A tenant submission is identified by a tenant-scoped SHA-256 digest of the validated idempotency key and a deterministic UUIDv5 JobStore ID. One durable intent binds that digest to exactly one tenant and one JobStore ID. The initial intent lifetime is 1,800 seconds. Each reservation lease is bounded to at most 900 seconds and, while the intent is open, never extends beyond the intent expiry.

The intent state is one of:

- `open`: reservations may be created or completed while membership and grant checks pass.
- `accepted`: one reservation is the immutable acceptance winner; its reservation ID is retained.
- `expired`: the idempotency key is tombstoned and can never be accepted again. The caller must use a new key for a new submission.

The V3 extension is additive and explicit. Gateway startup must not apply it automatically or create a missing identity database. Apply the migration only through the established offline migration/backup procedure and only after operator approval; this change does not authorize a production migration.

## Submission ordering

1. Resolve immutable repository/installation metadata from trusted server-side GitHub App state.
2. Revalidate the signed OIDC identity, active tenant membership and role.
3. In a single canonical identity DB `BEGIN IMMEDIATE` transaction, create/reuse the submission intent and create a reservation linked to that intent. The digest, intent ID and stable JobStore ID are unique per tenant.
4. Create or locate the tenant JobStore row in `authorization_pending`. It is deliberately non-claimable. Every replay reservation is journaled with actor, issuer/audience, tenant, grant/version, repository/installation, reservation ID and expiry. Replaying the same reservation ID with different provenance fails closed.
5. Complete the reservation in the canonical identity DB. This revalidates membership. The first successful completion atomically sets `accepted`, records `accepted_reservation_id`, and releases/audits all sibling reservations. A late sibling cannot complete.
6. Activate the JobStore row with a conditional `authorization_pending` → `queued` transaction and write `authorization_accepted` using the winner reservation's provenance.
7. Mark the canonical intent as JobStore-reconciled. If the process crashes between steps 5 and 6, the durable accepted intent and reservation journal remain sufficient to recover the same JobStore row after restart.

A denied or expired reservation never makes a job runnable. A failed sibling request cannot cancel or downgrade a job accepted by another replay.

## Bounded, restart-safe reconciliation

The reconciler is deliberately bounded (the Gateway submission path currently requests batches of 25; the API enforces a maximum batch size of 500). It runs before an authorised tenant submission accepts new work, so it is restart-safe and requires no in-memory timer or background daemon. If no later submission occurs, an expired row remains inert and non-claimable until the next authorised submission triggers a batch; this is delayed cleanup, not permission to run the job.

For each due intent, the canonical identity DB commits the fence first:

- If a completed reservation exists, transition to `accepted`, retain the first accepted reservation, and release all still-reserved siblings.
- If no reservation completed and no lease remains active, release expired reservations with durable denial audit and transition to `expired`.
- If a reservation lease is still active, defer that intent; do not terminalize it.

Only after this canonical transaction commits does the JobStore reconciler act:

- `accepted` + `authorization_pending`: require a matching reservation event with the exact intent and accepted reservation IDs, then activate to `queued`.
- `expired` + `authorization_pending`: conditionally transition to `cancelled` and append `authorization_expired`.
- `queued`, `running`, `retry_wait`, `unknown` or terminal jobs are never cancelled or downgraded by expiry cleanup.
- An accepted intent without its JobStore row is a recovery incident. Fail closed and leave the intent unmarked for operator restore/retry; never create a replacement job or claim reconciliation success.
- Mark `job_reconciled_at` only after the corresponding JobStore action has committed. A restart between the two databases simply replays the bounded reconciliation idempotently.

After an intent has expired, reuse of the same tenant-scoped idempotency key returns a conflict and cannot create another reservation. A genuinely new submission needs a new key and receives a new stable job ID.

## Evidence required before acceptance

- Migration tests prove v1 → v2 → v3 and v2 → v3 are additive, preserve existing grants/reservations, reject unknown checksums/schema drift, and do not auto-migrate at Gateway startup.
- Grant-store tests prove one accepted reservation wins, sibling reservations are released/audited, expiry tombstones reject late replay, and restart repeats are idempotent.
- JobStore tests prove accepted recovery only activates the exact accepted reservation, expired recovery cancels only pending rows, missing accepted jobs fail closed, and queued-or-later rows remain untouched.
- Cross-store integration tests exercise real disposable SQLite files and a simulated process restart after canonical acceptance but before JobStore activation; verify the accepted job recovers once.
- Deterministic concurrent completion tests use independent SQLite connections and prove exactly one reservation wins.
- Exact-head CI, #235/#236 adversarial suites, independent security review, and post-merge workflows must pass.

## Operational boundaries

No live DB was migrated by this work. Do not run the V3 migration against a live identity DB, do not provision keys/secrets, do not enroll Runners, do not enable Terminal execution, and do not touch cloud/provider resources. Until the migration and target-host evidence gates are separately approved, the production path remains fail-closed where the extension schema is absent.
