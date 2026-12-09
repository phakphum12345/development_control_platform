# WSP-01J — Security Acceptance Report Template

**Status:** TEMPLATE — not an acceptance report  
**Work Package:** [ID / title]  
**Repository:** [owner/repo]  
**PR:** [number and URL]  
**Base SHA:** [full SHA]  
**Head SHA:** [full exact SHA]  
**Target environment:** [CI host / disposable target-equivalent / real target host]  
**Execution date:** [UTC timestamp]  
**Reviewer / acceptance authority:** [role and identity]

## 1. Scope

- In-scope components/routes/stores:
- Out-of-scope components:
- Dependencies and prerequisite PRs:
- Data classification and tenant scope:
- Trusted deployment environment ID and session namespace:

## 2. Source and change audit

| Path / component | Change | Security invariant | Reviewer result |
|---|---|---|---|
| [path] | [summary] | [invariant] | PASS / FAIL / UNKNOWN |

## 3. CI and test evidence

| Required context / test suite | Run ID | Exact SHA | Result | Evidence |
|---|---|---|---|---|
| [context] | [id] | [sha] | PASS / FAIL / SKIPPED / UNKNOWN | [link] |

Include unit, integration, adversarial HTTP, race, migration, recovery, platform and compatibility tests as applicable. A skipped test is not a pass.

## 4. Findings

| ID | Severity | Finding | Affected tenant/resource | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|

## 5. Operational evidence

- Backup and restore:
- Migration ledger/checksum/quarantine:
- Target-host acceptance:
- Lease and revocation behavior:
- Audit integrity and retention:
- Rollback/recovery rehearsal:

## 6. Residual risk and limitations

List every untested route, platform, store, dependency outage, data class, known issue and accepted exception. Distinguish synthetic CI evidence from target-host evidence.

## 7. Acceptance decision

- Decision: PASS / FAIL / CONDITIONAL / UNKNOWN
- Conditions and expiry:
- Approving authority:
- Evidence links:
- Exact accepted SHA:
- Post-merge verification SHA:

Do not issue PASS if any required evidence is stale, skipped, on a different SHA, or unavailable. This template must be copied into a dated report only after the tests are run.