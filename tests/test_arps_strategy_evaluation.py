"""ARPS-3 deterministic strategy evaluation tests."""
import unittest
from datetime import datetime, timezone

from tools.arps.strategy_evaluation import (
    StrategyEvaluationError,
    WEIGHTS,
    evaluate_strategies,
    load_strategy_evaluation_schema,
)
from tools.arps.strategy_proposal import StrategyProposalValidationError
from tests.test_arps_strategy_proposal import valid_contract, valid_proposal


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
