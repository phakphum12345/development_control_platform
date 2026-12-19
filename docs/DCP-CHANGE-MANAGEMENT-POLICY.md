# DCP Change Management Policy

**Status:** GOVERNANCE / IN_PROGRESS  
**Protocol:** DCP-CEEP v2.0 — active from 2026-12-19; v1.0 retained as historical record

## 1. Change classes

| Class | Examples | Required handling |
|---|---|---|
| Documentation-only | Design, runbooks, indexes | Review links, scope, consistency and exact-head CI |
| Application code | API, UI, adapters, tests | Feature branch, tests, security audit, PR and required checks |
| Identity/security | Auth, tenant ownership, secrets, audit | Threat review, adversarial tests, race tests, explicit acceptance |
| Data migration | Schema/backfill/quarantine | Backup, checksum, resumability, dry run, restore and reconciliation |
| Infrastructure | Provider, network, cloud resources | Separate explicit approval, budget, plan, audit and rollback |
| Destructive | Delete/overwrite/reset/irreversible migration | Explicit approval, impact analysis, backup and recovery proof |

## 2. Mandatory workflow

READ → ANALYZE → MODIFY → TEST → AUDIT → MERGE → VERIFY → FOLLOW-UP.

Every change records baseline, scope, dependencies, exact SHA, tests, risk, rollback and next action. No direct main changes or branch-protection bypass.

## 3. Approval boundaries

- CI success is not user approval for deployment, cloud spend, secret changes or destructive operations.
- Required review approvals and review-thread resolution follow repository rules.
- High-risk changes require independent security review and explicit owner acceptance.
- User data, backups, Local Runner worktree, GitHub Secrets and provider credentials are protected assets.
- Approval for one change does not authorize adjacent changes.

## 4. Evidence and status

Use PASS, FAIL, SKIPPED, UNKNOWN and IN_PROGRESS. Evidence must be tied to exact head SHA and environment. Preserve historical audit reports and append dated reconciliations; do not silently rewrite history.

## 5. Exceptions

Exceptions require scope, rationale, compensating controls, approving authority, expiry and revalidation date. No exception may bypass branch protection or convert unknown security state into pass.