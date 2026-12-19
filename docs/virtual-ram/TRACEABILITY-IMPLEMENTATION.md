# Virtual RAM Current-Main Implementation Traceability

**Baseline:** `main@a50966e5474556780bf164f0c0b61ef4238b1dc1`  
**Snapshot:** 2026-12-19  
**Authority:** DCP owns the canonical VRAM Core and policy. This register reports repository evidence, not permission to probe or mutate a host.

## 1. Current implementation map

| Requirement | Current-main implementation | Test evidence | Issue / acceptance state |
|---|---|---|---|
| Strict versioned config and typed Core | `schemas/virtual-ram-config.schema.json`; `tools/virtual_ram/contract.py` | `tests/test_virtual_ram_contract.py`, `tests/test_virtual_ram_schema.py` | #301 CLOSED; contract slice only |
| Isolated configuration persistence, revision history, Custom presets, backup/restore and rollback | `tools/virtual_ram/repository.py` | `tests/test_virtual_ram_repository.py` | #302 CLOSED; config-only repository, not operational database recovery |
| Read-only Linux/Windows capability evidence with host-identifier minimization | `tools/virtual_ram/discovery.py` | `tests/test_virtual_ram_discovery.py` (injected telemetry, aggregate-only swap/ZRAM evidence, no process/filesystem mutation APIs) | #303 OPEN; source/test hardening present, named safe-host acceptance and permission/data-minimization review remain separate and are not claimed |
| Deterministic pure preview | `tools/virtual_ram/preview.py` | `tests/test_virtual_ram_preview.py` | #304 CLOSED; preview has no apply actions or host side effects |
| Signed capability evidence and anti-forgery verification | `tools/virtual_ram/evidence_trust.py`; `build_preview_from_envelopes` in `preview.py` | `tests/test_virtual_ram_evidence_trust.py`; envelope, replay, stale, wrong-scope and tamper cases in `tests/test_virtual_ram_preview.py` | #330 OPEN; implementation foundation exists, deployment trust lifecycle and dependent acceptance remain gated |
| Managed collector enrollment, key rotation/revocation and shared replay | No accepted managed lifecycle/shared replay service identified in this source slice | Required synthetic multi-instance/revocation tests not yet evidenced | #332 OPEN; do not provision keys or enroll remote collectors |
| Authenticated API, Dashboard and Research OS integration | Existing Gateway/identity/audit/Research OS boundaries are prerequisites; no accepted VRAM shared-route integration is established by the files above | Must be mapped to current route/permission/audit tests | #232, #234, #245 and #242 remain independent gates |
| Host apply operations | Not part of the configuration-only MVP | No apply acceptance claimed | OUT OF SCOPE; requires a separate explicitly approved work package |

## 2. Exact test anchors

### Discovery — `tests/test_virtual_ram_discovery.py`
- `test_linux_discovery_reports_typed_memory_zram_swap_and_pressure_evidence`
- `test_linux_absence_is_unavailable_but_missing_evidence_is_unknown`
- `test_linux_malformed_or_non_finite_pressure_fails_closed`
- `test_windows_discovery_uses_injected_status_and_labels_pagefile_as_estimate`
- `test_windows_missing_or_invalid_status_returns_unknown_not_guessed_support`
- `test_evidence_rejects_invalid_state_and_mutable_identity_fields`
- `test_linux_evidence_does_not_disclose_swap_paths_or_device_names`
- `test_discovery_does_not_invoke_process_or_filesystem_mutation_apis`

The Windows and Linux tests use injected fixtures/readers. Linux evidence exports aggregate counts and byte totals, not host swap paths or device names. A mocked test asserts that discovery does not invoke process creation or filesystem mutation APIs. These tests do not establish that probes were executed on a named supported target host.

### Evidence trust — `tests/test_virtual_ram_evidence_trust.py`
- `test_valid_envelope_returns_verifier_marked_evidence`
- `test_nested_evidence_mutation_after_verification_invalidates_trust`
- `test_plain_dataclass_is_not_verified`
- `test_payload_tampering_fails_signature`
- `test_unknown_key_and_invalid_signature_fail`
- `test_collector_version_is_bound_to_enrollment`
- `test_unknown_capability_and_oversized_envelope_fail`
- `test_cross_tenant_device_and_platform_fail`
- `test_replay_nonce_fails`
- `test_stale_and_future_timestamps_fail`
- `test_unknown_fields_and_schema_downgrade_fail`
- `test_replay_registry_capacity_fails_closed`
- `test_replay_is_still_rejected_at_exact_freshness_boundary`
- `test_expired_replay_entries_are_pruned`
- `test_short_key_and_untyped_signing_input_fail`

