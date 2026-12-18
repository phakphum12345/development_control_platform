"""ARPS-3 deterministic strategy evaluation tests."""
import unittest
from datetime import datetime, timezone

from tools.arps.strategy_proposal import task_contract_sha256
from tools.arps.strategy_evaluation import (
    StrategyEvaluationError,
    WEIGHTS,
    evaluate_strategies,
    load_strategy_evaluation_schema,
)


def valid_contract():
    now = datetime.now(timezone.utc).isoformat()
    return {
        "schema_version": 1,
        "task_id": "123e4567-e89b-42d3-a456-426614174000",
        "goal": "Deliver the requested workflow without weakening security or acceptance criteria.",
        "acceptance_criteria": [{
            "id": "AC-01", "statement": "The original workflow completes and is verified.",
            "verification": "automated_test", "required": True,
        }],
        "immutable_constraints": [{
            "id": "IC-01", "category": "security",
            "statement": "Authorization remains enforced.", "immutable": True,
        }],
        "authority": {
            "mode": "propose_only", "allowed_actions": ["inspect", "research", "propose"],
            "allowed_paths": [], "approval_state": "not_requested",
            "approval_required": ["write_files", "execute_approved_job"],
        },
        "source_identity": {
            "kind": "github", "repository": "owner/repository", "commit_sha": "a" * 40,
        },
        "assumptions": [],
        "evidence": [{
            "id": "EV-01", "kind": "observed",
            "claim": "The inspected source is pinned to a commit.", "observed_at": now,
        }],
        "dependencies": [], "uncertainties": [],
        "prohibited_actions": ["Do not bypass authorization."], "created_at": now,
    }


def valid_proposal(contract):
    now = datetime.now(timezone.utc).isoformat()
    return {
        "schema_version": 1, "task_id": contract["task_id"],
        "task_contract_sha256": task_contract_sha256(contract),
        "diagnosis": {
            "problem_statement": "The requested workflow is blocked by an implementation incompatibility.",
            "facts": [{
                "id": "FACT-01", "statement": "The source revision is pinned and inspected.",
                "evidence_ids": ["EV-01"],
            }],
            "hypotheses": [{
                "id": "HYP-01",
                "root_cause": "The current integration assumes an unavailable API behavior.",
                "confidence": 0.7, "evidence_ids": ["EV-01"],
                "disconfirming_evidence": ["A compatible adapter may already exist."],
            }],
        },
        "strategies": [
            {
                "id": "STR-01", "approach": "repair_current",
                "summary": "Repair the existing integration against the supported contract.",
                "steps": ["Inspect the exact API contract.", "Repair and run targeted regression tests."],
                "evidence_ids": ["EV-01"], "acceptance_criteria_ids": ["AC-01"],
                "preserved_constraint_ids": ["IC-01"],
                "risks": ["The upstream API may have additional undocumented behavior."],
                "rollback_plan": "Revert the isolated integration patch.",
                "approval_requirements": ["write_files", "execute_approved_job"],
            },
            {
                "id": "STR-02", "approach": "adapter",
                "summary": "Introduce a narrow adapter while preserving the public workflow.",
                "steps": ["Define the adapter contract.", "Test compatibility and regression cases."],
                "evidence_ids": ["EV-01"], "acceptance_criteria_ids": ["AC-01"],
                "preserved_constraint_ids": ["IC-01"],
                "risks": ["Adapter maintenance adds a small ongoing cost."],
                "rollback_plan": "Remove the adapter and restore the prior integration.",
                "approval_requirements": ["write_files", "execute_approved_job"],
            },
        ],
        "created_at": now,
    }


def valid_evaluation(contract, proposal):
    now = datetime.now(timezone.utc).isoformat()
    assessments = []
    for strategy in proposal["strategies"]:
        dimensions = {}
        for name in WEIGHTS:
            dimensions[name] = {
                "value": 4 if strategy["approach"] == "adapter" else 3,
                "rationale": f"Evidence-backed assessment for {name}.",
                "evidence_ids": ["EV-01"],
            }
        assessments.append({
            "strategy_id": strategy["id"],
            "dimensions": dimensions,
            "blocking_findings": [],
        })
    return {
        "schema_version": 1,
        "task_id": contract["task_id"],
        "proposal_task_id": proposal["task_id"],
        "assessor_type": "human_reviewer",
        "assessor_id": "reviewer-01",
        "assessments": assessments,
        "created_at": now,
    }


class ARPSStrategyEvaluationTests(unittest.TestCase):
    def test_schema_and_deterministic_ranking(self):
        from jsonschema import Draft202012Validator
        Draft202012Validator.check_schema(load_strategy_evaluation_schema())
        contract = valid_contract()
        proposal = valid_proposal(contract)
        evaluation = valid_evaluation(contract, proposal)
        result = evaluate_strategies(evaluation, proposal, contract)
        self.assertEqual(result["results"][0]["strategy_id"], "STR-02")
        self.assertEqual(result["decision_status"], "review_required")
        self.assertFalse(result["execution_authorized"])
        self.assertFalse(result["approval_granted"])

    def test_blocking_findings_exclude_candidate_from_review_recommendation(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        evaluation = valid_evaluation(contract, proposal)
        evaluation["assessments"][1]["blocking_findings"] = ["Security review failed."]
        result = evaluate_strategies(evaluation, proposal, contract)
        self.assertEqual(result["candidate_for_human_review"], "STR-01")
        self.assertFalse(result["results"][1]["eligible_for_review"])

    def test_rejects_missing_strategy_assessment_and_duplicate_assessment(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        evaluation = valid_evaluation(contract, proposal)
        evaluation["assessments"].pop()
        with self.assertRaises(StrategyEvaluationError):
            evaluate_strategies(evaluation, proposal, contract)

        evaluation = valid_evaluation(contract, proposal)
        evaluation["assessments"][1]["strategy_id"] = evaluation["assessments"][0]["strategy_id"]
        with self.assertRaises(StrategyEvaluationError):
            evaluate_strategies(evaluation, proposal, contract)

    def test_rejects_unknown_evidence_and_unknown_strategy(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        evaluation = valid_evaluation(contract, proposal)
        evaluation["assessments"][0]["dimensions"]["security"]["evidence_ids"] = ["EV-404"]
        with self.assertRaises(StrategyEvaluationError):
            evaluate_strategies(evaluation, proposal, contract)

        evaluation = valid_evaluation(contract, proposal)
        evaluation["assessments"][0]["strategy_id"] = "STR-404"
        with self.assertRaises(StrategyEvaluationError):
            evaluate_strategies(evaluation, proposal, contract)

    def test_rejects_task_mismatch_and_incomplete_dimensions(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        evaluation = valid_evaluation(contract, proposal)
        evaluation["task_id"] = "123e4567-e89b-42d3-a456-426614174001"
        with self.assertRaises(StrategyEvaluationError):
            evaluate_strategies(evaluation, proposal, contract)

        evaluation = valid_evaluation(contract, proposal)
        del evaluation["assessments"][0]["dimensions"]["security"]
        with self.assertRaises(StrategyEvaluationError):
            evaluate_strategies(evaluation, proposal, contract)

    def test_scores_are_bounded_by_schema(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        evaluation = valid_evaluation(contract, proposal)
        evaluation["assessments"][0]["dimensions"]["security"]["value"] = 6
        with self.assertRaises(StrategyEvaluationError):
            evaluate_strategies(evaluation, proposal, contract)


if __name__ == "__main__":
    unittest.main()
