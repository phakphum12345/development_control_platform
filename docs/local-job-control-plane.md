# Local Job Control Plane — milestones 1–2

The local-first job API adds a durable SQLite queue, authenticated HTTP lifecycle endpoints, and per-job workspace isolation. It does not execute repository code, launch build commands, create VMs, or enable cloud provisioning.

## Dashboard API

Dashboard routes use the existing trusted-proxy HMAC session. Reads require an owner/operator session. Mutations require same-origin plus CSRF validation. Job cancellation is owner-only.

- `POST /api/jobs` — create with `Idempotency-Key`; payload allows only `repository`, immutable lowercase `commit_sha`, and `target` in the Flutter target allowlist plus `build_static_web`, `build_vite`, and `test_static_web` where the source type and Runner capability policy permit them.
- `GET /api/jobs?limit=50` — list recent jobs.
- `GET /api/jobs/{id}` — inspect a job.
- `GET /api/jobs/{id}/events` — lifecycle events.
- `GET /api/jobs/{id}/logs?after_id=0&limit=500` — paginated logs.
- `POST /api/jobs/{id}/cancel` — owner-only cancellation.
- `POST /api/jobs/{id}/resume` — owner-only recovery from `unknown`; requires the exact confirmation `RESUME UNKNOWN JOB AFTER WORKER STOPPED AND WORKSPACE CLEANED`. This is an owner attestation, not an OS-level process inspection.

## Runner API

Runner routes use credentials separate from the gateway's internal API token and browser session. Configure `DCP_RUNNER_TOKENS` as a JSON object mapping worker IDs to unique tokens of at least 32 characters. Do not commit tokens or put them in dashboard configuration.

- `POST /v1/runner/register` — register host OS and allowlisted build capabilities; worker identity comes from its credential, never the request body.
- `POST /v1/runner/ping` — refresh fleet liveness.
- `POST /v1/runner/claim` — optional `lease_seconds` (5–300); only jobs supported by the registered Runner capabilities are claimable.
- `POST /v1/runner/{id}/heartbeat` — renew the authenticated worker's active lease.
- `POST /v1/runner/{id}/checkpoint` — persist a monotonic, lease-bound checkpoint (sequence, version, step, safe-to-resume flag, and bounded data).
- `POST /v1/runner/{id}/logs` — append a bounded stdout/stderr/system log message.
- `POST /v1/runner/{id}/finish` — report `succeeded|failed|cancelled`; only the current lease owner can finish.
- `POST /v1/runner/{id}/artifacts` — upload one bounded `application/octet-stream` artifact while the authenticated worker owns the active lease.
- `GET /api/artifacts/{artifact_id}/download` — authenticated Dashboard download with SHA-256 integrity verification.

The jobs database defaults to `DCP_GATEWAY_DATABASE + ".jobs"`; override with `DCP_GATEWAY_JOBS_DATABASE`.

## Safety boundary

Expired leases are recovered before a claim. Old workers are fenced by the lease checks in the store. The API accepts no shell command, arbitrary environment, filesystem path, or provider selection. Workspace allocation is local to the Runner host and does not imply repository checkout or build execution. Artifact upload/storage, VM creation, and Cloud Provisioning remain disabled. Flutter build execution is opt-in and restricted to an explicit trusted-repository allowlist. It runs on the Runner host; it is not an OS sandbox, so only repositories approved by the operator may be executed, and production runners should be disposable/isolated hosts.


## M3 — Unified Local Runner Agent and service modes

The supported Local Runner path is tools.local_runner_agent. The agent supports
four explicit modes; Start-DCP-Gateway-Runner.ps1 maps its Windows workflow to
offline enrollment, one-shot execution, or supervised execution (not the legacy
tools.runner_agent entry point):

- --check: read Gateway health only; no registration, claim, or execution.
- --enroll-only: register the worker as offline; it cannot claim jobs.
- --once: process at most one job; requires explicit execution opt-in.
- --serve: run the local supervisor until Ctrl+C/SIGTERM; requires explicit
  execution opt-in. The current job is allowed to finish, then the supervisor
  stops claiming new work.

