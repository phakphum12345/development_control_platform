# WSP-01Q — Worker Trust and Execution Isolation

**Status:** DESIGN / IN_PROGRESS — platform-specific isolation and target-host acceptance remain separate gates  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Worker trust model

A worker is an execution principal, not a tenant owner and not a general-purpose API user. A worker receives narrowly scoped authority for one job only after authenticated enrollment and a valid scheduler lease. Worker registration, health or capability advertisement alone does not authorize access to tenant data.

## 2. Trust states

| State | Meaning | Allowed behavior |
|---|---|---|
| UNENROLLED | No trusted enrollment | No job or tenant data access |
| PENDING | Enrollment requested, not accepted | Attestation/enrollment handshake only |
| ENROLLED_DISABLED | Identity known, execution disabled | Health/administrative status only |
| READY | Policy and capability checks passed | May request eligible work through scheduler |
| LEASED | Holds one current job lease | Only the bound job operations and evidence |
| DRAINING | No new jobs; current lease follows shutdown policy | Finish or safely relinquish current job |
| REVOKED | Credential or enrollment revoked | No execution; active leases invalidated |
| QUARANTINED | Trust/integrity/health concern | No execution until reviewed |

Unknown, offline, stale or unverifiable state must not be treated as READY.

## 3. Enrollment and attestation

- Bind worker identity to a stable server-generated worker ID and approved credential.
- Verify platform, version, capabilities and policy claims; treat self-reported capabilities as untrusted until probed.
- Scope credentials to the worker identity and revoke them independently of user sessions.
- Record enrollment authority, timestamp, software identity, capability evidence and revocation state.
- Do not permit workers to choose their tenant, assign themselves privileged roles or register arbitrary capabilities.
- Re-enrollment must rotate credentials and must not resurrect revoked leases.

## 4. Execution isolation

- Source archives, scripts, package manifests, documents and plugins remain inert until the relevant trust and approval gates pass.
- Use fixed executable/argv, bounded environment, working directory, CPU/memory/disk/output/time limits and explicit network policy.
- Separate job workspace and scratch space; prevent symlink/path traversal and host-profile access.
- Process-tree cancellation must include descendants; cleanup failure is a failed job outcome.
- Platform claims must be specific: Linux bubblewrap, Windows PSEC/AppContainer, macOS sandboxing and container boundaries are not interchangeable.
- A policy probe or command builder is not a sandbox. CI on a hosted runner is not evidence that the user's target host enforces isolation.
- Until verified OS-level isolation exists for a platform, execution must remain disabled or restricted to the separately approved trusted-code path.
- Preserve the existing rule that Terminal Templates remain disabled until OS isolation acceptance.

## 5. Worker data access

A worker may access only:
- the job payload necessary for its assigned job;
- the job workspace and scratch projection;
- the job's bounded logs/events;
- artifacts authorized by the same active lease.

Every worker operation must validate worker identity, job ID, tenant owner, lease token or equivalent secret, lease generation/fencing token and expiry. A worker cannot list tenants, jobs, artifacts or infrastructure globally. Worker credentials must not become reusable tenant bearer tokens.

## 6. Revocation and shutdown

- Revoking a worker invalidates credentials and active lease generations.
- Scheduler must stop assigning new work to DRAINING or REVOKED workers.
- Lease loss, expiry, reassignment, host restart and heartbeat timeout must prevent stale completion or artifact upload.
- On interruption, preserve checkpoints and evidence; reconcile workspaces conservatively.
- Do not delete uncertain or user-owned data as part of cleanup.

## 7. Acceptance tests

- Unenrolled, disabled, revoked, quarantined and stale workers cannot claim jobs.
- Worker cannot claim a job for a tenant selected by the worker.
- Wrong-job, wrong-tenant, expired and stale-generation leases are rejected.
- Late logs, completion and artifact upload after expiry/reassignment are denied.
- Hostile job cannot read another workspace, host profile or secret canary.
- Timeout/cancel terminates descendants and verifies cleanup.
- Real target-host acceptance is captured separately for each supported OS.

## 8. Evidence boundary

Record worker identity model, enrollment protocol, credential storage, capability attestation, lease fencing, platform launcher, host acceptance results and exact SHA. No platform is considered isolated based only on this design or synthetic tests.