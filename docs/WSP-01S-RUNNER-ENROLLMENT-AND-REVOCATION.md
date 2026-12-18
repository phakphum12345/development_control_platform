# WSP-01S — Runner Enrollment and Revocation

**Status:** DESIGN / IN_PROGRESS — no target-runner attestation acceptance claimed  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Purpose and security invariant

Define how a Local or Cloud Runner becomes trusted, receives narrowly scoped work, is monitored, drained and revoked. Enrollment is not execution authorization. A registered worker must not gain tenant-wide access or choose its own tenant.

## 2. Enrollment lifecycle

| State | Meaning | Allowed operations |
|---|---|---|
| REQUESTED | Enrollment initiated | Challenge/response only |
| ATTESTING | Identity and capability evidence checked | Attestation exchange |
| ENROLLED_DISABLED | Identity accepted; execution off | Health and metadata |
| READY | Required policy and capability checks pass | Scheduler may consider eligible jobs |
| DRAINING | No new work | Finish/release current valid lease |
| SUSPENDED | Temporarily blocked | Health and administrative review |
| REVOKED | Credential invalidated | No job or tenant data access |
| QUARANTINED | Integrity or trust failure | Evidence preservation and explicit review |

Transitions must be explicit, authorized and audited. Unknown states fail closed.

## 3. Enrollment contract

- Generate a stable worker identity server-side; do not trust caller-selected worker IDs as authority.
- Bind credential material to that identity and an explicit deployment/installation scope.
- Validate platform, runtime version, capabilities, policy version and attestation freshness.
- Separate enrollment approval from execution enablement.
- Store only necessary credential metadata and protected credential material.
- Re-enrollment after revocation must use a fresh challenge and rotated credential; it must not restore old lease generations.
- Capability advertisement is untrusted until verified by a server-controlled probe or attestation.

## 4. Health and capability

Health reports must distinguish online/offline, ready/not-ready, execution-enabled/disabled and attestation freshness. Missing or stale health is UNKNOWN, not healthy. A capability may be advertised only with versioned evidence and expiry. Scheduler policy must compare required job capabilities against current verified capabilities.

## 5. Revocation and incident handling

- Revoke worker credential and increment/fence active lease generations.
- Stop new scheduler assignments immediately.
- Reject heartbeat, logs, completion and artifact writes from revoked identity.
- Preserve job checkpoints and audit evidence; do not blindly delete workspace or user data.
- Record revocation authority, reason code, time and affected lease/job IDs.
- Provide a controlled re-enrollment path after incident review.

## 6. Acceptance tests

- Unknown, stale, disabled, suspended, revoked and quarantined workers cannot claim work.
- Caller cannot impersonate another worker or self-enable execution.
- Capability spoofing and stale attestation are rejected.
- Revocation races with claim, heartbeat, completion and artifact upload are fenced.
- Revoked worker cannot revive an old credential or lease after re-enrollment.
- Worker inventory visibility is restricted to the authorized platform/tenant scope.

## 7. Evidence

Record enrollment API, credential lifecycle, attestation source, state transitions, lease invalidation mechanism, audit events and exact-head tests. Target-host attestation remains UNKNOWN until performed on the supported target.