The supervisor polls every 5 seconds by default (configurable from 1–60) and
uses bounded exponential backoff (maximum 300 seconds) for transient Gateway
errors. Permanent authorization/policy errors and a draining/offline Runner
stop the service instead of retrying forever. It processes one job at a time.
Execution is disabled by default and is never enabled by --check or
--enroll-only.

Required environment:
- `DCP_GATEWAY_URL` — HTTPS Gateway origin; HTTP is accepted only for loopback development.
- `DCP_RUNNER_WORKER_ID` — worker identity registered by the Gateway credential map.
- `DCP_RUNNER_TOKEN` — dedicated worker token (32+ characters); never pass it as a command-line argument or print it.
- `DCP_RUNNER_TIMEOUT_SECONDS` — optional request timeout (1–60; default 20).

Safe connectivity check:

```powershell
$env:DCP_GATEWAY_URL = "http://127.0.0.1:8789"
$env:DCP_RUNNER_WORKER_ID = "local-worker-01"
$env:DCP_RUNNER_TOKEN = "<dedicated-worker-token>"
python -m tools.local_runner_agent --check
```

The check reads only `/healthz`; it does not claim a job. The client uses Python's standard HTTPS certificate validation for remote Gateway origins. Job execution remains disabled unless the operator explicitly sets DCP_RUNNER_EXECUTION_ENABLED=1 and supplies at least one trusted repository or enrolled Local Project ID.


## M5 — Per-job Workspace Isolation

`tools/local_runner_agent/workspace.py` provides a local `WorkspaceManager` for Runner hosts.

- Every workspace is created beneath one configured absolute root, using the canonical Job UUID as its directory name.
- Workspace directories are mode `0700`; the ownership marker is mode `0600` and binds the directory to the exact Job UUID and authenticated worker ID.
- Duplicate allocation, cross-job/cross-worker access, symlink roots, symlink workspace entries, and path escapes fail closed.
- Active workspace count is bounded (default 8); regular-file bytes are measured against a per-workspace quota (default 2 GiB).
- Cleanup requires a valid ownership marker and removes only the matching Job workspace.
- The workspace manager does not clone a repository, extract an archive, spawn a process, or execute a build.

Example (local Runner process only):

```python
from tools.local_runner_agent.workspace import WorkspaceManager

manager = WorkspaceManager("/var/lib/dcp/workspaces")
workspace = manager.create(job_id, authenticated_worker_id)
# Future checkout/build stages may use this directory after their own policy gates.
manager.check_quota(job_id, authenticated_worker_id)
manager.cleanup(job_id, authenticated_worker_id)
```

The workspace E2E acceptance test creates a Job in the SQLite queue, claims it as a Runner, allocates an isolated workspace, verifies ownership and quota, cleans it, and records a terminal cancellation. It deliberately does not check out or execute untrusted repository content.


## M6 — Flutter Build Execution

The Runner Agent now has a one-job execution pipeline:

`Gateway claim → per-job workspace → immutable GitHub commit archive → Flutter command allowlist → bounded process → Gateway logs/status → workspace cleanup`.

- `GitHubCommitCheckout` downloads only `https://api.github.com/repos/{owner}/{repo}/zipball/{commit_sha}`; redirects are HTTPS-only and restricted to GitHub archive hosts.
- Archive download and expanded size, entry count, paths, and file types are bounded. Path traversal, symlinks, special files, and non-Flutter commits are rejected. No Git hooks, submodules, or repository scripts run during checkout.
- Flutter commands are fixed by target; arbitrary shell commands, command arguments, and environment variables are not accepted. The Runner performs a read-only host preflight before execution and rejects configured capabilities that were not detected locally.
- Supported targets: `test`, `build` (Android APK), `package` (Android App Bundle), `build_android`, `build_web`, `build_windows`, `build_linux`, `build_macos`, and `build_ios`.
- macOS/iOS targets require a macOS host; Windows and Linux targets require their corresponding host OS.
- Process execution has a bounded timeout, bounded combined output, process-group termination, and periodic Runner lease heartbeat/cancellation checks.
- Execution is disabled by default. `--check` remains health-only and `--enroll-only` registers the worker offline. `--once` processes at most one job; `--serve` runs the explicit long-lived supervisor. Both require `DCP_RUNNER_EXECUTION_ENABLED=1`, an absolute `DCP_RUNNER_WORKSPACE_ROOT`, and at least one non-empty allowlist in `DCP_RUNNER_TRUSTED_REPOSITORIES` or `DCP_RUNNER_TRUSTED_LOCAL_PROJECTS`, plus a successful local preflight. `DCP_RUNNER_CAPABILITIES`, when supplied, must be a unique subset of preflight-detected capabilities.
- Set `DCP_GITHUB_TOKEN` only as a host environment secret when private-repository read access is required. It is not stored in a job, logged, or passed in a URL.
- Build outputs are packaged by `FlutterArtifactPackager`, uploaded through the authenticated Runner endpoint, indexed with SHA-256 metadata, and downloadable through the authenticated Dashboard Artifact Center.

