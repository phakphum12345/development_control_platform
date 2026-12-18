"""ARPS diagnosis and strategy proposal validation.

This module validates model-produced proposals against an immutable Task Contract.
It does not rank, approve, execute, or grant authority to any strategy.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .task_contract import (
    TaskContractValidationError,
    _is_rfc3339_date_time,
    load_task_contract_schema,
)


def task_contract_sha256(task_contract: Any) -> str:
    """Return a deterministic digest binding a proposal to the exact task contract."""
    try:
        encoded = json.dumps(
            task_contract,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise StrategyProposalValidationError("task contract is not canonical JSON") from None
    return hashlib.sha256(encoded).hexdigest()


class StrategyProposalValidationError(ValueError):
    """Raised when diagnosis or strategy proposals violate their task contract."""


def load_strategy_proposal_schema() -> dict[str, Any]:
    from pathlib import Path
    import json

    path = Path(__file__).resolve().parents[2] / "schemas" / "arps-strategy-proposal.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def validate_strategy_proposal(proposal: Any, task_contract: Any) -> dict[str, Any]:
    """Validate provenance and goal/constraint coverage without authorizing actions."""
    try:
        Draft202012Validator(
            load_task_contract_schema(), format_checker=FormatChecker()
        ).validate(task_contract)
    except Exception as exc:
        raise StrategyProposalValidationError(f"invalid task contract: {exc}") from exc

    formats = FormatChecker()
    formats.checks("date-time")(_is_rfc3339_date_time)
    validator = Draft202012Validator(load_strategy_proposal_schema(), format_checker=formats)
    errors = sorted(validator.iter_errors(proposal), key=lambda error: (list(error.absolute_path), error.message))
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise StrategyProposalValidationError(details)

    if proposal["task_id"] != task_contract["task_id"]:
        raise StrategyProposalValidationError("proposal task_id does not match task contract")
    if proposal["task_contract_sha256"] != task_contract_sha256(task_contract):
        raise StrategyProposalValidationError(
            "proposal task_contract_sha256 does not match the exact task contract"
        )

    evidence_ids = {item["id"] for item in task_contract["evidence"]}
    acceptance = {item["id"] for item in task_contract["acceptance_criteria"] if item["required"]}
    constraints = {item["id"] for item in task_contract["immutable_constraints"]}

    def require_known_evidence(ids: list[str], location: str) -> None:
        unknown = set(ids) - evidence_ids
        if unknown:
            raise StrategyProposalValidationError(
                f"{location} references unknown evidence IDs: {', '.join(sorted(unknown))}"
            )

    for fact in proposal["diagnosis"]["facts"]:
        require_known_evidence(fact["evidence_ids"], f"fact {fact['id']}")
    for hypothesis in proposal["diagnosis"]["hypotheses"]:
        require_known_evidence(hypothesis["evidence_ids"], f"hypothesis {hypothesis['id']}")

    strategy_ids: set[str] = set()
    approaches: set[str] = set()
    for strategy in proposal["strategies"]:
        if strategy["id"] in strategy_ids:
            raise StrategyProposalValidationError(f"duplicate strategy ID: {strategy['id']}")
        strategy_ids.add(strategy["id"])
        if strategy["approach"] in approaches:
            raise StrategyProposalValidationError(
                "candidate strategies must use distinct approach types when multiple are proposed"
            )
        approaches.add(strategy["approach"])
        require_known_evidence(strategy["evidence_ids"], f"strategy {strategy['id']}")
        if not acceptance.issubset(set(strategy["acceptance_criteria_ids"])):
            raise StrategyProposalValidationError(
                f"strategy {strategy['id']} weakens or omits required acceptance criteria"
            )
        if set(strategy["acceptance_criteria_ids"]) - {
            item["id"] for item in task_contract["acceptance_criteria"]
        }:
            raise StrategyProposalValidationError(
                f"strategy {strategy['id']} references unknown acceptance criteria"
            )
        if set(strategy["preserved_constraint_ids"]) != constraints:
            raise StrategyProposalValidationError(
                f"strategy {strategy['id']} does not preserve every immutable constraint"
            )

    return proposal
