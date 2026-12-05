"""ARPS-1 Task Contract schema and fail-closed validation tests."""
import copy
import unittest
from datetime import datetime, timezone
from pathlib import Path
import json

from jsonschema import Draft202012Validator, FormatChecker

from tools.arps.task_contract import (
    TaskContractValidationError,
    load_task_contract_schema,
    validate_task_contract,
)


def valid_contract():
    now = datetime.now(timezone.utc).isoformat()
    return {
        "schema_version": 1,
        "task_id": "123e4567-e89b-42d3-a456-426614174000",
        "goal": "Deliver the requested workflow without weakening existing security or acceptance criteria.",
        "acceptance_criteria": [{
            "id": "AC-01",
            "statement": "The original user workflow completes and its result is verified.",
            "verification": "automated_test",
            "required": True,
        }],
        "immutable_constraints": [{
            "id": "IC-01",
            "category": "security",
            "statement": "Authorization and branch protection remain enforced.",
            "immutable": True,
        }],
        "authority": {
            "mode": "propose_only",
            "allowed_actions": ["inspect", "research", "propose"],
            "allowed_paths": [],
            "approval_state": "not_requested",
            "approval_required": ["write_files", "execute_approved_job"],
        },
        "source_identity": {
            "kind": "github",
            "repository": "owner/repository",
            "commit_sha": "a" * 40,
            "ref": "main",
        },
        "assumptions": [{
            "id": "ASM-01",
            "statement": "The repository default branch is the intended baseline.",
            "confidence": 0.8,
            "evidence_ids": ["EV-01"],
        }],
        "evidence": [{
            "id": "EV-01",
            "kind": "observed",
            "claim": "The selected source revision is pinned to a full commit SHA.",
            "observed_at": now,
        }],
        "dependencies": [{
            "id": "DEP-01",
            "description": "Required CI workflow is available.",
            "status": "unknown",
            "blocking": True,
        }],
        "uncertainties": [{
            "id": "UNC-01",
            "question": "Does the target host satisfy the required runtime prerequisites?",
            "impact": "high",
            "resolution_plan": "Run the approved host preflight and retain its evidence.",
        }],
        "prohibited_actions": ["Do not bypass required reviews or branch protection."],
        "created_at": now,
    }


class ARPSTaskContractTests(unittest.TestCase):
    def test_schema_is_valid_and_accepts_complete_contract(self):
        schema = load_task_contract_schema()
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(valid_contract())
        self.assertEqual(validate_task_contract(valid_contract())["schema_version"], 1)

    def test_rejects_missing_goal_acceptance_or_immutable_constraints(self):
        validator = Draft202012Validator(load_task_contract_schema())
        for field in ("goal", "acceptance_criteria", "immutable_constraints"):
            candidate = valid_contract()
            del candidate[field]
            with self.subTest(field=field):
                self.assertGreater(len(list(validator.iter_errors(candidate))), 0)

    def test_rejects_mutable_constraint_or_unapproved_authority_expansion(self):
        candidate = valid_contract()
        candidate["immutable_constraints"][0]["immutable"] = False
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

        candidate = valid_contract()
        candidate["authority"]["mode"] = "propose_only"
        candidate["authority"]["allowed_actions"].append("write_files")
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

    def test_privileged_actions_cannot_be_self_authorized(self):
        candidate = valid_contract()
        candidate["authority"]["allowed_actions"] = ["inspect", "write_files"]
        candidate["authority"]["approval_state"] = "pending"
        candidate["authority"]["approval_required"] = ["write_files"]
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

        candidate = valid_contract()
        candidate["authority"]["mode"] = "approved_scope"
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

        candidate = valid_contract()
        candidate["authority"]["approval_state"] = "approved"
        candidate["authority"]["approval_id"] = "approval-123"
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

    def test_pending_approval_is_request_only(self):
        candidate = valid_contract()
        candidate["authority"]["approval_state"] = "pending"
        candidate["authority"]["approval_required"] = ["write_files"]
        validated = validate_task_contract(candidate)
        self.assertEqual(validated["authority"]["approval_state"], "pending")
        self.assertEqual(
            validated["authority"]["allowed_actions"],
            ["inspect", "research", "propose"],
        )

    def test_revoked_approval_forces_read_only_mode(self):
        candidate = valid_contract()
        candidate["authority"]["approval_state"] = "revoked"
        candidate["authority"]["mode"] = "propose_only"
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)
        candidate["authority"]["mode"] = "read_only"
        candidate["authority"]["allowed_actions"] = ["inspect", "research"]
        self.assertEqual(validate_task_contract(candidate)["authority"]["mode"], "read_only")

    def test_approved_state_cannot_be_claimed(self):
        candidate = valid_contract()
        candidate["authority"]["approval_state"] = "approved"
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

    def test_rejects_github_source_without_immutable_commit_sha(self):
        candidate = valid_contract()
        candidate["source_identity"].pop("commit_sha")
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

    def test_rejects_unknown_fields_and_invalid_timestamp(self):
        candidate = valid_contract()
        candidate["unexpected"] = True
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

        candidate = valid_contract()
        candidate["created_at"] = "not-a-time"
        with self.assertRaises(TaskContractValidationError):
            validate_task_contract(candidate)

    def test_rejects_duplicate_ids_in_contract_sections(self):
        for field in (
            "acceptance_criteria",
            "immutable_constraints",
            "assumptions",
            "evidence",
            "dependencies",
            "uncertainties",
        ):
            candidate = valid_contract()
            candidate[field].append(copy.deepcopy(candidate[field][0]))
            with self.subTest(field=field):
                with self.assertRaisesRegex(TaskContractValidationError, "duplicate record IDs"):
                    validate_task_contract(candidate)

    def test_rejects_dangling_assumption_evidence_reference(self):
        candidate = valid_contract()
        candidate["assumptions"][0]["evidence_ids"] = ["EV-MISSING"]
        with self.assertRaisesRegex(TaskContractValidationError, "unknown evidence IDs"):
            validate_task_contract(candidate)

    def test_validation_does_not_mutate_or_authorize_contract(self):
        candidate = valid_contract()
        before = copy.deepcopy(candidate)
        validate_task_contract(candidate)
        self.assertEqual(candidate, before)
        self.assertEqual(candidate["authority"]["approval_state"], "not_requested")
        self.assertNotIn("execution_authorized", candidate)


if __name__ == "__main__":
    unittest.main()
