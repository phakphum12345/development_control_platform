"""ARPS-5 independent critique validation; critique never approves or executes work."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .research_provenance import (
    ResearchEvidenceValidationError,
    _canonical_sha256,
    research_evidence_bundle_sha256,
    validate_research_evidence_bundle,
)
from .strategy_proposal import task_contract_sha256
from .task_contract import _is_rfc3339_date_time


class IndependentCritiqueValidationError(ValueError):
    """Raised when a critique is not independent or is misbound to its inputs."""


def load_independent_critique_schema() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "schemas" / "arps-independent-critique.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def validate_independent_critique(
    critique: Any,
    task_contract: Any,
    proposal: Any,
    evidence_bundle: Any,
    *,
    proposer_id: str,
    evaluator_id: str,
) -> dict[str, Any]:
    """Validate actor separation, exact input digests, target references and dissent."""
    try:
        validate_research_evidence_bundle(evidence_bundle, task_contract, proposal)
    except ResearchEvidenceValidationError as exc:
        raise IndependentCritiqueValidationError(f"invalid evidence bundle: {exc}") from exc

    formats = FormatChecker()
    formats.checks("date-time")(_is_rfc3339_date_time)
    validator = Draft202012Validator(load_independent_critique_schema(), format_checker=formats)
    errors = sorted(validator.iter_errors(critique), key=lambda error: (list(error.absolute_path), error.message))
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise IndependentCritiqueValidationError(details)

    if not isinstance(proposer_id, str) or not proposer_id.strip():
        raise IndependentCritiqueValidationError("proposer identity is required")
    if not isinstance(evaluator_id, str) or not evaluator_id.strip():
        raise IndependentCritiqueValidationError("evaluator identity is required")
    if proposer_id == evaluator_id:
        raise IndependentCritiqueValidationError("proposer and evaluator identities must be distinct")
    if critique["task_id"] != task_contract["task_id"]:
        raise IndependentCritiqueValidationError("critique task_id does not match task contract")
    if critique["task_contract_sha256"] != task_contract_sha256(task_contract):
        raise IndependentCritiqueValidationError("critique task contract digest mismatch")
    if critique["proposal_sha256"] != _canonical_sha256(proposal):
        raise IndependentCritiqueValidationError("critique proposal digest mismatch")
    if critique["evidence_bundle_sha256"] != research_evidence_bundle_sha256(evidence_bundle):
        raise IndependentCritiqueValidationError("critique evidence bundle digest mismatch")
    if critique["proposer_id"] != proposer_id or critique["evaluator_id"] != evaluator_id:
        raise IndependentCritiqueValidationError("critique proposer/evaluator identity mismatch")
    if critique["critic_id"] in {proposer_id, evaluator_id}:
        raise IndependentCritiqueValidationError("independent critic must differ from proposer and evaluator")

    fact_ids = [item["id"] for item in proposal["diagnosis"]["facts"]]
    hypothesis_ids = [item["id"] for item in proposal["diagnosis"]["hypotheses"]]
    if len(fact_ids) != len(set(fact_ids)):
        raise IndependentCritiqueValidationError("proposal contains duplicate fact IDs")
    if len(hypothesis_ids) != len(set(hypothesis_ids)):
        raise IndependentCritiqueValidationError("proposal contains duplicate hypothesis IDs")
    if set(fact_ids) & set(hypothesis_ids):
        raise IndependentCritiqueValidationError("proposal reuses an ID across facts and hypotheses")

    targets = {
        "task_contract": {task_contract["task_id"]},
        "acceptance_criterion": {item["id"] for item in task_contract["acceptance_criteria"]},
        "constraint": {item["id"] for item in task_contract["immutable_constraints"]},
        "assumption": {item["id"] for item in task_contract["assumptions"]},
        "evidence": {item["id"] for item in task_contract["evidence"]},
        "fact": {item["id"] for item in proposal["diagnosis"]["facts"]},
        "hypothesis": {item["id"] for item in proposal["diagnosis"]["hypotheses"]},
        "strategy": {item["id"] for item in proposal["strategies"]},
        "research_source": {item["id"] for item in evidence_bundle["sources"]},
    }
    known_evidence_ids = set(targets["evidence"]) | set(targets["research_source"])
    challenge_ids: set[str] = set()
    unresolved_ids: set[str] = set()
    for challenge in critique["challenges"]:
        if challenge["id"] in challenge_ids:
            raise IndependentCritiqueValidationError(f"duplicate challenge ID: {challenge['id']}")
        challenge_ids.add(challenge["id"])
        if challenge["target_id"] not in targets[challenge["target_type"]]:
            raise IndependentCritiqueValidationError(
                f"challenge {challenge['id']} references an unknown {challenge['target_type']} target"
            )
        unknown_evidence = set(challenge["evidence_ids"]) - known_evidence_ids
        if unknown_evidence:
            raise IndependentCritiqueValidationError(
                f"challenge {challenge['id']} references unknown evidence: {', '.join(sorted(unknown_evidence))}"
            )
        if challenge["resolution"] in {"unresolved", "deferred"}:
            unresolved_ids.add(challenge["id"])

    dissent_ids = [item["challenge_id"] for item in critique["unresolved_dissent"]]
    if len(dissent_ids) != len(set(dissent_ids)) or set(dissent_ids) != unresolved_ids:
        raise IndependentCritiqueValidationError(
            "every unresolved/deferred challenge must appear exactly once in unresolved_dissent"
        )
    if critique["status"] == "no_blocking_findings" and unresolved_ids:
        raise IndependentCritiqueValidationError(
            "no_blocking_findings cannot suppress unresolved dissent"
        )
    if critique["status"] == "blocked" and not any(
        c["severity"] in {"high", "critical"} and c["resolution"] in {"unresolved", "deferred"}
        for c in critique["challenges"]
    ):
        raise IndependentCritiqueValidationError(
            "blocked status requires an unresolved high or critical finding"
        )
    return critique
