# Repository Assurance Bridge v1

- Status: proposed, read-only pilot contract.
- Contract: `REPOSITORY_ASSURANCE_BRIDGE_V1`.
- Owners: DCP owns execution lifecycle; Drive-letter owns assurance interpretation and evidence normalization; each product repository owns its source, PR and CI truth.

## 1. Purpose and non-goals

The bridge correlates external repository identity, exact source revision and GitHub Actions outcomes without merging the three repositories into one system.

Version 1 is read-only. It consumes a fully paginated GitHub Actions snapshot and emits a deterministic evidence envelope. It does not create or claim DCP jobs, execute external code, access a developer workstation, run arbitrary shell commands, approve PRs, merge branches, change Calendar data, or grant authority.

## 2. Canonical ownership

| Concern | Canonical owner | Bridge rule |
|---|---|---|
| Product source, PRs, reviews and workflow runs | The individual GitHub repository (e.g. phakphum-calendar) | Preserve exact repository, PR and commit identities. |
| Assurance controls, evidence semantics and regression interpretation | Drive-letter / AEOS | Normalize evidence; never turn missing or stale evidence into PASS. |
| Job state, attempts, idempotency, worker ownership and lease fencing | DCP JobStore | Do not add a second queue, lease service or execution ledger. |
| External command execution | Explicit DCP typed Runner profile plus its existing authorization gates | Not enabled by this bridge. |

The bridge is a correlation contract, not a new authority store.

## 3. Version 1 envelope

The normalized envelope is:

```json
{
  "schema": "REPOSITORY_ASSURANCE_BRIDGE_V1",
  "repository_full_name": "owner/repository",
  "source_sha": "40-character-lowercase-git-sha",
  "event": "pull_request",
  "complete_snapshot": true,
  "required_workflows": [
    {"workflow_id": 123, "name": "Build"},
    {"workflow_id": 456, "name": "Test"}
  ],
  "missing_required_workflows": [],
  "workflow_results": [
    {
      "workflow_id": 123,
      "name": "Build",
      "run_id": 456,
      "run_number": 12,
      "run_attempt": 1,
      "event": "pull_request",
      "head_sha": "40-character-lowercase-git-sha",
      "status": "completed",
      "conclusion": "success",
      "result": "PASS"
    }
  ],
  "status": "PASS",
  "evidence_id": "sha256-of-canonical-envelope-before-evidence_id"
}
```

The actual workflow_results array contains one latest observed run for each required workflow. Workflow selection is ordered by run_number, run_attempt and run_id. The adapter does not copy logs, artifacts, secrets, environment variables or arbitrary URLs into the envelope.

## 4. Required evidence rules

1. `repository_full_name` must identify one owner/repository; `source_sha` must be a full 40-character Git SHA.
2. Each evaluation is scoped to one explicit GitHub event (`push`, `pull_request`, etc.). Runs from another event cannot satisfy or mask the requested event.
3. Every selected workflow run must have the exact expected `head_sha`. A newer run on another SHA is STALE; an older successful run cannot mask it.
4. `required_workflows` is an explicit policy input pinned by stable GitHub `workflow_id` plus display name. Matching by display name alone is not sufficient, and the policy must not be inferred from whichever runs happened to be returned.
5. `complete_snapshot=true` is allowed only after the collector has read every page from the GitHub API. A first-page-only response is incomplete.
6. Every required workflow must be present. Missing workflows produce INSUFFICIENT_EVIDENCE.
7. A required workflow is PASS only when its latest selected run is completed with conclusion success.
8. Failure, cancellation, timeout or action-required produces FAIL. Queued/running work produces PENDING. Skipped remains SKIPPED. Unknown or neutral conclusions cannot become PASS.
9. The aggregate status is one of PASS, FAIL, PENDING, SKIPPED, STALE, UNKNOWN or INSUFFICIENT_EVIDENCE. No default-to-PASS behavior is permitted.
10. `evidence_id` is a deterministic SHA-256 content identifier, not a signature, identity proof or certification.

## 5. DCP mapping

- A read-only evidence observation does not create a DCP job. DCP validates incoming envelopes with `tools/repository_assurance_contract.py` before consuming them; this validator checks the schema, repository, exact SHA/event, stable workflow IDs, aggregate status and content digest without I/O or persistence.
- If a later, separately approved operation needs execution, DCP JobStore remains the only job lifecycle authority. It owns idempotency, attempts, worker identity and monotonically increasing `lease_generation`.
- Every worker mutation and artifact publication remains fenced by the current JobStore lease. The bridge must not bypass `lease_guard`.
- The existing Runner is a typed executor, not a general shell. Flutter targets are implemented; Laravel/Pest SQLite and MySQL profiles are future work and must be introduced with their own allowlist, permissions, resource limits and tests.
- No bridge status grants execution permission, approval, merge permission or access to local files.

## 6. Calendar pilot

For `phakphum12345/phakphum-calendar`, the pilot reads only GitHub Actions results bound to the exact main or PR head SHA. Calendar remains the source of truth for parser, Schedule, journal and Calendar provider behavior. A green workflow set is CI evidence only; it does not prove a real workbook import, live Google OAuth, provider write/read-back, deployed Laravel acceptance or device delivery.

PR #359 remains governed by its own Draft status and full acceptance protocol. The bridge cannot mark it ready or merge it.

## 7. Security and trust boundary

- The collector must use an authorized read-only GitHub connection and bind the requested repository and SHA to the returned snapshot.
- The AEOS adapter performs deterministic validation only. It has no network access, credential access, subprocess execution or write capability.
- The adapter's digest detects content identity changes but does not authenticate the collector. Collector identity, API response provenance and independent verification remain separate evidence.
- Never put tokens, secrets, private workflow logs or raw environment values in this envelope.
- Unknown, stale, partial or conflicting evidence remains non-PASS and must be investigated.

## 8. Acceptance gates

- Unit tests cover exact-SHA success, partial pagination, missing required workflows, stale latest runs, failures, pending, skipped, malformed status, duplicate IDs, invalid SHA and deterministic digest.
- Drive-letter PR exact-head CI must pass.
- DCP contract/documentation PR exact-head CI must pass.
- A Calendar pilot observation must cite repository, exact SHA, required workflow policy and complete pagination evidence. No Calendar source change is required for the read-only pilot.
- Independent review must confirm that no second queue, shell bypass, authority escalation or product-source mutation was introduced.

Passing these gates qualifies the bridge contract and adapter for read-only pilot use only. It does not certify production execution or product E2E completion.
