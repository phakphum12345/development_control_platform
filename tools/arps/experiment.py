"""ARPS-4 bounded experiment validation and anti-loop controls.

This module validates experiment proposals and recorded outcomes only. It does not
run commands, write files, contact networks, or grant execution authority.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from jsonschema import Draft202012Validator, FormatChecker

from .strategy_proposal import validate_strategy_proposal
from .task_contract import _is_rfc3339_date_time


PRIVILEGED_ACTIONS = {"write_files", "execute_approved_job"}


class ExperimentValidationError(ValueError):
    """Raised when an experiment violates scope, budget, or anti-loop rules."""


def load_experiment_schema() -> dict[str, Any]:
    schema = json.loads(
        (Path(__file__).resolve().parents[2] / "schemas" / "arps-experiment.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return schema


def compute_experiment_fingerprint(
    *, task_id: str, strategy_id: str, hypothesis_id: str,
    action: str, scope: list[str], input_evidence_ids: list[str],
) -> str:
    """Hash the canonical identity of an experiment's meaningful inputs."""
    payload = {
        "task_id": task_id,
        "strategy_id": strategy_id,
        "hypothesis_id": hypothesis_id,
        "action": action,
        "scope": sorted(scope),
        "input_evidence_ids": sorted(input_evidence_ids),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_experiment(
    experiment: Any, task_contract: Any, proposal: Any,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate one bounded attempt against immutable task authority and prior attempts."""
    history = history or []
    try:
        validate_strategy_proposal(proposal, task_contract)
    except Exception as exc:
        raise ExperimentValidationError(f"invalid strategy proposal: {exc}") from exc

    checker = FormatChecker()
    checker.checks("date-time")(_is_rfc3339_date_time)
    errors = sorted(
        Draft202012Validator(load_experiment_schema(), format_checker=checker).iter_errors(experiment),
        key=lambda error: (list(error.absolute_path), error.message),
    )
    if errors:
        details = "; ".join(
            f"{'/'.join(str(p) for p in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise ExperimentValidationError(details)

    if experiment["task_id"] != task_contract["task_id"]:
        raise ExperimentValidationError("experiment task_id does not match task contract")
    if experiment["status"] != "planned":
        raise ExperimentValidationError("new experiment proposals must have status 'planned'")

    strategies = {item["id"]: item for item in proposal["strategies"]}
    if experiment["strategy_id"] not in strategies:
        raise ExperimentValidationError("experiment references an unknown strategy")
    strategy = strategies[experiment["strategy_id"]]
    hypothesis_ids = {item["id"] for item in proposal["diagnosis"]["hypotheses"]}
    if experiment["hypothesis_id"] not in hypothesis_ids:
        raise ExperimentValidationError("experiment references an unknown hypothesis")

    evidence_ids = {item["id"] for item in task_contract["evidence"]}
    unknown_evidence = set(experiment["input_evidence_ids"]) - evidence_ids
    if unknown_evidence:
        raise ExperimentValidationError(
            f"unknown input evidence IDs: {', '.join(sorted(unknown_evidence))}"
        )

    criteria = {item["id"] for item in task_contract["acceptance_criteria"]}
    if not set(experiment["expected_acceptance_criteria_ids"]).issubset(criteria):
        raise ExperimentValidationError("experiment references unknown acceptance criteria")
    if not set(experiment["expected_acceptance_criteria_ids"]).issubset(
        set(strategy["acceptance_criteria_ids"])
    ):
        raise ExperimentValidationError("experiment weakens the strategy acceptance coverage")

    authority = task_contract["authority"]
    action = experiment["action"]
    if action in PRIVILEGED_ACTIONS:
        if authority["mode"] != "approved_scope" or authority["approval_state"] != "approved":
            raise ExperimentValidationError("privileged experiment action requires approved scoped authority")
        if action not in authority["allowed_actions"]:
            raise ExperimentValidationError("privileged action is outside the task contract authority")
        if not authority.get("approval_id"):
            raise ExperimentValidationError("privileged action requires an approval_id")
        allowed_paths = authority.get("allowed_paths", [])
        if action == "write_files" and not experiment["scope"]:
            raise ExperimentValidationError("file-writing experiment requires explicit path scope")
        if action == "write_files" and not set(experiment["scope"]).issubset(set(allowed_paths)):
            raise ExperimentValidationError("experiment scope exceeds approved paths")
    else:
        if action not in authority["allowed_actions"]:
            raise ExperimentValidationError("experiment action is outside the task contract authority")
        if action in {"inspect", "research", "propose"} and experiment["isolation"] not in {"read_only", "temporary_workspace"}:
            raise ExperimentValidationError("read-only/proposal actions require read-only or temporary isolation")

    if experiment["action"] in PRIVILEGED_ACTIONS and experiment["isolation"] != "approved_sandbox":
        raise ExperimentValidationError("privileged experiments require approved_sandbox isolation")

    fingerprint = compute_experiment_fingerprint(
        task_id=experiment["task_id"],
        strategy_id=experiment["strategy_id"],
        hypothesis_id=experiment["hypothesis_id"],
        action=action,
        scope=experiment["scope"],
        input_evidence_ids=experiment["input_evidence_ids"],
    )
    if experiment["fingerprint"] != fingerprint:
        raise ExperimentValidationError("experiment fingerprint does not match canonical inputs")

    related = [
        item for item in history
        if item.get("task_id") == experiment["task_id"]
        and item.get("strategy_id") == experiment["strategy_id"]
        and item.get("hypothesis_id") == experiment["hypothesis_id"]
    ]
    budget = experiment["budget"]
    if len(related) >= budget["max_attempts"]:
        raise ExperimentValidationError("experiment attempt budget exhausted")

    used_duration = sum(int(item.get("actual_duration_seconds", 0)) for item in related)
    used_cost = sum(int(item.get("actual_cost_units", 0)) for item in related)
    if used_duration >= budget["max_total_duration_seconds"]:
        raise ExperimentValidationError("experiment duration budget exhausted")
    if used_cost >= budget["max_total_cost_units"] and budget["max_total_cost_units"] != 0:
        raise ExperimentValidationError("experiment cost budget exhausted")

    if related:
        prior_fingerprints = {item.get("fingerprint") for item in related}
        if fingerprint in prior_fingerprints:
            raise ExperimentValidationError("identical experiment already attempted; refusing retry loop")
        prior_evidence = {
            evidence_id for item in related for evidence_id in item.get("input_evidence_ids", [])
        }
        new_evidence = set(experiment["input_evidence_ids"]) - prior_evidence
        if not new_evidence:
            raise ExperimentValidationError(
                "retry requires at least one new evidence ID; changed labels or scope alone are insufficient"
            )

    return {
        "valid": True,
        "experiment_id": experiment["experiment_id"],
        "fingerprint": fingerprint,
        "remaining_attempts": budget["max_attempts"] - len(related) - 1,
        "remaining_duration_seconds": budget["max_total_duration_seconds"] - used_duration,
        "remaining_cost_units": budget["max_total_cost_units"] - used_cost,
        "execution_authorized": False,
        "approval_granted": False,
        "note": "Validation only. A separate executor must enforce the same scope, budget, isolation and approval checks at execution time.",
    }