The current verifier uses an in-memory trust-anchor mapping and a bounded process-local nonce registry. These are not a multi-instance enrollment/key-management solution.

### Preview — `tests/test_virtual_ram_preview.py`
- `test_identical_inputs_are_byte_stable_and_side_effect_free`
- `test_evidence_order_does_not_change_preview`
- `test_stale_config_revision_blocks_preview`
- `test_missing_unknown_unavailable_stale_and_future_evidence_fail_closed`
- `test_available_is_detected_only_not_compatible_or_active`
- `test_automatic_scheduled_and_adaptive_modes_remain_inert`
- `test_unverified_and_duplicate_evidence_are_rejected`
- `test_nested_verified_evidence_mutation_is_rejected_before_preview`
- `test_envelope_preview_requires_verifier_and_records_provenance`
- `test_envelope_preview_fails_closed_without_trust_anchor`
- `test_evidence_from_different_devices_cannot_be_mixed`
- `test_caller_supplied_authority_fields_are_rejected`
- `test_naive_timestamps_and_invalid_limits_are_rejected`
- `test_input_values_are_not_mutated`

### Config repository — `tests/test_virtual_ram_repository.py`
- `test_save_and_load_round_trip_with_digest_verification`
- `test_stale_revision_is_rejected_without_overwriting_current_value`
- `test_two_concurrent_writers_cannot_both_commit_same_revision`
- `test_history_is_bounded_and_rollback_creates_a_new_revision`
- `test_named_custom_presets_round_trip_without_changing_active_config`
- `test_preset_name_is_bounded_and_rejects_path_like_values`
- `test_repository_database_is_owner_only_on_posix` (new and reopened source database mode `0600`)
- `test_backup_and_restore_preserve_config_history_presets_and_integrity`
- `test_backup_and_restored_database_keep_owner_only_permissions` (POSIX mode `0600`)
- `test_backup_refuses_overwrite_and_repository_self_target`
- `test_restore_refuses_existing_target_and_invalid_or_corrupt_backup`
- `test_tampered_configuration_digest_fails_closed_on_read_and_backup`
- `test_backup_rejects_unexpected_database_objects`
- `test_repository_rejects_symlinked_parent_directory`
- `test_backup_and_restore_reject_symlinked_paths`
- `test_database_contains_only_vram_configuration_domains`

## 3. Security and authority limits

- `CapabilityEvidence` is not itself trusted. Preview accepts verifier-produced `VerifiedCapabilityEvidence`; the envelope entry point verifies signature, trust-anchor binding, scope, timestamp and replay before preview.
- The in-process verification marker and nested-payload digest are defense in depth, not a sandbox against arbitrary code execution in the same process.
- The trust-anchor mapping and nonce registry are process-local. #332 owns the managed key lifecycle and atomic shared replay guard.
- Discovery reads OS telemetry only. The DCP server must not execute host commands; no privilege escalation, package/service change, kernel operation or memory setting change is permitted.
- Unknown, missing, malformed, unsupported or stale evidence must remain UNKNOWN/BLOCKED; no support is inferred.
- A selected capability, detected capability or successful preview does not mean compatibility, activation, approval or application.
- No production secrets, key provisioning, remote collector enrollment, live migration or actual host probing is authorized by this documentation update.

## 4. Remaining acceptance sequence

1. Keep #303 open until source review and separately authorized Windows/Linux platform acceptance evidence exist. Do not run probes on the user's personal machines.
2. Keep #330 open until the current implementation is reconciled against the issue, #303 dependencies are satisfied, and independent security review/exact-head CI/post-merge evidence is recorded.
3. Implement #332 only against approved identity, secret custody, audit and operations contracts (#232/#234/#243/#245); prove atomic shared replay and key lifecycle with synthetic multi-instance tests.
4. Keep API, Dashboard and Research OS integration separately gated; do not infer these from the Core modules.
5. Do not create a host-apply path from the configuration-only MVP.

## 5. Status

- Contract #301: CLOSED.
- Config repository #302: CLOSED.
- Discovery #303: OPEN — implementation source and mocked tests exist; platform acceptance remains incomplete.
- Preview #304: CLOSED.
- Evidence provenance #330: OPEN — implementation foundation exists; deployment trust lifecycle and dependent acceptance remain.
- Managed collector lifecycle #332: OPEN — not accepted.

This is a current-main evidence reconciliation. It does not close any open issue or claim product/release readiness.