Example PowerShell configuration (use a dedicated, disposable Runner host and an operator-approved repository):

```powershell
$env:DCP_GATEWAY_URL = "https://<your-gateway-origin>"
$env:DCP_RUNNER_WORKER_ID = "local-worker-01"
$env:DCP_RUNNER_TOKEN = "<dedicated-runner-token>"
$env:DCP_RUNNER_EXECUTION_ENABLED = "1"
$env:DCP_RUNNER_WORKSPACE_ROOT = "D:\\DCP\\workspaces"
$env:DCP_RUNNER_TRUSTED_REPOSITORIES = '["owner/repository"]'
$env:DCP_RUNNER_CAPABILITIES = '["flutter","android","web"]' # Add windows only when Visual Studio C++ toolchain preflight passes
python -m tools.local_runner_agent --once
```

The command processes no more than one queued job. The host must have the Flutter SDK installed and on PATH. The Flutter process runs on the Runner host rather than inside an OS sandbox; do not add repositories to the trusted list unless their build/test code is approved for execution on that host.


## M7 — Artifact Center

- Flutter build output is collected from target-specific output paths. Single-file outputs (APK/AAB) are stored directly; directory outputs (Web, Windows, Linux, macOS, iOS) are packaged into a bounded ZIP.
- Runner uploads use a dedicated bearer-authenticated endpoint and a sanitized filename header; browser credentials are never used for Runner upload.
- Gateway storage uses a private absolute directory (default: `<DCP_GATEWAY_DATABASE>.artifacts`) configurable with `DCP_GATEWAY_ARTIFACTS_ROOT`.
- `DCP_GATEWAY_MAX_ARTIFACT_BYTES` controls the per-artifact upload limit (default 100 MiB; maximum 1 GiB).
- Each artifact receives a UUID, job/worker ownership record, size, creation timestamp, and SHA-256 digest. Upload requires a current Job lease and verifies it again after writing.
- Files are written to private temporary files and atomically moved into storage. Download verifies the stored SHA-256 before streaming the file.
- Dashboard APIs expose metadata only; the download route requires an authenticated owner/operator session and sets private/no-store and nosniff headers.
- The Dashboard Build Jobs panel displays successful Job artifacts with authenticated download links. Artifacts are not exposed for failed or cancelled Jobs.
- Retention pruning is available through `ArtifactStore.prune(retention_days=30)`; scheduling retention is an operator responsibility and is not enabled automatically in this increment.


## Local Windows Runner setup

The local Windows stack can provision a dedicated Runner credential without placing the token in source control or printing it to the console.

1. Run `Setup-DCP-Local-Runner.cmd`. It creates or reuses a worker credential in `%LOCALAPPDATA%\DCP\runner-tokens.json`, protects the file with a current-user/SYSTEM/Administrators Windows ACL, and does not display the token.
2. Stop the existing DCP stack with Ctrl+C in its stack PowerShell window, then restart it with `Start-DCP-Local.cmd`. The Local Auth Proxy loads the protected credential map into the Gateway process at startup.
3. Enroll the host offline first:

   ```powershell
   .\Start-DCP-Gateway-Runner.cmd -WorkerId windows-local-01
   ```

   This calls `--enroll-only`; the Runner appears offline and cannot claim jobs.
