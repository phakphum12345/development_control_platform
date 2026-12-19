# WP00-A — Route-to-Test Function Crosswalk (2026-12-05)

**Source baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`  
**Gateway:** `tools/cloud_gateway/server.py` blob `91849151083f66ed2b611270f18ce5a34869c98a`  
**Local Auth Proxy:** `tools/local_auth_proxy.py` blob `23fd3e72c197a36b48bd9d103c968978af770358`  
**Purpose:** Expand high-risk route-family references into exact test-function anchors and record what those tests do not establish. This is a focused crosswalk, not an exhaustive route-to-test acceptance matrix.

## 1. Exact test-function anchors

### Artifact download — Gateway GET lines 592–621; Proxy GET lines 614–624

Test file `tests/test_cloud_gateway_artifact_download.py`, blob `d19d3234853e25b25e258dcab82879166f878cf2`:

- `test_owner_download_returns_exact_bytes_and_sha256_etag`
- `test_unauthenticated_download_is_denied`
- `test_viewer_role_cannot_download_artifact`
- `test_tampered_artifact_is_not_downloaded`

Proxy tests in `tests/test_local_auth_proxy_project_routes.py`, blob `2d1c1c2de3318e755c1a399e5f707e152cd4107b`:

- `test_artifact_download_streams_binary_bytes_and_sha256_headers`
- `test_artifact_download_requires_authenticated_session`

**Gap:** The inspected artifact suite has no named two-principal/cross-owner parent-job denial test. Integrity/ETag, authenticated session and role denial do not prove that the caller owns the parent Job or belongs to its tenant before bytes are streamed. This is the concrete test gap handed to WSP-02/03/04 (#233–#235).

### Jobs, leases, checkpoints and recovery — Gateway GET/POST lines 446–541 and 1261–1410

Test file `tests/test_cloud_gateway_job_control.py`, blob `01d6121c785f88084cd4136a95162baa975110a0`:

- `test_idempotent_create_and_event`
- `test_conflicting_idempotency_and_invalid_payload`
- `test_claim_heartbeat_logs_and_finish`
- `test_cancel_queued_and_running`
- `test_expired_lease_is_requeued_and_old_worker_is_fenced`
- `test_expired_worker_lease_retries_are_bounded`
- `test_checkpoint_is_monotonic_idempotent_and_lease_bound`
- `test_unsafe_or_missing_checkpoint_requires_owner_reconciliation`
- `test_expired_lease_does_not_replay_tampered_checkpoint`
- `test_expired_lease_treats_corrupt_checkpoint_json_as_unknown`
- `test_expired_lease_does_not_replay_oversized_checkpoint`
- `test_expired_lease_rejects_malformed_checkpoint_digest`
- `test_expired_lease_requires_checkpoint_digest_for_replay`
- `test_nonterminal_checkpoint_is_not_automatically_replayed`
- `test_checkpoint_rejects_wrong_worker_and_expired_lease`
- `test_resume_unknown_requires_state_and_attempt_budget`
- `test_concurrent_workers_cannot_claim_the_same_job`
- `test_expired_cancel_request_becomes_cancelled`
- `test_retry_wait_job_can_be_cancelled_before_next_claim`
- `test_worker_ownership_and_missing_job`

**Gap:** These tests cover lifecycle, lease, checkpoint and idempotency properties. They do not establish per-request tenant scoping for dashboard Job list/get/log/event/child-resource reads or caller-to-Job owner matching.

### Runner registry and worker protocol — Gateway GET lines 542–549 and 622–660; POST lines 1411–1550

Test file `tests/test_cloud_gateway_runner_registry.py`, blob `669eb0977adf100592b9016f74cc5db252b13058`:

- `test_register_heartbeat_drain_enable_and_target_capabilities`
- `test_enrollment_records_host_offline_until_agent_starts`
- `test_windows_host_without_windows_toolchain_can_only_claim_verified_targets`
- `test_node_web_only_runner_can_register_and_receive_web_jobs`
- `test_playwright_target_requires_explicit_web_and_browser_capabilities`
- `test_terminal_jobs_require_explicit_terminal_runner_capability`
- `test_stale_runner_is_reported_offline_and_cannot_claim`
- `test_rejects_invalid_worker_capabilities`
- `test_unknown_worker_operations_are_not_silently_accepted`
- `test_ios_target_requires_explicit_ios_capability_on_macos`
- `test_claim_skips_jobs_not_supported_by_runner`

Additional runner/job-bound grant tests in `tests/test_cloud_gateway_runner_terminal_grant.py`, blob `f742cdc43b43679d0cfd5f30c90eb3b5d39196f9`:

- `test_authenticated_runner_consumes_job_bound_grant`
- `test_replay_is_rejected_after_first_consumption`
- `test_runner_cannot_verify_a_grant_for_another_job`
- `test_wrong_runner_credential_is_rejected`
- `test_grant_reference_must_match_queued_job`
- `test_expired_job_lease_is_rejected`

**Gap:** Worker credential and job-lease binding are covered in these named tests; tenant binding of the worker, owning principal and parent Job across the dashboard and runner APIs is not established by these test names or fixtures.

### Infrastructure and gates — Gateway GET lines 550–591; POST lines 1090–1260; DELETE lines 1648–1670

Test file `tests/test_cloud_gateway_infrastructure_api.py`, blob `aa3c001e8ca4a06f209437f5825e37525eb50101`:

- `test_owner_can_create_list_start_stop_and_delete_fake_resource`
- `test_operator_cannot_delete_resource`
- `test_independent_gates_default_off_and_persist`
- `test_gate_enable_requires_owner_confirmation_and_ready_provider`
- `test_gate_changes_are_owner_only_and_csrf_protected`
- `test_unauthenticated_inventory_is_rejected`
- `test_terminal_catalog_and_preview_are_authenticated_and_inert`
- `test_terminal_preview_rejects_arbitrary_command_fields_and_unknown_templates`
- `test_terminal_catalog_denies_unauthenticated_access`
- `test_owner_can_import_inert_pack_and_preview_stays_disabled`
- `test_command_pack_import_is_owner_only_and_rejects_unsafe_pack`
- `test_command_pack_import_requires_same_origin_and_csrf`
- `test_owner_review_is_explicit_audited_and_never_enables_execution`
- `test_command_pack_import_denies_unauthenticated_access`

**Gap:** Role, CSRF, disabled-by-default gates and inert template behavior are covered. The fake-provider lifecycle test is not evidence of live cloud provisioning or cross-tenant infrastructure ownership.

### Document Workflow — Gateway GET lines 352–377; POST lines 1021–1089

Test file `tests/test_document_workflow_gateway.py`, blob `08f85e87a207adeb55d98a507ad0cd7df7ca0820`:

- `test_scope_is_disabled_until_owner_grants_it`
- `test_grant_requires_explicit_confirmation_and_existing_directory`
- `test_proposal_approval_writes_and_verifies_exact_bytes`
- `test_existing_file_requires_current_expected_sha`
- `test_stale_base_is_rejected_before_proposal`
- `test_scope_does_not_allow_other_project_directories`
- `test_revoked_grant_blocks_new_proposals_and_pending_approval`
- `test_approval_is_bound_to_exact_digest_and_confirmation`
- `test_rejects_traversal_hidden_and_unsupported_paths`
- `test_idempotency_key_cannot_be_reused_for_different_content`
- `test_content_limit_is_enforced_before_storage`

**Gap:** Project-directory scope, approval, digest and revocation behavior are covered; project membership-to-tenant authority and cross-tenant project substitution are not demonstrated by this function inventory.

### Local Auth Proxy route boundary — Proxy GET lines 547–710; POST lines 711–905; DELETE lines 906–937

Test file `tests/test_local_auth_proxy_project_routes.py`, blob `2d1c1c2de3318e755c1a399e5f707e152cd4107b`:

- `test_options_and_unsupported_methods_have_explicit_boundary`
- `test_rejects_encoded_path_separators_and_duplicate_query_keys`
- `test_allows_only_project_collection_root_and_uuid_reads`
- `test_rejects_unapproved_project_api_paths`
- `test_artifact_download_streams_binary_bytes_and_sha256_headers`
- `test_artifact_download_requires_authenticated_session`
- `test_allows_bounded_dashboard_job_artifact_runner_and_terminal_reads`
- `test_rejects_unbounded_or_unapproved_dashboard_read_routes`
- `test_forwards_only_csrf_protected_local_runner_drain_and_enable`
- `test_local_runner_controls_require_session_csrf_and_empty_payload`
- `test_forwards_cloud_runner_create_idempotency_key`
- `test_forwards_owner_resume_unknown_job_through_authenticated_proxy`
- `test_unknown_job_resume_requires_session_csrf_and_exact_route`
- `test_forwards_owner_job_cancellation_through_authenticated_proxy`
- `test_job_cancellation_requires_session_csrf_and_exact_empty_request`
- `test_forwards_csrf_protected_terminal_studio_actions`
- `test_terminal_studio_mutations_require_session_csrf_and_exact_routes`
- `test_forwards_fake_infrastructure_create_lifecycle_and_delete`
- `test_infrastructure_mutations_require_session_csrf_and_exact_routes`
- `test_dashboard_job_reads_require_authenticated_session`
- `test_requires_authenticated_owner_session`

Additional Proxy session/auth tests in `tests/test_local_auth_proxy.py`, blob `b4dab5969831fa74d1fa2e7aef2f937e2e7c6746`:

- `test_full_login_gateway_session_logout_flow`
- `test_origin_and_csrf_protections_fail_closed`
- `test_unknown_api_route_remains_denied`
- `test_recon_reads_require_owner_session_and_use_gateway_proxy`

**Gap:** These tests establish a bounded Proxy allowlist, path normalization and session/CSRF boundaries. They do not replace Gateway object-level tenant/owner checks and do not prove two-principal cross-tenant denial.

## 2. Test coverage interpretation

- This crosswalk records exact function names found by AST/text inspection at the baseline SHA. It does not itself execute those tests.
- Full-suite exact-head evidence is recorded separately in [WP00-A Test Collection and Workflow Evidence](DCP-WP00A-TEST-COLLECTION-WORKFLOW-EVIDENCE-2026-12-05.md).
- “No named cross-tenant test found” is limited to the enumerated files/functions. It is not a claim that no such test exists anywhere in the repository.
- A passing test that exercises a role denial, session denial, malformed path or wrong worker is not a substitute for a two-tenant/two-principal HTTP test asserting non-disclosure and no side effects.
- Issue #233 owns tenant fields, scoped store APIs and migrations; #234 owns Gateway/Proxy route integration; #235 owns adversarial two-tenant HTTP coverage. This crosswalk hands evidence to those existing owners and creates no duplicate remediation scope.

## 3. Next acceptance work

1. Enumerate every concrete GET/POST/DELETE path and branch in Gateway and Proxy, including query/body variants and all early-return branches.
2. Add test fixture identity to each mapped function: principal, tenant, role, resource owner, resource tenant, session and worker credential.
3. Mark each test assertion for status, response body non-disclosure, database unchanged, audit event and idempotency/replay behavior.
4. Trace each route to the exact store query and transaction. A parent-resource lookup is required before streaming child artifact/preview data.
5. Reconcile OpenAPI operations with actual handlers and runtime HTTP tests, including the existing GET `/v1/runners/{id}` route (#266).

**Gate:** Issue #231 remains IN_PROGRESS. No runtime code, schema, database, credentials, secrets, cloud, deployment, runner enrollment, Terminal execution or production data was changed.


## Current-main correction — 2026-12-19 (historical baseline retained)

This document remains a function-name crosswalk for its recorded 2026-12-05 baseline; the earlier “next acceptance work” and source gaps below must not be read as current-main findings without rechecking current source. The following WSP-03 changes have since merged:

- PR #350/#351 added tenant-scoped artifact and job read audit; PR #359/#362/#365 expanded audit-before-mutation coverage for Infrastructure, gates/templates, Runner and Cloud Runner, plus OIDC job submission.
- PR #369 added the canonical tenant repository grant store and transactional submission reservations. PR #371 integrated tenant-admin grant routes and OIDC job submission against a verified GitHub App repository identity plus an action-specific tenant grant.
- PR #373 adds the missing OIDC tenant-scoped `GET /api/jobs/{job_id}/events` route with parent-owner lookup, non-disclosing denial, audit-before-read and audit-outage protection. It remains an open PR until exact-head CI and post-merge verification pass.
- `tests/test_cloud_gateway_proxy_authorization.py` now contains current tenant/job/artifact/grant HTTP cases; `tests/test_cloud_gateway_tenant_repository_grants.py` contains grant-store migration, role, audit, reservation and revocation-race tests. These slices reduce earlier gaps but do not represent the complete #235 route-to-test acceptance matrix.

Remaining acceptance belongs to existing Issues #234–#236 and #239: enumerate every protected route/method and early-return path; add two-tenant substitution/no-side-effect assertions where absent; serialize membership/grant revocation with job/worker/artifact operations; verify Runner-side current grant and lease-generation enforcement. Do not close #234/#235/#236 based only on merged PRs or green CI. OIDC Document Workflow and Local Project routes remain fail-closed until canonical tenant/project ownership is implemented; platform-scoped infrastructure/cloud/runner controls are not evidence of tenant-owned resource access.

Safety remains unchanged: no live identity DB migration, production grant creation, credential change, Runner enrollment, Terminal execution, cloud provisioning or deployment is enabled by these code changes.


## Current-main test-function crosswalk — 2026-12-19

**Verified current main:** `main@d99a0f4a9dca1a2dbdd011794a2a563ebb956468`  
**Tree:** `4c170bc8790a4a645c82fe92ed05ec0943d4c30f`

The crosswalk above remains an historical 2026-12-05 snapshot. This section adds concrete test anchors from files present on the current-main tree; it does not retroactively validate older line numbers or expand test assertions beyond what the named functions perform.

### Merged test anchors

**Tenant artifact HTTP download — PR #376**

File: `tests/test_cloud_gateway_tenant_artifact_download.py` (blob `54df18a2a07cf7e5a0af0ad4260b7d92db1de4f5`):
- `test_tenant_owner_downloads_own_artifact_with_audited_parent_ownership`
- `test_foreign_tenant_artifact_get_is_hidden_before_blob_open_even_with_forged_selectors`
- `test_foreign_tenant_head_and_range_download_are_denied_before_blob_open`
- `test_range_request_for_owned_artifact_returns_only_requested_bytes`
- `test_authorization_audit_outage_fails_before_opening_owned_artifact`

These prove the listed download paths only. Upload authorization, preview-cookie substitution, stream cancellation after open and other protected route families remain separate.

**OIDC tenant selector substitution — PR #377**

File: `tests/test_cloud_gateway_tenant_selector_substitution.py` (blob `a3ad350174f428612bac49eab65cf52e7fc0036d`):
- `test_job_collection_ignores_forged_scope_headers_and_query_selectors`
- `test_foreign_job_logs_ignore_forged_owner_and_scope_selectors`

The follow-up detail/logs/events test expansion is PR #380 and is not part of this current-main baseline.

**Runner execution authority denial — PR #378**

File: `tests/test_cloud_gateway_job_control.py` (blob `f26283b947165195b13da21cd6767165fb45cc61`):
- `test_runner_claim_is_platform_only_without_tenant_execution_grant`
- `test_tenant_job_lease_mutations_fail_closed_without_execution_grant`
- `test_tenant_job_ownership_scopes_get_list_count_and_idempotency`
- `test_tenant_child_events_logs_and_orphans_fail_closed`
- `test_tenant_scoped_search_pagination_and_cancel`

File: `tests/test_runner_agent_gateway_e2e.py` (blob `807363e6c5c26e7a68f9ea62f3baf6f42f61b8c4`):
- `test_tenant_job_requires_execution_grant_before_runner_claim_or_writes`

These demonstrate fail-closed denial without a separate execution grant. They are not positive tenant Runner execution acceptance.

**WSP-05 concurrency and terminal-state races — PR #379**

File: `tests/test_cloud_gateway_job_concurrency.py` (blob `6e6a54333cd9f6e9a34ff5a2c2fedf8e71122f48`):
- `test_inflight_artifact_upload_cannot_publish_after_lease_reclaim`
- `test_cancel_vs_success_race_has_one_terminal_authority`

The first test forces a lease expiration/reclaim while an artifact stream is in flight and asserts the stale generation cannot publish; the second races cancellation against success and asserts one terminal authority/event. These are two bounded #236 race cases, not full revocation/role/heartbeat/document-grant/migration acceptance.

**Single-database SQLite recovery — PR #381**

File: `tests/test_dcp_store_backup.py` (blob `485a3471dc7794c2b9971dcd4c0f3201fc1f8f9b`):
- `test_backup_is_verified_and_restore_rehearsal_passes`
- `test_backup_api_captures_uncheckpointed_wal_data`
- `test_existing_destination_is_never_overwritten`
- `test_interrupted_online_backup_removes_partial_output_and_preserves_source`
- `test_corrupt_backup_is_rejected_and_exclusive_output_is_removed`
- `test_failed_isolated_restore_rehearsal_discards_verified_backup`
- `test_restore_verified_backup_to_new_location_and_preserves_backup`
- `test_restore_refuses_existing_destination_without_overwriting`
- `test_restore_rejects_backup_that_no_longer_matches_manifest`
- `test_interrupted_restore_removes_only_partial_new_destination`
- `test_cli_restores_verified_backup_to_new_location`
- `test_restore_publication_race_never_overwrites_new_destination`

This proves local single-database backup/restore behavior against disposable SQLite files. It is not multi-store disaster-recovery acceptance.

**WSP-04 foreign-job selector substitution — merged PR #380**

File: `tests/test_cloud_gateway_tenant_selector_substitution.py` (blob `bd75d59510244caa1d372163e4e5cb277763fca5`):
- `test_job_collection_ignores_forged_scope_headers_and_query_selectors`
- `test_foreign_job_logs_ignore_forged_owner_and_scope_selectors`
- `test_foreign_job_events_ignore_forged_owner_and_scope_selectors`
- `test_foreign_job_detail_ignores_forged_owner_and_scope_selectors`
- `test_foreign_job_previews_ignore_forged_owner_and_scope_selectors`

Foreign-owner tenant/principal selectors are submitted alongside forged headers while retaining the real signed caller. The route tests assert non-disclosing 404 responses, no child-log/event query or Preview manager calls, unchanged foreign-job state and deny audits attributed to the signed caller. This is a bounded read-route slice; it does not finish the full #235 matrix.

**WSP-05 cross-tenant idempotency races — merged PR #384**

File: `tests/test_cloud_gateway_job_control.py` (blob `828873486f703da26b37c1ac30b597b6a060117c`):
- `test_concurrent_cross_tenant_idempotency_keys_are_isolated`

The test submits the same idempotency key concurrently for two different tenants using separate `JobStore` instances over one SQLite database, asserting distinct jobs and owner-scoped results. A second barrier phase repeats the same-tenant request through separate instances and asserts exactly one job row / one shared job ID. This is a bounded store-level race proof, not full HTTP idempotency or complete #236 acceptance.

### Open, not-yet-merged candidate coverage

- PR #374 adds bounded Worker Phase 1 retry/recovery/cancellation/audit-chain tests. It remains dry-run only and still requires the Issue #327-specific security review.
**Artifact download session/membership revalidation — merged PR #382**

File: `tests/test_cloud_gateway_proxy_authorization.py` (blob `8f399ac9a3858a25eae76297fc0fc3cfa4af1658`):
- `test_oidc_artifact_download_denies_foreign_parent_before_open`
- `test_oidc_artifact_download_rechecks_membership_after_metadata_before_open`
- `test_oidc_artifact_download_fails_closed_when_revalidation_store_unavailable`
- `test_oidc_artifact_download_denies_when_membership_role_changes_before_open`
- `test_oidc_artifact_download_fails_closed_when_session_store_result_is_malformed`
- `test_oidc_artifact_download_allows_owned_parent_job`

The route re-reads canonical session and membership/role binding after metadata and parent ownership resolution and before opening blob bytes. Revocation or a changed binding before that point denies access; unavailable or malformed session revalidation fails closed. A request already past the open boundary is not claimed to be cancellable mid-stream by this slice.



- **PR #385** (`df78fae67a8ee0566a564ab2dc0a041914b9d848`) adds `test_heartbeat_cannot_revive_lease_recovered_by_concurrent_expiry` in `tests/test_cloud_gateway_job_control.py` (blob `5e27739e269753cbb4bf6705ce48e8d6dd7083f5`). It pauses a heartbeat after its pre-expiry timestamp, recovers the lease through an independent store connection after expiry, then asserts the late heartbeat cannot revive state or append an event. Exact-head CI remains pending.
- **PR #386** (`b0e4c1431c381a405ecefc7ed278394652db358f`) adds tenant-scoped OIDC preview stop. Tests in `tests/test_cloud_gateway_proxy_authorization.py` (blob `5fbcdb036bb95ea8067da0d7f899221152cec0ae`) cover owned preview stop, foreign-job denial without stop side effects, missing stop capability, session-store outage, audit-store outage and membership revocation after ingress. The route changes in `tools/cloud_gateway/server.py` and capability map in `tools/cloud_gateway/tenant_authorization.py` are proposed, not yet current-main behavior. Exact-head CI/review remains pending.

### Evidence interpretation

1. Exact test names are traceability anchors, not a substitute for reading assertions or running them on the current exact SHA.
2. PR CI is not post-merge evidence; post-merge workflows must be checked against the resulting main SHA.
3. Skipped optional self-hosted Windows checks are UNKNOWN, not PASS; hosted Windows CI does not replace supported target-host evidence.
4. Any route without matching two-principal/resource-owner negative tests, non-disclosing response, no-side-effect assertion and expected audit remains UNKNOWN.
5. Issues #234–#236, #239, #243 and final acceptance #246 remain open; this crosswalk does not close them.


## Current-main verification refresh — 2026-12-19

Verified current-main SHA: `d99a0f4a9dca1a2dbdd011794a2a563ebb956468`. The artifact membership/session revalidation function anchors above are present at this exact main tree. PR #384 merged as `d99a0f4a9dca1a2dbdd011794a2a563ebb956468`; the exact current-main test anchor and blob are recorded above. PR #380 is merged at `31c1a813776bc2f57a72d5f4fe60f95874808bdc`; all seven required checks passed after a targeted retry of its infrastructure-only Windows checkout failure. Post-merge workflows are pending. PR #374 remains subject to the separate Issue #327 security review. PR #385 and #386 remain open until exact-head required checks, applicable review, merge and post-merge verification are complete.


## Current-main status refresh after PR #389 — 2026-12-19

**Main SHA:** `f458d771b1ee526d7027a1b0abb9ccb104b79c19`  
**Main tree:** `e55ca3605701ecdde66f627aa64ef44a908fa381`

The test anchors above are now interpreted against the latest main tree. The #385 heartbeat/lease-expiry test and #386 Preview-stop authorization tests have both merged; earlier candidate wording is historical. PR #387 remains unmerged and pending exact-head CI/review. PR #389 is a VRAM documentation-only merge and did not change the listed Gateway authorization implementations or tests.

The current crosswalk is still a bounded inventory, not complete acceptance: #234–#236 remain open for untested route families, the full two-tenant negative matrix, revocation-vs-write/download/stream races, audit/no-side-effect assertions, and restart/migration races. PR #383 contains no runtime authorization change. Post-merge verification of the current main SHA must be recorded independently from pre-merge PR checks.
