# DCP-CEEP v2.0 Migration Guide

**Status:** ADOPTED — migration completed 2026-12-19  
**From:** DCP-CEEP v1.0  
**To:** DCP-CEEP v2.0 Universal

## 1. Migration objective

v2.0 generalizes the repository-focused continuity protocol into a task-profiled protocol for multiple work domains. It preserves v1.0's evidence discipline, exact-revision checks, checkpointing, non-destructive behavior, detailed reporting, and the existing standing authorization for routine PR merges, subject to every actual repository policy, branch-protection, exact-head CI, dependency, review-thread and safety gate.

This guide records the completed migration decision on 2026-12-19. It does not silently change the status of PRs or bypass any existing safety gate.

## 2. Requirements retained from v1.0

| v1.0 requirement | v2.0 location |
|---|---|
| Evidence-backed completion; no unsupported success claims | §§12, 15, 17, 18 |
| Distinct PASS / FAIL / SKIPPED / UNKNOWN / IN_PROGRESS / BLOCKED | §15 |
| Repository/base/head SHA baseline and exact-head CI checks | §§4, 11, 14 |
| Continuous execution loop | §§2, 9, 10, 16, 18 |
| Checkpoint, bounded retry, idempotency, recovery | §§10, 11, 13 |
| Documentation and traceability obligations | §§4, 11, 17 |
| Full progress and final reporting | §§10, 11, 17 |
| Explicit merge authorization | §14 |
| No unapproved deletion, secret disclosure, or billable cloud resources | §§9, 13, 14 |
| Continuity ledger and safe resume | §§11, 13, 16 |

## 3. Additions in v2.0

- Task profiles for software, systems, hardware, CAD, physics, research, data, operations, and other work.
- External research with primary-source preference and freshness/version checks.
- Package, tool, license, provenance, and supply-chain evaluation.
- Root-cause analysis and alternative comparison.
- Dependency-graph planning and safe parallel execution.
- Generalized verification for non-software deliverables.
- Explicit distinction between protocol command labels and actually available automation tools.
- Broader approval gates for package installation, publishing, deployment, data deletion, and costs.

## 4. Status migration

v1.0 defines five statuses. v2.0 adds BLOCKED for work that cannot proceed because of a dependency, permission, decision, or external condition.

Do not convert historical statuses automatically. Preserve the original recorded status and add BLOCKED only for new or explicitly reclassified records with a documented reason.

SKIPPED, UNKNOWN, IN_PROGRESS, and BLOCKED are never PASS.

## 5. Adoption sequence (completed 2026-12-19)

1. Review v2.0 against the v1.0 protocol and continuity ledger.
2. Resolve conflicting or duplicated wording.
3. Review command names and map them to actual available tools.
4. Add project-specific profiles and acceptance criteria.
5. Update the README and roadmap without deleting prior history.
6. Add requirement-to-document traceability.
7. Project Owner explicitly directed adoption of v2.0 on 2026-12-19.
8. v2.0 is now the active protocol; v1.0 is retained as a historical/superseded protocol.
9. Mandatory Parallel Workstream Contract is defined in v2.0 §8.1–§8.5.

## 6. Compatibility and safety

- Existing v1.0 workflows remain valid until the adoption decision.
- v2.0 uses the existing DCP standing authorization for routine PR merge only after all actual repository policy, branch protection, exact-head CI, dependency, review and safety gates pass. It does not authorize deployment, production mutation, deletion, credential changes, package installation or paid resources.
- Existing repository PR and CI gates remain in force.
- A protocol command does not imply that a corresponding automation implementation exists.
- Any unsupported tool or workflow must be reported as UNKNOWN or BLOCKED, not simulated.

## 7. Current repository integration boundary

This migration is implemented as a normal documentation PR from a separate branch. PR #111's historical v1.0 adoption remains in Git history; v2.0 now supersedes it operationally after this change passes normal CI/review/merge gates. No direct-main edits or branch-protection bypass are permitted.
