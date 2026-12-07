# WP00-A — Current-Main Inventory and Traceability Addendum (2026-12-07)

**Exact source baseline:** main@df375e593d64e089fb2f1c585841ca54ff58d230
**Protocol:** DCP-CEEP; read-only repository and CI evidence. This addendum supersedes the 2026-12-05 snapshot for current-main claims while preserving the older snapshots as historical evidence.

## 1. Current repository inventory

| Measure | Exact current value |
|---|---:|
| Recursive tree entries | 424 |
| Files / blobs | 395 |
| Directories | 29 |
| docs/ files | 100 |
| tests/ files | 129 |
| tools/ files | 109 |
| GitHub workflows | 11 |
| Dashboard files | 6 |
| Schemas | 3 |
| Open Issues | 39 |
| Open PRs | 32 |

The recursive tree response was not truncated. Counts are path inventory only and do not prove feature completeness.

## 2. Exact-main CI evidence

All four post-merge push workflows completed SUCCESS on the exact baseline:

| Workflow | Run | Result |
|---|---:|---|
| Validate Control Plane | 47845151361 | SUCCESS |
| Cross-platform Recovery Acceptance | 47845151681 | SUCCESS |
| DCP CEEP Continuous Audit | 47845151464 | SUCCESS |
| Local-first Minimal Emulator | 47845151374 | SUCCESS |

CEEP job 146719041921 ran 1,184 Python unittest cases, 43 skipped, 0 failures. Evidence artifact 16071142193 has SHA-256 28e6ab8a511cf5ac482997e3f00707b43bfa73d0a44ed6892d4e82c14c6649d1.

Optional self-hosted Windows Runner acceptance remains SKIPPED. Hosted Windows launcher and WP-06 jobs are not target-host acceptance.

## 3. Current Work Playlist source and route delta

| Component | Current-main blob SHA |
|---|---|
| Gateway server: tools/cloud_gateway/server.py | 7789f77bae2c183d17e9095ec8c21f14b16a21e8 |
| Local Auth Proxy: tools/local_auth_proxy.py | 23fd3e72c197a36b48bd9d103c968978af770358 |
| Dashboard: dashboard/index.html | b4d7ba4befe092d663b64aa1fe93ef3d5cdca0a3 |
| Playlist controller: dashboard/work-playlist.js | 8a40cf2cc53866c58b5a07cd58780f96120100b4 |
| Gateway API tests: tests/test_cloud_gateway.py | a7e606ec9ddb009cd4f74b3d10071b007c8be109 |
| Playlist verifier tests: tests/test_playlist_verifier.py | 21f8f3a978780a8ff24411d29c02e602ed7c0511 |
| Durable task tests: tests/test_worker_tasks.py | a46eb4c194c0fcba39df7999130df250cad376e4 |
| Browser tests: tests/work_playlist.test.cjs | 68374bec880f5edc95997eb79ac390153808dcff |

### GET /api/automation/tasks

Gateway server.py lines 357–377: requires authenticated proxy identity and Owner role; returns 401 without identity, 403 for non-Owner, 503 when the existing JobStore-backed task store is unavailable, and otherwise returns recent durable planning records with execution_enabled=false.

### POST /api/automation/tasks/plan

Gateway server.py lines 915–959: requires authenticated Owner, same-origin, CSRF, exact request keys source_sha and queue, a full 40-character SHA, and a queue object. It rebuilds eligibility from GitHub truth through verify_playlist_queue before calling WorkerTaskStore.enqueue. Verification, policy, idempotency and storage failures fail closed. The response explicitly states durable-planning-only and execution_enabled=false.

Server-side verifier coverage includes current main SHA, fabricated Issue, forged readiness label, incomplete acceptance criteria, stale Issue revision, open/missing/reopened dependencies, linked open/closed PRs, GitHub API failure, main moving during verification, interrupted enqueue rollback, and sequential/concurrent idempotency.

Durable task storage reuses the existing Gateway JobStore SQLite database and transaction/lock; it does not create a second queue database.

## 4. Current readiness and Play acceptance

Live GitHub search on this baseline returned zero open Issues with the dcp:automation-ready label. Therefore an empty ready queue is the expected valid no-op; do not fabricate candidates or add readiness labels automatically.

Existing tests cover the empty-queue no-op and server-side verification. Issue #288 remains OPEN because a full live Dashboard → Play → durable plan E2E on current main has not been evidenced. Do not infer live E2E completion from unit tests or CI green.

## 5. WP00-A gap register

| Area | Current evidence | Remaining work / owner |
|---|---|---|
| Gateway route/method authorization | The 2026-12-05 method matrix remains a historical source snapshot; it records 39 UNKNOWN authorization/ownership points. Current Work Playlist routes are mapped above. | Refresh every Gateway/Proxy route and branch against current blobs; distinguish Owner/Operator role from tenant/resource authorization. #231, #233–#235. |
| Store/schema ownership | Prior focused audit records 9 UNKNOWNs and a BLOCKED tenant model decision. | Define the canonical single-user/local vs multi-tenant/cloud boundary, then design tenant keys, scoped queries, migration and rollback before any DB mutation. #233–#235. |
| Dashboard DOM actions | Existing inventory maps 24 views and generated actions; 6 items remain UNKNOWN. | Refresh action selectors and exact DOM → API → Proxy → Gateway → auth/evidence mapping on current index.js blobs; identify every dynamic action. #231, #242. |
| Route-to-test function crosswalk | Existing crosswalk is explicitly focused, not exhaustive. | Enumerate every concrete method/path and early-return branch; bind principal, tenant, resource owner, fixture, response non-disclosure, no-side-effect and audit assertions. #231, #235. |
| Test inventory | Main CEEP runtime evidence is 1,184 tests / 43 skipped. | PR #289 adds inherited unittest discovery accounting and removes one shadowed duplicate test declaration; exact-head CI is still required before accepting the reconciliation. |
| PR reconciliation | 32 PRs remain open. PR #282 is the existing WP00-A evidence vehicle, synchronized to current main and exact-head CI green. | Finish exact base/head, required context, review and thread disposition for all 32 PRs; preserve stacked lineage and do not merge stale branches. #231. |

## 6. Existing PR evidence

PR #282 was synchronized by a normal two-parent merge commit 34c0cf5d947662d442b5c9a1240f9ed89ac0b1f9. Current main is its first parent and the previous audit head is its second parent. Compare reports AHEAD 28 / BEHIND 0. Exact-head Validate, Recovery, Local-first and CEEP checks passed; optional self-hosted Windows acceptance was SKIPPED. The PR remains Draft pending complete WP00-A acceptance and review.

PR #289 is a separate code/test slice for the test inventory and duplicate declaration. It is not merged. Its exact-head checks must finish and its static discovery count must reconcile with the CEEP runtime count before acceptance.

## 7. Status and safety

Issue #231 remains IN_PROGRESS. Issue #232 remains gated. This addendum does not claim tenant isolation, exhaustive route acceptance, full Dashboard action acceptance, complete PR review reconciliation, or full project delivery.

No production database mutation, schema migration, secret/credential change, cloud provisioning, deployment, Runner enrollment, Terminal execution, worker code execution, branch creation by a worker, PR creation by a worker, or autonomous merge was performed.

Continue to treat UNKNOWN, BLOCKED, SKIPPED, stale-SHA evidence and missing logs as non-PASS.