4. Only after reviewing the trusted repository and host preflight, explicitly enable execution for one repository:

   ```powershell
   .\Start-DCP-Gateway-Runner.cmd -WorkerId windows-local-01 -EnableExecution -TrustedRepository "owner/repository" -Once
   ```

   Omit `-Once` to run the unified `--serve` supervisor until Ctrl+C. Offline enrollment never enables execution.

The Gateway listens on loopback port 18790; the Dashboard remains on 8789. The Gateway reads the protected token map at startup; Runner tokens are never injected into build subprocesses. Build subprocesses receive only the safe OS/toolchain environment allowlist. Cloud Provisioning remains disabled.

If the credential file is created or changed while the Gateway is running, restart the local stack before enrollment so the Gateway reloads the worker token map.


## M8 — Local Runner Fleet Registry

- The Gateway keeps a persistent inventory of local Runner workers, host OS, declared capabilities, registration time, last-seen time, and state (`online`, `draining`, `offline`). Configure its database with `DCP_GATEWAY_RUNNERS_DATABASE` (default `<DCP_GATEWAY_DATABASE>.runners`) and stale timeout with `DCP_GATEWAY_RUNNER_STALE_SECONDS`. Configure preflight receipt freshness separately with `DCP_GATEWAY_RUNNER_PREFLIGHT_MAX_AGE_SECONDS` (default 86400 seconds; allowed 60–2592000).
- Worker identity is derived from its dedicated Runner token; the client never supplies its own worker ID in registration or heartbeat payloads.
- A Runner must register before claiming work. Job claims are filtered by the Runner's registered capabilities: Flutter test, Android, Web, Windows, Linux, macOS, and iOS.
- Unsupported platform jobs remain queued for a compatible worker instead of being claimed and failing on the wrong OS.
- Runner liveness is refreshed during active builds. Workers older than `DCP_GATEWAY_RUNNER_STALE_SECONDS` (default 60 seconds; allowed 15–3600) are reported offline. Preflight age uses its own `DCP_GATEWAY_RUNNER_PREFLIGHT_MAX_AGE_SECONDS` TTL and must not be conflated with heartbeat liveness.
- Dashboard operators can Drain a worker to stop new claims while allowing its active Job to finish, then Enable it again. A stale worker becomes online again only after it checks in.
- `host_os` is recorded separately from build capabilities. Configure `DCP_RUNNER_CAPABILITIES` as a JSON array containing only targets actually detected by local preflight (for example `flutter`, `android`, `web`, `windows`, `linux`, `macos`, `ios`). A Windows host without Visual Studio may still register for Android/Web work but will not advertise Windows desktop builds. The default uses the full preflight-detected capability set; cross-platform targets are never assumed.
- The unified `tools.local_runner_agent` CLI supports `--enroll-only`, `--once`, and explicit `--serve`. The supported Windows launcher uses `--enroll-only` by default, `--once` only with `-Once`, and `--serve` when execution is enabled without `-Once`. Continuous mode uses bounded polling/backoff and stops on permanent policy errors.


## M7 — Explicit Local Folder project registry

`tools/local_runner_agent/local_project.py` provides the first Local Folder intake foundation.

- An operator explicitly enrolls an existing absolute directory as an allowed root.
- A project must be selected beneath an enrolled root; the root itself and paths outside it are rejected.
- The registry stores a local project ID, root ID, relative path and SHA-256 source fingerprint.
- Fingerprints include sorted relative paths and file contents; known generated/dependency directories are excluded.
- Symlinks/junctions and special filesystem entries are rejected; file count and total bytes are bounded.
- Files are opened without following symlinks where the platform supports `O_NOFOLLOW`, and metadata is checked for mutation during hashing.
- Registry writes are atomic and use restrictive POSIX file permissions.
- Registration and refresh are metadata/read operations only. They do not copy, execute, install dependencies, or contact GitHub/cloud services.

