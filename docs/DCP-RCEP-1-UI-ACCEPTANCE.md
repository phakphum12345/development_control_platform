# RCEP-1 — Runner Status and Mode Selector

**Status:** IMPLEMENTED — UI-only slice; server authorization and host discovery remain NOT IMPLEMENTED  
**Baseline:** `main@501693dbea995ef22628609585f291cd656a2d79`  
**Protocol:** DCP Runner Collaboration & Execution Protocol (RCEP)  
**Operating protocol:** DCP-CEEP v2.0 (active from 2026-12-19); v1.0 is superseded historical guidance

## Delivered in this slice

- Added the collaboration mode selector inside the existing Local Runner Fleet panel on the Runner page.
- Connect Only is the default selected mode and is explicitly described as read-only.
- Collaborative Development is labeled proposal-only; it does not apply a patch or write a file.
- Backend Execution remains disabled because a typed-job grant and server-side authorization contract do not yet exist.
- Disconnect remains disabled because the current Drain operation only stops scheduler admission; it does not disconnect an Agent or prove active process cleanup.
- Added separate Installed, Enrollment, Connection and Authorization columns. They remain UNKNOWN / NO GRANT because the existing `GET /api/runners` response does not provide evidence for those independent states.
- Kept Registry state and the existing Drain/Enable scheduler-admission control separate from the new RCEP status fields.
- Added Code Navigator mapping for the new controls.

## Security and behavior boundary

Selecting a mode changes only the visible selection and explanatory text. It makes no network request, creates no grant, does not change Runner configuration, and cannot authorize file writes or command execution.

The current registry row is not treated as proof that a Runner is installed, enrolled through a specific flow, connected over a verified transport, or authorized for a task. A registry state such as `online` remains registry/scheduler liveness only.

No new Gateway route, Local Auth Proxy route, schema, persistence, Runner Agent behavior, installation, provisioning, secret, deployment, push, or merge behavior is introduced.

## Validation

- `tests/test_dashboard_rcep_contract.py` verifies explicit mode controls, fail-closed disabled actions, UNKNOWN/NO GRANT status, presentation-only mode selection, and the distinction between scheduler Drain/Enable and Disconnect.
- Existing Dashboard contract and browser smoke workflows remain required on the exact PR head.
- CI success does not establish local Windows Runner discovery or target-host acceptance.

## Remaining phases

- RCEP-1 is complete only for the UI presentation/selection slice.
- Authenticated installed-state discovery requires a separately designed, bounded, freshness-bound, read-only Agent status contract.
- RCEP-2 must implement server-side connect/inspect, project-write and typed-job authorization bound to canonical principal/tenant/worker/project/source SHA and expiry/replay controls.
- RCEP-3 scoped writes and RCEP-4 backend execution remain blocked until those server-side gates and adversarial tests pass.
- RCEP-5 requires real supported-host acceptance, including disconnect/revocation/cancellation and cleanup evidence.

## Current-main status payload follow-up (2026-12-19)

PR #510 proposes adding read-only freshness metadata to each Gateway Runner Registry worker row: `status_observed_at`, `connection_age_seconds`, `preflight_evidence_state`, `preflight_age_seconds` and `preflight_max_age_seconds`. Heartbeat liveness and preflight report freshness use separate TTLs (60-second default heartbeat threshold vs 24-hour default preflight threshold).

This UI-only slice still does not render those freshness states yet. Until #507 consumes the fields, the existing UI's `REPORTED` label must not be interpreted as fresh, independently verified installation or authorization. The new `fresh` state only means that an authenticated Runner route stored an agent-reported document within the configured receipt TTL. `stale`, `not_reported` and `unknown` are explicit; malformed/future receipt timestamps fail to UNKNOWN. Authorization remains `NO GRANT`, and the selector remains presentation-only.

The payload does not establish enrollment generation, credential freshness or per-tenant worker ownership. Those gaps remain under #236/#239/#506 and must pass independent security review before actual mode transitions or execution are enabled.
