"""ARPS-5 research provenance validation; retrieved material remains untrusted data."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .strategy_proposal import task_contract_sha256, validate_strategy_proposal
from .task_contract import _is_rfc3339_date_time, validate_task_contract


class ResearchEvidenceValidationError(ValueError):
    """Raised when research-source provenance is incomplete or misbound."""


def _canonical_sha256(value: Any) -> str:
    try:
        payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        raise ResearchEvidenceValidationError("record is not canonical JSON") from None
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def research_evidence_bundle_sha256(bundle: Any) -> str:
    """Return the digest used to bind an independent critique to an exact evidence bundle."""
    return _canonical_sha256(bundle)


def load_research_evidence_schema() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "schemas" / "arps-research-evidence.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def validate_research_evidence_bundle(
    bundle: Any, task_contract: Any, proposal: Any
) -> dict[str, Any]:
    """Validate source provenance against existing task evidence and proposal claims.

    This function performs no network requests. Source records are untrusted metadata;
    freshness/conflict states are retained rather than silently upgraded to current.
    """
    try:
        validate_task_contract(task_contract)
        validate_strategy_proposal(proposal, task_contract)
    except Exception as exc:
        raise ResearchEvidenceValidationError(f"invalid task or proposal: {exc}") from exc

    formats = FormatChecker()
    formats.checks("date-time")(_is_rfc3339_date_time)
    validator = Draft202012Validator(load_research_evidence_schema(), format_checker=formats)
    errors = sorted(validator.iter_errors(bundle), key=lambda error: (list(error.absolute_path), error.message))
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise ResearchEvidenceValidationError(details)

    expected_task_digest = task_contract_sha256(task_contract)
    if bundle["task_id"] != task_contract["task_id"]:
        raise ResearchEvidenceValidationError("research bundle task_id does not match task contract")
    if bundle["task_contract_sha256"] != expected_task_digest:
        raise ResearchEvidenceValidationError("research bundle task contract digest mismatch")
    if bundle["proposal_sha256"] != _canonical_sha256(proposal):
        raise ResearchEvidenceValidationError("research bundle proposal digest mismatch")

    def timestamp(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    recorded_at = timestamp(bundle["recorded_at"])
    task_evidence = {item["id"]: item for item in task_contract["evidence"]}
    proposal_claim_list = (
        [item["id"] for item in task_contract["acceptance_criteria"]]
        + [item["id"] for item in proposal["diagnosis"]["facts"]]
        + [item["id"] for item in proposal["diagnosis"]["hypotheses"]]
        + [item["id"] for item in proposal["strategies"]]
    )
    if len(proposal_claim_list) != len(set(proposal_claim_list)):
        raise ResearchEvidenceValidationError(
            "proposal contains duplicate acceptance/fact/hypothesis/strategy claim IDs"
        )
    proposal_claim_ids = set(proposal_claim_list)

    source_ids: set[str] = set()
    current_claim_relations: dict[str, set[str]] = {}
    for source in bundle["sources"]:
        if source["id"] in source_ids:
            raise ResearchEvidenceValidationError(f"duplicate research source ID: {source['id']}")
        source_ids.add(source["id"])
        base = task_evidence.get(source["task_evidence_id"])
        if base is None:
            raise ResearchEvidenceValidationError(
                f"unknown task evidence ID: {source['task_evidence_id']}"
            )
        if base.get("kind") not in {"external_source", "commit"} or not base.get("source_uri"):
            raise ResearchEvidenceValidationError(
                f"task evidence {source['task_evidence_id']} is not a source-backed evidence record"
            )
        if source["canonical_uri"] != base["source_uri"]:
            raise ResearchEvidenceValidationError(
                f"source URI does not match task evidence {source['task_evidence_id']}"
            )
        if base.get("sha256") and source.get("content_sha256") != base["sha256"]:
            raise ResearchEvidenceValidationError(
                f"source content digest does not match task evidence {source['task_evidence_id']}"
            )
        if not source.get("source_version") and not source.get("content_sha256"):
            raise ResearchEvidenceValidationError(
                f"source {source['id']} requires a version or content digest"
            )
        retrieved_at = timestamp(source["retrieved_at"])
        freshness_checked_at = timestamp(source["freshness_checked_at"])
        if retrieved_at > freshness_checked_at:
            raise ResearchEvidenceValidationError(
                f"source {source['id']} freshness check predates retrieval"
            )
        if freshness_checked_at > recorded_at:
            raise ResearchEvidenceValidationError(
                f"source {source['id']} freshness check occurs after bundle recording"
            )
        claim_ids: set[str] = set()
        for claim in source["claims"]:
            claim_id = claim["claim_id"]
            if claim_id not in proposal_claim_ids:
                raise ResearchEvidenceValidationError(
                    f"source {source['id']} references unknown proposal claim {claim_id}"
                )
            if claim_id in claim_ids:
                raise ResearchEvidenceValidationError(
                    f"source {source['id']} repeats claim mapping {claim_id}"
                )
            claim_ids.add(claim_id)
            if source["freshness_status"] != "current" and claim["relation"] == "supports":
                raise ResearchEvidenceValidationError(
                    f"non-current source {source['id']} cannot assert current support; use context_only, contradicts or uncertain"
                )
            if source["freshness_status"] == "current":
                current_claim_relations.setdefault(claim_id, set()).add(claim["relation"])

    for claim_id, relations in current_claim_relations.items():
        if "supports" in relations and relations.intersection({"contradicts", "uncertain"}):
            raise ResearchEvidenceValidationError(
                f"claim {claim_id} has conflicting or uncertain current-source evidence; keep the claim UNKNOWN/BLOCKED"
            )
    return bundle
