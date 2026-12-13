"""Read-only consumer validation for Repository Assurance Bridge v1 envelopes."""
from __future__ import annotations
import hashlib
import json
import re
from typing import Any

SCHEMA = "REPOSITORY_ASSURANCE_BRIDGE_V1"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
REPOSITORY_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
RUN_STATUSES = {"requested", "waiting", "pending", "queued", "in_progress", "completed"}
CONCLUSIONS = {"success", "failure", "cancelled", "skipped", "timed_out", "action_required", "neutral", "stale"}
CONCLUSION_RESULTS = {
    "success": "PASS", "failure": "FAIL", "cancelled": "FAIL",
    "timed_out": "FAIL", "action_required": "FAIL", "skipped": "SKIPPED",
    "stale": "STALE", "neutral": "INSUFFICIENT_EVIDENCE",
}
TOP_LEVEL_FIELDS = {
    "schema", "repository_full_name", "source_sha", "event", "complete_snapshot",
    "required_workflows", "missing_required_workflows", "workflow_results",
    "status", "evidence_id",
}
WORKFLOW_FIELDS = {
    "workflow_id", "name", "run_id", "run_number", "run_attempt", "event",
    "head_sha", "status", "conclusion", "result",
}


class AssuranceContractError(ValueError):
    """An external assurance envelope violates the versioned trust contract."""


