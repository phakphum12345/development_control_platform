"""Deterministic, evidence-linked ARPS strategy evaluation.

Scores are supplied by a declared assessor and are not treated as objective truth.
This module validates coverage/provenance and computes a reproducible advisory ranking.
It never approves, authorizes, or executes a strategy.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .strategy_proposal import validate_strategy_proposal
from .task_contract import _is_rfc3339_date_time


WEIGHTS: dict[str, int] = {
    "goal_fit": 18,
    "evidence_strength": 14,
    "feasibility": 12,
    "risk_control": 12,
    "reversibility": 8,
    "cost_efficiency": 7,
    "compatibility": 9,
    "security": 10,
    "maintainability": 5,
    "uncertainty_handling": 5,
}
WEIGHT_TOTAL = sum(WEIGHTS.values())


class StrategyEvaluationError(ValueError):
    """Raised when strategy assessments are incomplete or ungrounded."""


def load_strategy_evaluation_schema() -> dict[str, Any]:
    schema = json.loads(
        (Path(__file__).resolve().parents[2] / "schemas" / "arps-strategy-evaluation.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    return schema


def evaluate_strategies(
    evaluation: Any, proposal: Any, task_contract: Any
) -> dict[str, Any]:
    """Return deterministic advisory ranking; no result is approval or execution authority."""
    try:
        validate_strategy_proposal(proposal, task_contract)
    except Exception as exc:
        raise StrategyEvaluationError(f"invalid strategy proposal: {exc}") from exc

    formats = FormatChecker()
    formats.checks("date-time")(_is_rfc3339_date_time)
    validator = Draft202012Validator(
        load_strategy_evaluation_schema(), format_checker=formats
    )
    errors = sorted(
        validator.iter_errors(evaluation),
        key=lambda error: (list(error.absolute_path), error.message),
    )
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise StrategyEvaluationError(details)

    if evaluation["task_id"] != task_contract["task_id"]:
        raise StrategyEvaluationError("evaluation task_id does not match task contract")
    if evaluation["proposal_task_id"] != proposal["task_id"]:
        raise StrategyEvaluationError("evaluation is not bound to the supplied proposal")

    strategies = {item["id"]: item for item in proposal["strategies"]}
    evidence_ids = {item["id"] for item in task_contract["evidence"]}
    seen: set[str] = set()
    ranked: list[dict[str, Any]] = []

    for assessment in evaluation["assessments"]:
        strategy_id = assessment["strategy_id"]
        if strategy_id in seen:
            raise StrategyEvaluationError(f"duplicate assessment for strategy {strategy_id}")
        seen.add(strategy_id)
        if strategy_id not in strategies:
            raise StrategyEvaluationError(f"assessment references unknown strategy {strategy_id}")

        dimensions = assessment["dimensions"]
        if set(dimensions) != set(WEIGHTS):
            raise StrategyEvaluationError(f"strategy {strategy_id} has incomplete evaluation dimensions")

        for dimension, score in dimensions.items():
            unknown = set(score["evidence_ids"]) - evidence_ids
            if unknown:
                raise StrategyEvaluationError(
                    f"{strategy_id}.{dimension} references unknown evidence IDs: {', '.join(sorted(unknown))}"
                )

        weighted_score = sum(
            dimensions[name]["value"] * weight
            for name, weight in WEIGHTS.items()
        ) / (5 * WEIGHT_TOTAL) * 100
        blockers = list(assessment["blocking_findings"])
        ranked.append({
            "strategy_id": strategy_id,
            "weighted_score": round(weighted_score, 2),
            "eligible_for_review": not blockers,
            "blocking_findings": blockers,
            "risk_control_score": dimensions["risk_control"]["value"],
            "security_score": dimensions["security"]["value"],
        })

    missing = set(strategies) - seen
    if missing:
        raise StrategyEvaluationError(
            f"missing assessments for strategies: {', '.join(sorted(missing))}"
        )

    ranked.sort(
        key=lambda item: (
            not item["eligible_for_review"],
            -item["weighted_score"],
            -item["risk_control_score"],
            -item["security_score"],
            item["strategy_id"],
        )
    )
    for index, item in enumerate(ranked, start=1):
        item["rank"] = index

    candidate = next((item for item in ranked if item["eligible_for_review"]), None)
    return {
        "task_id": task_contract["task_id"],
        "assessor_type": evaluation["assessor_type"],
        "assessor_id": evaluation["assessor_id"],
        "weights": dict(WEIGHTS),
        "results": ranked,
        "candidate_for_human_review": candidate["strategy_id"] if candidate else None,
        "decision_status": "review_required",
        "execution_authorized": False,
        "approval_granted": False,
        "disclaimer": "Scores are assessor judgments, not objective facts. Human review and separate scoped approval remain required.",
    }