This is a Local Agent library capability, not yet a complete Dashboard import workflow. A later integration must expose only enrolled project IDs through an authenticated, owner-authorized API; the browser must never submit arbitrary local paths. A stable snapshot fingerprint identifies observed content but does not freeze files against subsequent edits, so jobs must revalidate or materialize an immutable snapshot before execution.


## M8 — Local Folder enrollment CLI and owner-only read API

The Local Runner Agent now exposes explicit local CLI operations:

```powershell
python -m tools.local_runner_agent --enroll-root "D:\\Development\\Projects"
python -m tools.local_runner_agent --register-project "<ROOT_ID>" "D:\\Development\\Projects\\sample-app"
python -m tools.local_runner_agent --list-projects
```

The registry file defaults to `%LOCALAPPDATA%\\DCP\\local-projects.json` on Windows (or `~/DCP/local-projects.json` when LOCALAPPDATA is absent). The Local Auth Proxy configures the Gateway to use the same file. These CLI commands do not connect to the Gateway and do not execute imported project code.

Owner-only, read-only Gateway endpoints:

- `GET /api/local-projects/roots` — enrolled root IDs and display labels (never absolute host paths).
- `GET /api/local-projects` — registered project IDs, relative paths, fingerprints and bounded file metadata.
- `GET /api/local-projects/{project_id}` — one registered project by ID.

The Local Auth Proxy allowlists only these GET paths. The Gateway independently verifies the signed owner session and returns no absolute filesystem paths. Operators are denied. No browser-facing POST endpoint accepts a filesystem path; enrollment and project selection remain explicit local CLI actions until a safe local folder-picker/agent workflow is designed.

The Gateway registry is opt-in through `DCP_LOCAL_PROJECT_REGISTRY`; a standalone Gateway with no configured registry does not create a registry in the user's home directory and reports the API unavailable. Registry updates are reloaded on each read so CLI enrollment becomes visible without restarting the Gateway.


## M9 — Dashboard Project Import workspace

The Dashboard now has a Project Import view with separate authenticated read-only source catalogs:

- GitHub App installation repository list, branch/tag references, full commit SHA verification and bounded project inspection.
- Local enrolled root labels and project IDs, relative paths and SHA-256 fingerprints.
- Owner-session checks before catalog reads.
- No browser-provided filesystem paths, source download, dependency installation, build, runtime launch or job creation from this view.
- Public GitHub research remains a separate tokenless public API feature; private repository reads use the Local Auth Proxy and GitHub App server-side credentials.
- GitHub App import catalog and ref/commit/project inspection routes are owner-only at the Gateway.

The selected source remains a Dashboard view-state selection rather than a separately persisted unified project record. The Local Folder build path is nevertheless connected to job creation: `POST /api/jobs` accepts only the exact source type, project UUID, current snapshot SHA-256 and an allowlisted static target; the Gateway refreshes the registry fingerprint and rejects stale selections. GitHub App jobs continue to require server-side immutable full-commit verification.


## M10 — Verified Local Project Snapshot Materialization

`LocalProjectRegistry.materialize_project(project_id, destination, expected_sha256)` creates a new, bounded, read-only-permissions snapshot copy for a future job workspace.

- Requires an existing registered project ID and the exact SHA-256 fingerprint captured at queue time.
- Revalidates root containment and source fingerprint before copying.
- Copies only regular files; rejects symlinks, special entries, unsafe relative paths and destination links.
- Uses no-follow file opens where supported, exclusive destination creation, streaming SHA-256 and file metadata checks.
- Revalidates the source after copying and verifies the materialized snapshot has the exact expected fingerprint, file count and byte count.
- Refuses to overwrite an existing destination and cleans up only the newly created partial snapshot on failure.
- Applies read-only file/directory permissions as a best-effort integrity guard. This is not an OS sandbox and does not make the snapshot tamper-proof against the same local user.
- Does not execute source, install dependencies, contact the network or create a job.

The durable job binding and Local Runner materialization are now implemented for the supported Local Folder static build/test path. The Gateway stores sanitized source identity and SHA-256 metadata; the Runner requires the project ID in its trusted-local-project allowlist and materializes the exact queued snapshot before dispatch. Real Windows-host acceptance, artifact/download provenance and broader framework support remain.


