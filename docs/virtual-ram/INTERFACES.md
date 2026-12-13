# VRAM Client and API Interface Contracts

**Version:** 0.1.0-draft | **API prefix proposal:** `/api/v1/virtual-ram`

## 1. Contract principles

- All clients use the same DCP-owned Core contracts.
- API prefix and route shapes are proposals pending #299 route inventory and existing API conventions.
- Authentication, tenant scope, permissions, CSRF, rate limits and audit reuse DCP's authoritative mechanisms.
- Never trust client-supplied role, tenant, device capability, active state or compatibility claims.
- No host-apply endpoint exists in the MVP.

## 2. Proposed read/configuration operations

| Operation | Method | Purpose | Side effect |
|---|---|---|---|
| Get overview | GET | Read config, capability state and telemetry summary | Read only |
| Get capabilities | GET | Read supported/unknown capability registry | Read only |
| Get config | GET | Read selected config and revision | Read only |
| Validate config | POST | Validate proposed config | Pure computation |
| Preview config | POST | Produce deterministic plan/diff | Pure computation |
| Save config | PUT | Persist validated config with expected revision | VRAM config only |
| List revisions | GET | Read bounded config history | Read only |
| Create config backup | POST | Backup VRAM config only | VRAM backup only |
| Restore config backup | POST | Validate and restore config as a new revision | VRAM config only |
| Read audit | GET | Read authorized audit events | Read only |

Exact HTTP methods and route wiring must conform to DCP Gateway contracts and be validated against current route inventory. No route should be wired before identity/Gateway prerequisites are met.

## 3. Request safety

- JSON schema validation and strict body-size limits.
- Expected revision required for config mutation.
- Idempotency key for retriable mutation operations.
- Per-user/device/tenant rate limits.
- Explicit origin/CSRF controls for browser mutations.
- Reject unknown properties and stale policy/evidence.
- Return typed error codes; do not leak internal paths, secrets or host command output.

## 4. CLI design

Proposed command family:
- `dcp vram status`
- `dcp vram capabilities`
- `dcp vram config show`
- `dcp vram config validate --file <config>`
- `dcp vram preview --file <config>`
- `dcp vram config save --file <config> --expected-revision <n>`
- `dcp vram backup create`
- `dcp vram backup list`
- `dcp vram backup restore <backup-id>`

CLI must call the same authenticated API/Core policy path. File input is schema-validated; path access is local client input and must not be forwarded as an arbitrary server path. No command may apply OS memory changes in the MVP.

## 5. UI design

- Separate desired selection from detected/compatible/configured/active/effective state.
- Show unsupported, unknown, stale and blocked status distinctly.
- Provide preview diff and explanation before saving configuration.
- Keep every capability independently selectable.
- Explain physical RAM vs ZRAM vs disk-backed swap/pagefile.
- Expose permission-denied and approval-required states without suggesting a bypass.
- Accessible labels, keyboard navigation, responsive layouts and confirmation for config restore.

## 6. Research OS and standalone clients

Research OS consumes versioned DCP contracts through a documented adapter. It does not write DCP database tables, own the scheduler or evaluate its own competing memory policy. Standalone is a client packaging choice, not a second Core distribution. Offline mode is limited to cached read-only state until secure sync/conflict semantics are accepted.

## 7. Error model

Typed errors include invalid_schema, unsupported_version, stale_revision, unauthorized, forbidden, tenant_scope_mismatch, capability_unknown, evidence_stale, policy_blocked, backup_corrupt, conflict and rate_limited. Responses include correlation ID and safe reason codes, not secrets.