def _text(value: Any, field: str, maximum: int = 200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise AssuranceContractError(f"invalid_{field}")
    return value.strip()


def _positive(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise AssuranceContractError(f"invalid_{field}")
    return value


def _policy_list(value: Any, field: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise AssuranceContractError(f"{field}_must_be_array")
    output = []
    for item in value:
        if not isinstance(item, dict) or set(item) != {"workflow_id", "name"}:
            raise AssuranceContractError(f"invalid_{field}_entry")
        output.append({
            "workflow_id": _positive(item.get("workflow_id"), f"{field}_workflow_id"),
            "name": _text(item.get("name"), f"{field}_workflow_name"),
        })
    ids = [item["workflow_id"] for item in output]
    if len(set(ids)) != len(ids):
        raise AssuranceContractError(f"duplicate_{field}_workflow_id")
    return output


def _run_result(item: dict[str, Any], expected_sha: str, expected_event: str) -> str:
    if set(item) != WORKFLOW_FIELDS:
        raise AssuranceContractError("invalid_workflow_result_fields")
    _positive(item.get("workflow_id"), "workflow_id")
    _text(item.get("name"), "workflow_name")
    _positive(item.get("run_id"), "run_id")
    _positive(item.get("run_number"), "run_number")
    _positive(item.get("run_attempt"), "run_attempt")
    event = _text(item.get("event"), "workflow_event", 64)
    if event != expected_event:
        raise AssuranceContractError("workflow_event_mismatch")
    head_sha = item.get("head_sha")
    if not isinstance(head_sha, str) or not SHA_RE.fullmatch(head_sha):
        raise AssuranceContractError("invalid_workflow_head_sha")
    status = _text(item.get("status"), "workflow_status", 32).lower()
    if status not in RUN_STATUSES:
        raise AssuranceContractError("unknown_workflow_status")
    conclusion = item.get("conclusion")
    if conclusion is not None:
        if not isinstance(conclusion, str) or conclusion.lower() not in CONCLUSIONS:
            raise AssuranceContractError("unknown_workflow_conclusion")
        conclusion = conclusion.lower()
    if head_sha != expected_sha:
        computed = "STALE"
    elif status != "completed":
        computed = "PENDING"
    elif conclusion is None:
        computed = "UNKNOWN"
    else:
        computed = CONCLUSION_RESULTS[conclusion]
    if item.get("result") != computed:
        raise AssuranceContractError("workflow_result_mismatch")
    return computed


def validate_assurance_envelope(
    envelope: Any, *, expected_repository: str, expected_sha: str, expected_event: str,
) -> dict[str, Any]:
    """Validate a Drive-letter envelope before DCP consumes its evidence.

    This function has no I/O, persistence, network or execution side effects.
    It verifies the envelope digest and recomputes status from the pinned
    workflow IDs, event, source SHA and complete-snapshot declaration.
    """
    repository = _text(expected_repository, "expected_repository")
    if not REPOSITORY_RE.fullmatch(repository) or any(part in {".", ".."} for part in repository.split("/")):
        raise AssuranceContractError("invalid_expected_repository")
    sha = expected_sha
    if not isinstance(sha, str) or not SHA_RE.fullmatch(sha):
        raise AssuranceContractError("invalid_expected_sha")
    event = _text(expected_event, "expected_event", 64)
    if not isinstance(envelope, dict) or set(envelope) != TOP_LEVEL_FIELDS:
        raise AssuranceContractError("invalid_envelope_fields")
    if envelope.get("schema") != SCHEMA:
        raise AssuranceContractError("unsupported_schema")
    if envelope.get("repository_full_name") != repository:
        raise AssuranceContractError("repository_mismatch")
    if envelope.get("source_sha") != sha:
        raise AssuranceContractError("source_sha_mismatch")
    if envelope.get("event") != event:
        raise AssuranceContractError("event_mismatch")
    complete = envelope.get("complete_snapshot")
    if not isinstance(complete, bool):
        raise AssuranceContractError("invalid_complete_snapshot")

    required = _policy_list(envelope.get("required_workflows"), "required")
    if not required:
        raise AssuranceContractError("required_workflows_must_be_nonempty")
    missing = _policy_list(envelope.get("missing_required_workflows"), "missing")
    required_by_id = {item["workflow_id"]: item for item in required}

    results = envelope.get("workflow_results")
    if not isinstance(results, list):
        raise AssuranceContractError("workflow_results_must_be_array")
    seen_workflows: set[int] = set()
    seen_runs: set[int] = set()
    computed_results = []
    for item in results:
        if not isinstance(item, dict):
            raise AssuranceContractError("workflow_result_must_be_object")
        result = _run_result(item, sha, event)
        workflow_id = item["workflow_id"]
        if workflow_id not in required_by_id:
            raise AssuranceContractError("unrequired_workflow_result")
        if item["name"] != required_by_id[workflow_id]["name"]:
            raise AssuranceContractError("workflow_identity_mismatch")
        if workflow_id in seen_workflows:
            raise AssuranceContractError("duplicate_workflow_result")
        if item["run_id"] in seen_runs:
            raise AssuranceContractError("duplicate_workflow_run_id")
        seen_workflows.add(workflow_id)
        seen_runs.add(item["run_id"])
        computed_results.append(result)

    expected_missing = {
        workflow_id: policy["name"]
        for workflow_id, policy in required_by_id.items()
        if workflow_id not in seen_workflows
    }
    actual_missing = {item["workflow_id"]: item["name"] for item in missing}
    if actual_missing != expected_missing or len(missing) != len(expected_missing):
        raise AssuranceContractError("missing_workflow_set_mismatch")

    if not complete or expected_missing:
        overall = "INSUFFICIENT_EVIDENCE"
    elif "FAIL" in computed_results:
        overall = "FAIL"
    elif "STALE" in computed_results:
        overall = "STALE"
    elif "PENDING" in computed_results:
        overall = "PENDING"
    elif "UNKNOWN" in computed_results:
        overall = "UNKNOWN"
    elif "SKIPPED" in computed_results:
        overall = "SKIPPED"
    elif computed_results and all(value == "PASS" for value in computed_results):
        overall = "PASS"
    else:
        overall = "INSUFFICIENT_EVIDENCE"
    if envelope.get("status") != overall:
        raise AssuranceContractError("aggregate_status_mismatch")

    evidence_id = envelope.get("evidence_id")
    if not isinstance(evidence_id, str) or not re.fullmatch(r"[0-9a-f]{64}", evidence_id):
        raise AssuranceContractError("invalid_evidence_id")
    body = {key: value for key, value in envelope.items() if key != "evidence_id"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if evidence_id != hashlib.sha256(canonical).hexdigest():
        raise AssuranceContractError("evidence_digest_mismatch")
    return dict(envelope)