## M11 — Local Web Build, Runtime and Static Playwright

The Local Runner pipeline now supports:
- `build_static_web` for detected dependency-free Static HTML/CSS/JS projects.
- `build_vite` for supported React/Vite and Vue/Vite projects when the Vite CLI and dependencies are already present locally. DCP does not run package installation or npm lifecycle scripts.
- `test_static_web` for detected dependency-free static projects only, requiring both `web` and `playwright` Runner capabilities and the explicit `DCP_RUNNER_PLAYWRIGHT_ENABLED=1` opt-in.

The static RuntimeManager binds to `127.0.0.1`, serves only generated output, checks health, records bounded logs, and stops its owned process. The `test_static_web` build/test pipeline still runs its DCP-owned Playwright checks directly against RuntimeManager. Separately, PR #96 added authenticated Preview Proxy browser fixture E2E through Local Auth Proxy → Gateway → Preview Proxy; CI passed Chromium, Firefox and WebKit. That fixture does not yet prove browser automation against every imported project's preview.

Playwright uses a fixed DCP-owned test plan, Chromium sandboxing, exact loopback HTTP origin routing, WebSocket blocking, WebRTC API denial and service-worker blocking. These browser controls are defense-in-depth, not OS-level process isolation or a host firewall. Only trusted projects on a suitably isolated Runner may be tested.

