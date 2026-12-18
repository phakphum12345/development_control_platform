# RCEP — Tenant Runner Execution Authority

**Status:** FAIL-CLOSED safety boundary implemented; positive tenant execution remains NOT IMPLEMENTED  
**Parent:** #230  
**Workstream:** #239 Runner enrollment, connection, collaboration and execution authority  
**Related:** #232, #233, #234, #235, #236, #237, #238, #251

## Verified current-main gap

At `main@77019b058d27f44cc849a9e7573b5190f451c675`, `ProxyIdentityVerifier` resolved a canonical `principal_id` and `tenant_id` for OIDC dashboard requests, but the Runner credential verifier returned only the registered `worker_id`. `RunnerRegistry` had no tenant binding. `RunnerScheduler.claim()` filtered by online status, host OS and target capability, then called `JobStore.claim(worker_id, lease, allowed_targets)`. The previous `JobStore.claim()` SQL selected both `owner_kind='tenant'` and `owner_kind='platform'` without checking a tenant-to-worker execution grant.

The only canonical GitHub repository grant action was `jobs.submit`. That grant authorizes a tenant member to enqueue work against a verified repository; it does not authorize an arbitrary platform Runner to read the job payload, run its code, append logs, upload artifacts or complete the job. Job ownership and a worker lease alone are not a tenant execution grant.

## Implemented fail-closed boundary

This work package changes the existing JobStore/Runner path; it does not introduce a second queue, registry or lease system:

- `JobStore.claim()` selects only `owner_kind='platform'` jobs, including when target capabilities are supplied. Tenant-owned jobs remain queued and cannot be leased by the globally registered Runner fleet.
- `JobStore.lease_guard()` rejects tenant-owned jobs. Because `ArtifactStore.store()` uses this guard both before streaming and when publishing, an existing/stale tenant lease cannot publish an artifact.
- Tenant-owned job `heartbeat`, `checkpoint`, `append_log` and `finish` are rejected at the JobStore boundary, even when a test seeds a legacy-looking running row with an otherwise current worker ID, lease expiry and generation.
- Gateway Runner E2E tests prove a registered platform Runner cannot claim a tenant job and that stale tenant lease attempts cannot heartbeat, append logs, upload an artifact or complete the job.

The code intentionally does **not** allow tenant execution yet. OIDC `POST /api/jobs` can continue to accept an explicitly granted `jobs.submit` request and persist it tenant-scoped, but no Runner will claim that tenant job until a separate execution-authority contract exists. The job stays queued rather than silently inheriting platform Runner authority.

## Required positive execution contract — still open

Before enabling tenant-owned Runner execution, #239 must define and implement a distinct tenant-admin-controlled execution grant bound to:

- canonical tenant, tenant membership/version and actor that granted it;
- one enrolled worker identity and worker generation (not a caller-supplied worker ID);
- allowed repository immutable ID/current canonical name, exact source commit SHA and typed target/operation;
- distinct capabilities for claim, read job payload, append logs/checkpoints, publish artifacts and complete/cancel;
- a bounded expiry, revocation epoch/version, replay protection and auditable lifecycle;
- provenance on every job lease/event/artifact tying tenant, job, worker generation, grant version and source SHA together.

Grant reservation/renewal/revocation must have a documented serialization boundary with JobStore claim and every side effect. A stale or revoked grant must block further log/event/checkpoint writes, artifact streaming/publication and completion. An implementation that merely checks a grant once at claim time is insufficient; do not claim cross-store atomicity unless it is implemented and proven.

## Acceptance tests still required

1. Tenant A Runner cannot see, claim or mutate Tenant B jobs, even if both tenants share a registered worker fleet or repository name.
2. No grant, wrong tenant, wrong worker, stale worker generation, wrong repository immutable ID/name, wrong commit SHA, wrong target, expired grant or revoked membership all fail closed with no job/lease/log/artifact side effects.
3. Grant revoke vs claim, heartbeat, log/event append, artifact upload, finish and cancellation races use deterministic barriers and repeatable seeds; no stale generation commits.
4. Artifact metadata and download authorization prove tenant/job/worker-generation provenance; no orphan or cross-tenant artifact is visible.
5. Run exact-head unit, HTTP integration, concurrency, Windows/Linux Runner E2E and post-merge workflows. Host acceptance remains separate from hosted CI.

## Safety boundary

No Runner was enrolled, no Runner token/secret was changed, no production DB migration or grant was applied, no repository code was executed, no Terminal template was enabled, and no cloud/provider resource was provisioned. This change closes an unsafe implicit-authority path; it does not certify tenant execution or complete #239.
