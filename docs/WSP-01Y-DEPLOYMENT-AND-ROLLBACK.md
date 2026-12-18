# WSP-01Y — Deployment and Rollback

**Status:** DESIGN / IN_PROGRESS — no production deployment is authorized by this document  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Principles

Deployments must be reproducible, observable, reversible within a defined boundary and authorized. A successful build is not proof of a safe deployment. Database migrations, application rollout, worker rollout and provider changes are separate operations with separate gates.

## 2. Release inputs

Record source repository, exact commit SHA, build workflow/run, toolchain versions, dependency lock state, SBOM/provenance references, configuration version, schema/migration version, artifact digest, target environment and approval authority. Do not deploy a moving branch or unverified artifact.

## 3. Pre-deployment gate

- Required checks pass on exact release SHA.
- Security findings are dispositioned; required approvals and review threads are complete.
- Compatibility matrix covers old/new application and schema versions.
- Backup and restore evidence exists for stateful changes.
- Feature flags and infrastructure gates are backend-enforced.
- Rollback procedure and stop conditions are rehearsed.
- No secrets, provider activation, cloud spend or destructive operation is introduced without separate authorization.

## 4. Rollout sequence

1. Verify target identity, configuration and capacity.
2. Capture backup/checkpoint and current version.
3. Apply backward-compatible schema changes before code requiring them.
4. Deploy a bounded canary or local staged cohort where supported.
5. Verify health, errors, authorization, data integrity and resource use.
6. Expand only after defined observation window and thresholds.
7. Record final version, migration state and evidence.

## 5. Rollback

- Define whether rollback means code rollback, configuration rollback, traffic rollback or data restore; these are not interchangeable.
- Never reverse a destructive or irreversible migration by guesswork.
- Prefer expand/contract migrations and compatibility windows.
- Stop rollout on auth failures, cross-tenant leakage, integrity mismatch, elevated error rates, unexpected spend or loss of audit.
- Preserve evidence and avoid deleting state during rollback.
- If data has changed incompatibly, use a reviewed forward-fix or restore plan rather than unsafe binary rollback.

## 6. Acceptance

Require a rehearsal with target-equivalent data, documented stop conditions, tested backup/restore, version compatibility, exact release digest, post-deployment verification and named rollback authority. No production rollout is implied.