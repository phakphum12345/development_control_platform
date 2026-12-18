"""ARPS-4 bounded experiment validation and anti-loop controls.

This module validates experiment proposals and recorded outcomes only. It does not
run commands, write files, contact networks, or grant execution authority.
History must be loaded from a trusted append-only store by the caller.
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


def _fingerprint_for_record(record: dict[str, Any]) -> str:
    return compute_experiment_fingerprint(
        task_id=record["task_id"],
        strategy_id=record["strategy_id"],
        hypothesis_id=record["hypothesis_id"],
        action=record["action"],
        scope=record["scope"],
        input_evidence_ids=record["input_evidence_ids"],
    )


def validate_experiment(
    experiment: Any, task_contract: Any, proposal: Any,
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate a bounded plan against task authority and trusted prior outcomes.

    The caller must explicitly supply history loaded from a trusted append-only
    store. This pure validator does not provide or authenticate that store.
    """
    if not isinstance(history, list) or any(not isinstance(item, dict) for item in history):
        raise ExperimentValidationError("experiment history must be a list of records")
    action_value = experiment.get("action") if isinstance(experiment, dict) else None
    if isinstance(action_value, str) and action_value in PRIVILEGED_ACTIONS:
        raise ExperimentValidationError(
            "ARPS v1 cannot authorize privileged actions; use the separate DCP authority plane"
        )

    try:
        validate_strategy_proposal(proposal, task_contract)
    except Exception as exc:
        raise ExperimentValidationError(f"invalid strategy proposal: {exc}") from exc

    checker = FormatChecker()
    checker.checks("date-time")(_is_rfc3339_date_time)
    validator = Draft202012Validator(load_experiment_schema(), format_checker=checker)
    errors = sorted(
        validator.iter_errors(experiment),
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
    hypotheses = {item["id"]: item for item in proposal["diagnosis"]["hypotheses"]}
    if experiment["hypothesis_id"] not in hypotheses:
        raise ExperimentValidationError("experiment references an unknown hypothesis")
    hypothesis = hypotheses[experiment["hypothesis_id"]]

    evidence_ids = {item["id"] for item in task_contract["evidence"]}
    unknown_evidence = set(experiment["input_evidence_ids"]) - evidence_ids
    if unknown_evidence:
        raise ExperimentValidationError(
            f"unknown input evidence IDs: {', '.join(sorted(unknown_evidence))}"
        )
    linked_evidence_ids = set(strategy["evidence_ids"]) & set(hypothesis["evidence_ids"])
    if not set(experiment["input_evidence_ids"]).issubset(linked_evidence_ids):
        raise ExperimentValidationError(
            "experiment inputs must be evidence linked to both the strategy and root-cause hypothesis"
        )

    criteria = {item["id"] for item in task_contract["acceptance_criteria"]}
    expected_criteria = set(experiment["expected_acceptance_criteria_ids"])
    if not expected_criteria.issubset(criteria):
        raise ExperimentValidationError("experiment references unknown acceptance criteria")
    if not expected_criteria.issubset(set(strategy["acceptance_criteria_ids"])):
        raise ExperimentValidationError("experiment weakens the strategy acceptance coverage")

    authority = task_contract["authority"]
    action = experiment["action"]
    allowed_paths = set(authority["allowed_paths"])
    if action not in authority["allowed_actions"]:
        raise ExperimentValidationError("experiment action is outside the task contract authority")
    if not set(experiment["scope"]).issubset(allowed_paths):
        raise ExperimentValidationError("experiment scope is outside the task contract allowed_paths")
    if action in {"inspect", "research", "propose"} and experiment["isolation"] not in {"read_only", "temporary_workspace"}:
        raise ExperimentValidationError("read-only/proposal actions require read-only or temporary isolation")

    fingerprint = _fingerprint_for_record(experiment)
    if experiment["fingerprint"] != fingerprint:
        raise ExperimentValidationError("experiment fingerprint does not match canonical inputs")

    for item in history:
        historical_errors = list(validator.iter_errors(item))
        if historical_errors:
            raise ExperimentValidationError("experiment history contains an invalid record")
        if item["task_id"] != experiment["task_id"]:
            continue
        if item["action"] not in authority["allowed_actions"] or not set(item["scope"]).issubset(allowed_paths):
            raise ExperimentValidationError("experiment history exceeds the task contract authority")
        if item["strategy_id"] not in strategies or item["hypothesis_id"] not in hypotheses:
            raise ExperimentValidationError("experiment history references an unknown strategy or hypothesis")
        historical_strategy = strategies[item["strategy_id"]]
        historical_hypothesis = hypotheses[item["hypothesis_id"]]
        historical_linked_evidence = (
            set(historical_strategy["evidence_ids"]) & set(historical_hypothesis["evidence_ids"])
        )
        if not set(item["input_evidence_ids"]).issubset(evidence_ids):
            raise ExperimentValidationError("experiment history references unknown input evidence")
        if not set(item["input_evidence_ids"]).issubset(historical_linked_evidence):
            raise ExperimentValidationError("experiment history input evidence is not linked to its strategy and hypothesis")
        if not set(item["result_evidence_ids"]).issubset(evidence_ids):
            raise ExperimentValidationError("experiment history references unknown result evidence")
        if not set(item["result_evidence_ids"]).issubset(historical_linked_evidence):
            raise ExperimentValidationError("experiment history result evidence is not linked to its strategy and hypothesis")
        historical_criteria = set(item["expected_acceptance_criteria_ids"])
        if not historical_criteria.issubset(criteria) or not historical_criteria.issubset(
            set(historical_strategy["acceptance_criteria_ids"])
        ):
            raise ExperimentValidationError("experiment history weakens acceptance criteria")
        if item["status"] == "planned":
            raise ExperimentValidationError("a previous experiment is still pending outcome recording")
        if "actual_duration_seconds" not in item or "actual_cost_units" not in item:
            raise ExperimentValidationError("experiment history is missing actual budget usage")
        if not item.get("result_evidence_ids"):
            raise ExperimentValidationError("completed experiment history requires result evidence")
        if not set(item["result_evidence_ids"]).issubset(evidence_ids):
            raise ExperimentValidationError("experiment history references unknown result evidence")
        if item["fingerprint"] != _fingerprint_for_record(item):
            raise ExperimentValidationError("experiment history fingerprint is invalid")

    related = [
        item for item in history
        if item["task_id"] == experiment["task_id"]
        and item["strategy_id"] == experiment["strategy_id"]
        and item["hypothesis_id"] == experiment["hypothesis_id"]
    ]
    budget = experiment["budget"]

    if related:
        prior_budgets = {json.dumps(item["budget"], sort_keys=True) for item in related}
        current_budget = json.dumps(budget, sort_keys=True)
        if len(prior_budgets) != 1 or current_budget not in prior_budgets:
            raise ExperimentValidationError("experiment budget cannot be expanded or changed across retries")

    if len(related) >= budget["max_attempts"]:
        raise ExperimentValidationError("experiment attempt budget exhausted")

    used_duration = sum(item["actual_duration_seconds"] for item in related)
    used_cost = sum(item["actual_cost_units"] for item in related)
    estimated_duration = experiment["estimated_duration_seconds"]
    estimated_cost = experiment["estimated_cost_units"]
    if used_duration + estimated_duration > budget["max_total_duration_seconds"]:
        raise ExperimentValidationError("experiment duration budget would be exceeded")
    if used_cost + estimated_cost > budget["max_total_cost_units"]:
        raise ExperimentValidationError("experiment cost budget would be exceeded")

    if related:
        prior_fingerprints = {item["fingerprint"] for item in related}
        if fingerprint in prior_fingerprints:
            raise ExperimentValidationError("identical experiment already attempted; refusing retry loop")
        prior_evidence = {
            evidence_id for item in related for evidence_id in item["input_evidence_ids"]
        }
        new_evidence = set(experiment["input_evidence_ids"]) - prior_evidence
        if not new_evidence:
            raise ExperimentValidationError(
                "retry requires at least one new evidence ID; changed labels or scope alone are insufficient"
            )
        prior_result_evidence = {
            evidence_id for item in related for evidence_id in item["result_evidence_ids"]
        }
        if not new_evidence.issubset(prior_result_evidence):
            raise ExperimentValidationError(
                "retry evidence must be recorded as a result of a prior experiment"
            )

    return {
        "valid": True,
        "experiment_id": experiment["experiment_id"],
        "fingerprint": fingerprint,
        "remaining_attempts": budget["max_attempts"] - len(related) - 1,
        "remaining_duration_seconds": budget["max_total_duration_seconds"] - used_duration - estimated_duration,
        "remaining_cost_units": budget["max_total_cost_units"] - used_cost - estimated_cost,
        "execution_authorized": False,
        "approval_granted": False,
        "note": "Validation only. The caller must load history from a trusted append-only store; a separate executor must re-enforce scope, budget, isolation and approval at execution time.",
    }
