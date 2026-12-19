# VRAM Requirements Traceability and Evidence Register

**Version:** 0.1.0-draft | **Baseline:** initial reconnaissance at `main@0f435f8cf97503a1a431920c34fda2434ee30e37`

## 1. Work item mapping

| Work item | Requirement area | Planned artifact | Dependency / gate | Current state |
|---|---|---|---|---|
| #298 VRAM-00 | Scope, ownership, safety and roadmap | This document set | Parent #230 | OPEN; scope captured |
| #299 VRAM-01 | Source inventory and architecture map | Source-backed inventory and overlap register | #231, #232, #234, #242, #243, #245, #248, #252 | IN_PROGRESS |
| VRAM-02 | Config schema and typed models | JSON Schema, types, negative fixtures | #299 | NOT STARTED |
| VRAM-03 | Config persistence and recovery | Repository, revisions, presets, backup/restore | #299, #301, #243 | NOT STARTED |
| VRAM-04 | Platform capability discovery | Windows/Linux read-only probes | #299, #301 | NOT STARTED |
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


---

## Current-main reconciliation — 2026-12-19

**Current baseline:** `main@9e3c77cb2e041ceffc49b50b536bc03ab1bbecae`.

The initial reconnaissance and status tables above describe the historical `main@0f435f8cf97503a1a431920c34fda2434ee30e37` baseline. They are retained as history and must not be used as the current implementation status. The current source-backed implementation map and exact test anchors are in [Current-Main Implementation Traceability](TRACEABILITY-IMPLEMENTATION.md).

### Refreshed work-item state

| Work item | GitHub state | Current-main evidence | Remaining gate |
|---|---|---|---|
| #299 inventory | CLOSED | Historical inventory accepted as a starting gate | Refresh targeted VRAM evidence when source changes |
| #301 typed configuration contract | CLOSED | `contract.py`, schema and contract tests | No host or route authority implied |
| #302 isolated config repository | CLOSED | `repository.py`, revision/preset/backup tests | Not whole-platform DR or live database migration |
| #303 read-only discovery | OPEN | `discovery.py` and injected Linux/Windows tests exist | Named safe-host platform acceptance and review remain |
| #304 pure preview | CLOSED | `preview.py`, verifier-only evidence and deterministic no-side-effect tests | No apply operation |
| #330 evidence provenance | OPEN | Signed envelope, trust-anchor binding, freshness, scope and process-local replay checks exist | Reconcile stale issue description; managed key custody/shared replay and dependent acceptance remain |
| #332 managed collector lifecycle | OPEN | Requirements are specified in the issue | No production enrollment, provisioning or multi-instance replay accepted |

### Corrections to stale statements

- The old table's “NOT STARTED” entries for VRAM config, discovery and preview are superseded by the merged source and tests above.
- The old #330 statement that a plain constructible `CapabilityEvidence` object can reach `build_preview` is stale on this baseline. The preview boundary now requires verifier-produced `VerifiedCapabilityEvidence`; see `tools/virtual_ram/evidence_trust.py`, `tools/virtual_ram/preview.py` and `tests/test_virtual_ram_evidence_trust.py`.
- A mocked test of a Windows/Linux adapter is not target-host acceptance. #303 remains open and no probes on the user's personal machines are authorized.
- The current HMAC trust anchor and replay registry are in-process foundations, not a managed multi-instance key lifecycle. #332 remains a separate dependency.

### Safety boundary

All current VRAM implementation work remains configuration-only, read-only discovery and pure preview. No ZRAM, swap, pagefile, cache, package, service, kernel, privilege, host, cloud or deployment mutation is authorized by these documents. Unknown evidence remains UNKNOWN/BLOCKED; selection and preview do not imply activation.
