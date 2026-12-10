# VRAM Requirements Traceability and Evidence Register

**Version:** 0.1.0-draft | **Baseline:** initial reconnaissance at `main@0f435f8cf97503a1a431920c34fda2434ee30e37`

## 1. Work item mapping

| Work item | Requirement area | Planned artifact | Dependency / gate | Current state |
|---|---|---|---|---|
| #298 VRAM-00 | Scope, ownership, safety and roadmap | This document set | Parent #230 | OPEN; scope captured |
| #299 VRAM-01 | Source inventory and architecture map | Source-backed inventory and overlap register | #231, #232, #234, #242, #243, #245, #248, #252 | CLOSED |
| #301 VRAM-02 | Config schema and typed models | JSON Schema, types, negative fixtures | #299 | CLOSED |
| #302 VRAM-03 | Config persistence and recovery | Isolated repository, revisions, presets, config-only backup/restore | #299, #301; #243 gates shared operational recovery only | IN_PROGRESS |
| #303 VRAM-04 | Platform capability discovery | Windows/Linux read-only probes | #299, #301 | READY; no host probes run yet |
| VRAM-05 | Preview/validation | Pure planner and typed diff | VRAM-02..04 | NOT STARTED |
| VRAM-06 | API/CLI/Dashboard | Shared clients and authz/audit | #232, #234, #243, #248, #242 | NOT STARTED |
| VRAM-07 | Research OS/standalone | Client adapters and packaging | #245 | NOT STARTED |
| VRAM-08 | Full acceptance | Security, concurrency, platform, accessibility | #252 and all prior work | NOT STARTED |
| VRAM-09 | Host operations | Separate local agent and apply workflow | New explicit approval | OUT OF MVP SCOPE |

## 2. Existing DCP dependencies

- #230: DCP Master Delivery Program.
- #231: WP00-A source inventory (closed/completed; use as starting evidence and refresh).
- #232: canonical identity/tenant contract integration gate.
- #234: Gateway/Local Auth Proxy authorization coverage.
- #242: Dashboard route/handler/permission/evidence mapping.
- #243: backup/restore, audit, operations and recovery.
- #245: Research OS integration boundary.
- #248: OIDC issuer, audience and session-trust integration gate.
- #252: UXQA browser/accessibility/responsive/visual regression.

The exact status of each dependency must be refreshed before implementation. In particular, no authenticated VRAM route may rely on tenant authorization helpers until verified issuer/audience/session trust is integrated at the protected Gateway boundary. Do not infer that an open issue or design document is an accepted runtime capability.

## 3. Initial source reconnaissance

Initial main SHA: `0f435f8cf97503a1a431920c34fda2434ee30e37`.

Preliminary observations:
- No paths named for VRAM, ZRAM, swap or pagefile were found in the recursive tree.
- Preliminary code searches for zram/pagefile/swapfile found no matches; this is not exhaustive.
- `tools/cloud_gateway/local_mode.py` is a read-only local environment doctor, not a RAM manager.
- `tools/cloud_gateway/infrastructure.py` includes an in-memory simulation provider, not a host memory adapter.
- `tools/local_runner_agent/windows_psec_launcher.py` is a process-containment launcher, not a memory manager.
- `dashboard/index.html` is the existing Dashboard shell; extend established routes rather than replacing it.
- DCP-CEEP v1 remains the execution/evidence/merge protocol.

Issue #299 must revalidate these findings against refreshed main and record exact paths, symbols, tests and limitations. These notes are not a complete inventory.

## 4. Evidence status

| Evidence item | Status | Required next evidence |
|---|---|---|
| Exact current main baseline | PARTIAL | Refresh SHA before closing #299 |
| Full source/API/UI/test/workflow inventory | UNKNOWN | #299 path/symbol/test crosswalk |
| Open PR overlap register | PARTIAL | Inspect all relevant open PR heads, paths, checks, reviews and threads |
| Config schema | NOT STARTED | Schema and negative fixtures |
| Read-only platform probes | NOT STARTED | Windows/Linux host acceptance |
| Preview purity | NOT STARTED | Instrumented zero-side-effect tests |
| Config recovery | NOT STARTED | Atomicity, digest, corruption and concurrency tests |
| Shared client authorization | NOT STARTED | Exact Gateway and tenant-scoped route tests |
| Host mutation safety | OUT OF SCOPE | Separate approved work package only |

## 5. Status discipline

Use DCP-CEEP states PASS, FAIL, SKIPPED, UNKNOWN and IN_PROGRESS. Never convert missing evidence into PASS. A document, planned issue, code search result or hosted unit test alone does not prove runtime support or host acceptance.


## 6. Current-main and implementation checkpoint — 2026-12-11

- Current main baseline for this slice: `bce968198d623c6c95924616ed7f3b5d7662bdb4`.
- #299 VRAM-01 inventory: CLOSED.
- #301 VRAM-02 typed configuration contract: CLOSED; PR #305 post-merge verification recorded in #301.
- #302 VRAM-03 isolated configuration repository: IN_PROGRESS on branch `feature/vram-config-repository-20261211`.
- #303 VRAM-04 read-only platform capability discovery: READY AFTER #299/#301; no host probes are run by this repository slice.
- #304 VRAM-05 preview remains dependent on trusted capability evidence and the completed typed contract.

### #302 implementation boundary

The repository uses a dedicated SQLite file with only four tables: repository metadata, current VRAM configurations, bounded configuration history and named Custom presets. Writes use `BEGIN IMMEDIATE` plus optimistic expected-revision checks; stale concurrent writers fail closed. Backups are verified SQLite copies and restore only to a new, non-existing destination. This is deliberately isolated from RunnerStore, identity/session stores, production DB backups and user data.

The repository accepts only schema-v1 inert configuration through `tools.virtual_ram.contract`. It does not create host probes, API routes, privileged execution, ZRAM/swap/pagefile changes, package/service changes or deployment.

### Evidence still required

- Exact-head CI for #302 and independent review.
- Windows and Linux test evidence for SQLite concurrency and backup/restore semantics.
- Confirm hard-link publication behavior on supported Windows filesystems; unsupported filesystems must fail closed without overwriting a destination.
- #243 remains OPEN and continues to gate shared operational backup/restore and any production recovery claims.