The test evidence includes three viewport screenshots, a JSON report, a bounded ZIP artifact, and separate authenticated Preview Proxy browser fixture acceptance across Chromium, Firefox and WebKit (PR #96, merged to `main`). It still does not include traces, visual baselines, full WCAG conformance, or application-specific cross-browser compatibility. See `docs/DCP-PLAYWRIGHT-TESTING.md` and `docs/DCP-ACCEPTANCE-TEST-PLAN.md`.

## Durable checkpoints, retry backoff, and unknown outcomes

Every new job starts with `attempt_count=0` and server-owned `max_attempts=3`. A successful claim increments the attempt count in the same SQLite transaction that assigns the worker lease. Client payloads cannot raise the attempt budget.

A checkpoint must contain exactly:
- `version: 1`
- `step`: a bounded identifier
- `safe_to_resume`: explicit boolean
- `data`: JSON object no larger than 32 KiB

Checkpoint sequences must advance by exactly one. Repeating the same sequence and identical digest is idempotent; reusing a sequence for different content, skipping a sequence, using an expired lease, or submitting a checkpoint as another worker is rejected. The Runner client retries a checkpoint at most once after a transient connection failure, HTTP 429, or HTTP 5xx, and only with the exact same sequence and payload digest. Claims and terminal finish calls are not blindly retried. Credential-like field names (secret, password, token, credential, authorization, private key) are rejected recursively. Do not store secrets or raw credentials in checkpoint data.

Lease recovery is deliberately fail-closed:
- An expired `cancel_requested` job becomes `cancelled` and is never retried.
- An expired job with no checkpoint, or a checkpoint with `safe_to_resume=false`, becomes `unknown` with `OUTCOME_UNKNOWN`. It is not automatically claimed again.
- Automatic replay is currently allowlisted only for a `ready-to-finish` checkpoint whose payload contains a valid terminal outcome and result. A generic checkpoint or a `safe_to_resume=true` checkpoint at any other step is not sufficient.
- An expired job with that exact terminal checkpoint and remaining attempts enters `retry_wait`. The retry schedule uses capped exponential backoff (5 seconds, 10 seconds, then capped at 300 seconds) plus deterministic per-job jitter. Claims filter by registered Runner capabilities and honor `retry_after`.
- When the maximum attempt count is reached, the job becomes `failed` with `LEASE_EXPIRED`.
- Old workers remain fenced: heartbeat, checkpoint, log, artifact upload, or finish calls after lease expiry cannot mutate the recovered job.
- Claims and recovery use SQLite write transactions; the lease owner and attempt count are changed atomically.

The supported Runner pipeline saves a non-resumable source-materialized checkpoint during work. Only after workspace cleanup and completion-result preparation does it save a `ready-to-finish` checkpoint marked safe to resume. If that final response is lost and the lease expires, the next worker can replay the stored terminal result without repeating the build. Jobs that retain a preview workspace or fail workspace cleanup are explicitly marked non-resumable; their expired lease becomes `unknown`.

An `unknown` job requires owner reconciliation. The owner must independently stop the previous worker and clean its job workspace before confirming the resume request. The Gateway enforces the explicit confirmation string and records the actor, but it cannot independently prove that an external process was terminated or a host workspace was deleted. If that cleanup cannot be verified, do not resume the job; keep it UNKNOWN and create a new job only after reviewing the prior outcome.

The Dashboard job API exposes attempt count, retry-after, checkpoint sequence/digest, and the `unknown`/`retry_wait` state. It does not expose checkpoint data to ordinary Dashboard reads; the authenticated Runner receives the checkpoint in its claim response. Missing checkpoints or missing evidence are never interpreted as PASS.


## HTTP lease-recovery acceptance

The authenticated Runner API acceptance flow registers two independent workers,
lets the first worker claim a job, expires its lease, and lets the second worker
claim the recovered job. It verifies attempt counters and last_worker
provenance in the public claim response, rejects the first worker's stale
heartbeat with HTTP 409, and allows only the current lease owner to finish.
This validates the complete Gateway HTTP path in addition to the JobStore unit
tests. It uses temporary SQLite stores and test-only Runner credentials.


## M12 — Unified Windows Runner launcher and supervised mode

The supported Windows launcher is Start-DCP-Gateway-Runner.ps1. It loads the
worker token from the protected LocalAppData credential file, maps WorkerId to
DCP_RUNNER_WORKER_ID, uses the unified tools.local_runner_agent module, and
restores the caller's process environment after exit.

- Default invocation without -EnableExecution performs offline enrollment only.
- -EnableExecution requires at least one explicit -TrustedRepository or
  -TrustedLocalProject. Local Project IDs must be canonical UUIDs.
- -Once runs one job. Without -Once, the launcher uses --serve.
- Playwright and custom capability overrides are cleared from inherited process
  environment; they are not enabled implicitly by the launcher.
- The service stops taking new jobs after Ctrl+C/SIGTERM and lets the current
  pipeline call return before exiting. Transient Gateway errors use bounded
  backoff; permanent authorization/policy errors stop the service.
- The legacy tools.runner_agent.agent implementation remains for compatibility
  tests but is no longer invoked by the supported Windows launcher.


## M13 — Verified Local Folder job binding and Runner checkout

- Dashboard Project Import can list enrolled roots/projects without exposing absolute host paths and select a registered project by opaque UUID.
- Local Folder job creation accepts only `{source_type, project_id, snapshot_sha256, target}`; Owner authorization, UUID/SHA-256 validation, registry refresh, supported-framework checks and stale-snapshot HTTP 409 rejection are enforced by Gateway.
- Job public metadata exposes `source_type`, `source_id` and `source_sha256`; it does not mislabel Local Folder identity as a Git commit.
- Local Runner requires the selected project ID in `DCP_RUNNER_TRUSTED_LOCAL_PROJECTS`, verifies the queued SHA-256, materializes the snapshot and dispatches only supported fixed build/test targets.
- Focused coverage: `tests/test_cloud_gateway_local_projects.py`, `tests/test_local_project_snapshot.py`, `tests/test_local_runner_pipeline_e2e.py`, and `tests/test_dashboard_contract.py`.
- Acceptance still required: live authenticated Dashboard-to-Gateway workflow on Windows, real Windows Runner build/artifact/download verification, and workspace cleanup/reconciliation after forced Runner interruption.


## Monotonic lease fencing generations

The existing `jobs` table is extended additively with
`lease_generation INTEGER NOT NULL DEFAULT 0`. Existing rows and their payload,
checkpoint, log, event, retry and provenance data are preserved. No migration
resets or rewrites existing job work.

Each successful claim increments `lease_generation` inside the existing
`BEGIN IMMEDIATE` transaction. The authenticated Runner claim response returns
the generation to that Runner process. Heartbeat, checkpoint, log append,
finish, artifact finalization and Terminal grant consumption must present the
same generation as the active claim. Worker ID remains audit provenance and is
not sufficient proof of current ownership.

A later claim by the same worker ID receives a strictly greater generation.
Every request from an earlier process is rejected even if its worker ID matches.
Artifact publication and one-time Terminal grant consumption hold the JobStore
write transaction across their final lease check and side effect commit, so a
reclaim cannot race between validation and publication.

The generation is returned only in the authenticated Runner claim response; it
is not included in ordinary Dashboard job responses. Legacy rows begin at
generation zero and receive generation one on their first post-migration claim.

## WSP-02A — JobStore ownership and offline migration (candidate contract)

This section documents the WSP-02A implementation candidate. It is not evidence that a production database has been migrated or that tenant routes are enabled.

### Job owner model

- Every newly created Job must carry an explicit typed owner scope: `platform` or `tenant`. The database also recognizes `quarantined` for legacy rows.
- A tenant owner contains canonical lowercase UUID `tenant_id` and `principal_id`. The tenant ID defines the resource ownership boundary; principal ID records the creator and is not an exclusive per-user visibility filter.
- Platform jobs must explicitly use `JobOwner.platform()`; tenant jobs must be created with a trusted, already-authorized tenant scope. Do not infer tenant ownership from headers, email, repository name, session subject, first login, or a caller-supplied tenant selector.
- Owner metadata is immutable after creation. Invalid owner shapes and attempts to reassign an existing Job fail at the SQLite boundary.
- Idempotency keys are hashed and namespaced by owner kind and tenant scope. Raw client keys are not stored in the Job row.

### Legacy database handling

- Opening an existing JobStore must not apply the ownership migration or create its migration ledger automatically.
- Legacy Jobs remain unowned/quarantined. Worker claim and recovery are blocked until the explicit ownership migration has been completed and its schema/ledger/triggers validate.
- The explicit migration entry point is `tools.cloud_gateway.job_ownership.migrate_job_store_ownership(database_path)`. It is for a reviewed offline operation against a disposable copy until the separate shared backup/restore and operational acceptance gates are satisfied.
- The migration creates a collision-safe `.pre-tenant-ownership.bak`, verifies SQLite integrity and a logical database snapshot, adds owner columns with legacy rows set to `quarantined`, and records migration ID plus checksum in `job_store_migrations`.
- A retry may reuse an existing backup only when it is a regular, integrity-checked SQLite file whose logical dump digest exactly matches the unchanged source database. On POSIX it must also have owner-only permission bits; group/other-readable backups fail closed and are left untouched. Newly created backups use mode `0600`; Windows relies on the user-controlled parent directory ACL. Corrupt, mismatched, symlink or otherwise unsafe backup collisions fail closed; the existing backup is never overwritten.
- No automatic tenant backfill is performed. A future ownership mapping requires a separate authoritative mapping source and reviewed migration plan.

### Scoped repository access

- Tenant-first APIs scope get/list/count/search/pagination/idempotency/cancel/retry/UNKNOWN-resume operations in SQL using the explicit owner scope.
- Job event and log reads join the parent Job and enforce its owner in the same query. Orphan child rows and cross-owner lookups return not-found rather than leaking child data.
- Current platform-scoped Gateway creation routes explicitly create platform-owned Jobs. Fresh OIDC membership checks and tenant-scoped Gateway route integration remain the responsibility of WSP-02B/#234; this JobStore slice does not establish tenant membership authority.
- ArtifactStore metadata and blob upload/download ownership remain a separate follow-up; a tenant-owned Job does not by itself authorize access to its artifacts.

### Acceptance and operational boundary

The PR must pass exact-head Ubuntu and Windows JobStore lifecycle plus offline migration tests, the full required CI matrix, cross-tenant negative tests, security review and post-merge verification. These tests use disposable SQLite databases only. Do not run the migration against a live Gateway database, enable tenant routes, backfill tenants, or deploy this candidate as a production change until all dependent gates are accepted.
