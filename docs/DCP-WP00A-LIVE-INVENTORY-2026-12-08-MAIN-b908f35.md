# WP00-A — Exact Current-Main Inventory Snapshot

**Repository:** `phakphum12345/development_control_platform`  
**Exact main SHA:** `b908f35daec496a6ed40d80fffcce1a35bbcee17`  
**Tree SHA:** `a9659d41a0e4849483faf3ded84a56424a61c406`  
**Captured:** 2026-12-08  
**State:** PARTIAL INVENTORY — this snapshot does not satisfy final Issue #231 acceptance.

## Repository tree

The recursive Git tree response was complete (`truncated=false`).

| Measure | Count |
|---|---:|
| Tree entries | 442 |
| Files / blobs | 413 |
| Directories | 29 |
| `docs/` files | 105 |
| `tests/` files | 134 |
| `tools/` files | 113 |
| `.github/workflows/` files | 11 |
| `dashboard/` files | 6 |
| `schemas/` files | 7 |

These are path counts only. They do not prove test collection, runtime execution, feature completeness, authorization, target-host acceptance, or release readiness.

## Open repository register

At this observation the repository had **39 open Issues** and **29 open PRs**. The PR title register is:

| PR | Title |
|---:|---|
| #290 | feat(automation): monitor open PRs and exact-head workflow checks |
| #289 | fix(audit): reconcile inherited unittest collection counts |
| #224 | docs(identity): add WSP-01D resource ownership inventory and tenant migration plan |
| #282 | docs(wp00a): refresh current-main inventory and PR reconciliation |
| #209 | feat(arps): add bounded experiments and anti-loop safeguards |
| #208 | feat(arps): add evidence-based strategy evaluation |
| #207 | feat(arps): add diagnosis and alternative strategy proposals |
| #206 | feat(arps): add versioned task contract and authority validation |
| #196 | WSP-01B: Bind OIDC sessions to verified issuer |
| #190 | docs(wsp): define identity persistence and safe migration gates |
| #187 | feat(wsp): add verified SQLite backup and restore rehearsal |
| #186 | docs(identity): define canonical tenant authority and trusted issuer context |
| #184 | docs(wsp): inventory Gateway stores and define tenancy migration gates |
| #188 | feat(auth): bind OIDC issuer and audience in trusted identity assertions |
| #185 | feat(wsp): add read-only persistence inventory diagnostic |
| #275 | docs(automation): define autonomous repository worker architecture |
| #214 | docs(architecture): define unified execution coordinator and repository delivery order |
| #195 | feat(wsp): add tenant-scoped authorization policy primitives |
| #192 | feat(wsp): add synthetic identity schema migrations and adversarial tests |
| #229 | docs(identity): define tenant migration, Gateway enforcement and acceptance |
| #228 | docs(ops): add release, recovery, observability and governance policies |
| #227 | docs(platform): specify runner, provider, API, service and artifact contracts |
| #226 | docs(security): define secrets, data lifecycle, worker trust and leases |
| #225 | docs(dcp): add master engineering and security governance baseline |
| #200 | docs(product): reconcile master specification on current main |
| #217 | integration(psec): reconcile trusted runtime with completed WP-06 |
| #181 | feat(application-control): define typed application control contracts |
| #204 | feat(runner): report authenticated read-only host preflight status |
| #199 | feat(runner): add fail-closed RCEP-1 status and mode selector |

Issue #231 remains the active WP00-A gate. #232 remains blocked until #231 acceptance; #233–#236 remain dependency-gated. The open Issue set must be reconciled against the master WBS and parent/child/dependency relationships before the gate can close.

## PR and CI evidence boundary

This file records a consistent main/tree baseline and the open-PR title register only. It does **not** substitute for the required per-PR exact head SHA, base SHA, compare status, draft/mergeability, exact-head workflow run IDs/conclusions, review submissions, review threads, or dependency classification. Those fields must be captured from live GitHub metadata and the hourly DCP monitor artifact after PR #290 is accepted and merged. Missing, skipped, stale, or unknown checks are not PASS.

## Current execution checkpoints

- PR #218 WSP-01A, #219 WSP-01B, #222 WSP-01C, and #223 WSP-01C.5 are merged; their implementation boundary is documented separately. #223 does not wire tenant authorization into Gateway routes.
- PR #224 WSP-01D is an inventory/design artifact only; it is not tenant-store or route enforcement.
- PR #289 provides test-inventory inheritance/duplicate-definition reconciliation, but awaits independent review and has an additional mixin-inheritance review finding.
- PR #290 adds a read-only hourly exact-head PR/Issue monitor; its final head and checks are pending review/CI.
- PR #282 contains useful dated source evidence but had diverged from this baseline and is being refreshed without force-push.

## Acceptance status

**WP00-A: IN_PROGRESS.** Remaining work includes complete route → handler → service → store → schema → test → workflow mapping; Dashboard view/DOM action → API → authorization → evidence mapping; test fixtures/skips/runtime reconciliation; stale-document classification and index reconciliation; all-open-PR exact-SHA/review/dependency classification; and atomic WBS completion for #249–#252. No production mutation, secrets, cloud provisioning, Runner enrollment, Terminal enablement, deployment, or target-host acceptance is implied by this snapshot.
