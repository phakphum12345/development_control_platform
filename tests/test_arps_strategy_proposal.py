"""ARPS-2 diagnosis and alternative strategy proposal tests."""
import unittest
from datetime import datetime, timezone

from tools.arps.strategy_proposal import (
    StrategyProposalValidationError,
    load_strategy_proposal_schema,
    validate_strategy_proposal,
)
from tests.test_arps_task_contract import valid_contract


def valid_proposal(contract):
    now = datetime.now(timezone.utc).isoformat()
    return {
        "schema_version": 1,
        "task_id": contract["task_id"],
        "diagnosis": {
            "problem_statement": "The requested workflow is blocked by an implementation incompatibility.",
            "facts": [{
                "id": "FACT-01",
                "statement": "The source revision is pinned and inspected.",
                "evidence_ids": ["EV-01"],
            }],
            "hypotheses": [{
                "id": "HYP-01",
                "root_cause": "The current integration assumes an unavailable API behavior.",
                "confidence": 0.7,
                "evidence_ids": ["EV-01"],
                "disconfirming_evidence": ["A compatible adapter may already exist."],
            }],
        },
        "strategies": [
            {
                "id": "STR-01",
                "approach": "repair_current",
                "summary": "Repair the existing integration against the supported contract.",
                "steps": ["Inspect the exact API contract.", "Repair and run targeted regression tests."],
                "evidence_ids": ["EV-01"],
                "acceptance_criteria_ids": ["AC-01"],
                "preserved_constraint_ids": ["IC-01"],
                "risks": ["The upstream API may have additional undocumented behavior."],
                "rollback_plan": "Revert the isolated integration patch.",
                "approval_requirements": ["write_files", "execute_approved_job"],
            },
            {
                "id": "STR-02",
                "approach": "adapter",
                "summary": "Introduce a narrow adapter while preserving the public workflow.",
                "steps": ["Define the adapter contract.", "Test compatibility and regression cases."],
                "evidence_ids": ["EV-01"],
                "acceptance_criteria_ids": ["AC-01"],
                "preserved_constraint_ids": ["IC-01"],
                "risks": ["Adapter maintenance adds a small ongoing cost."],
                "rollback_plan": "Remove the adapter and restore the prior integration.",
                "approval_requirements": ["write_files", "execute_approved_job"],
            },
        ],
        "created_at": now,
    }


class ARPSStrategyProposalTests(unittest.TestCase):
    def test_schema_and_two_distinct_strategies_are_valid(self):
        from jsonschema import Draft202012Validator
        Draft202012Validator.check_schema(load_strategy_proposal_schema())
        contract = valid_contract()
        proposal = valid_proposal(contract)
        self.assertEqual(validate_strategy_proposal(proposal, contract), proposal)

    def test_rejects_task_contract_mismatch(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        proposal["task_id"] = "123e4567-e89b-42d3-a456-426614174001"
        with self.assertRaises(StrategyProposalValidationError):
            validate_strategy_proposal(proposal, contract)

    def test_rejects_strategy_that_weakens_acceptance_criteria(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        proposal["strategies"][1]["acceptance_criteria_ids"] = []
        with self.assertRaises(StrategyProposalValidationError):
            validate_strategy_proposal(proposal, contract)

    def test_rejects_strategy_that_drops_immutable_constraints(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        proposal["strategies"][1]["preserved_constraint_ids"] = []
        with self.assertRaises(StrategyProposalValidationError):
            validate_strategy_proposal(proposal, contract)

    def test_rejects_unknown_evidence_and_duplicate_approach(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        proposal["strategies"][0]["evidence_ids"] = ["EV-UNKNOWN"]
        with self.assertRaises(StrategyProposalValidationError):
            validate_strategy_proposal(proposal, contract)

        proposal = valid_proposal(contract)
        proposal["strategies"][1]["approach"] = "repair_current"
        with self.assertRaises(StrategyProposalValidationError):
            validate_strategy_proposal(proposal, contract)

    def test_rejects_duplicate_ids_and_missing_diagnosis_evidence(self):
        contract = valid_contract()
        proposal = valid_proposal(contract)
        proposal["strategies"][1]["id"] = proposal["strategies"][0]["id"]
        with self.assertRaises(StrategyProposalValidationError):
            validate_strategy_proposal(proposal, contract)

        proposal = valid_proposal(contract)
        proposal["diagnosis"]["hypotheses"][0]["evidence_ids"] = ["MISSING"]
        with self.assertRaises(StrategyProposalValidationError):
            validate_strategy_proposal(proposal, contract)


if __name__ == "__main__":
    unittest.main()
