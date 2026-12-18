"""ARPS-4 bounded experiment and anti-loop tests."""
import unittest
from datetime import datetime, timezone
from uuid import uuid4

from tools.arps.experiment import (
    ExperimentValidationError, compute_experiment_fingerprint,
    load_experiment_schema, validate_experiment,
)
from tests.test_arps_strategy_evaluation import valid_contract, valid_proposal


def experiment_contract():
    contract = valid_contract()
    contract["authority"]["allowed_paths"] = [
        "tools/arps", "tools/arps/tests", "tools/arps/alternate",
    ]
    return contract


def make_experiment(contract, proposal, evidence_ids=None):
    evidence_ids = evidence_ids or ["EV-01"]
    strategy = proposal["strategies"][0]
    hypothesis = proposal["diagnosis"]["hypotheses"][0]
    now = datetime.now(timezone.utc).isoformat()
    action = "inspect"
    scope = ["tools/arps"]
    fingerprint = compute_experiment_fingerprint(
        task_id=contract["task_id"], strategy_id=strategy["id"],
        hypothesis_id=hypothesis["id"], action=action,
        scope=scope, input_evidence_ids=evidence_ids,
    )
    return {
        "schema_version": 1, "experiment_id": str(uuid4()),
        "task_id": contract["task_id"], "strategy_id": strategy["id"],
        "hypothesis_id": hypothesis["id"], "action": action, "scope": scope,
        "input_evidence_ids": evidence_ids, "fingerprint": fingerprint,
        "budget": {"max_attempts": 3, "max_total_duration_seconds": 600, "max_total_cost_units": 10},
        "estimated_duration_seconds": 60, "estimated_cost_units": 1,
        "isolation": "read_only", "rollback_plan": "No mutation occurred; discard temporary observations.",
        "expected_acceptance_criteria_ids": ["AC-01"], "status": "planned",
        "created_at": now,
    }


def completed_record(item, *, duration=10, cost=1, result_evidence_ids=None):
    record = dict(item)
    record["status"] = "failure"
    record["result_evidence_ids"] = result_evidence_ids or ["EV-01"]
    record["actual_duration_seconds"] = duration
    record["actual_cost_units"] = cost
    return record


class ARPSBoundedExperimentTests(unittest.TestCase):
    def test_schema_and_read_only_plan_validate_without_authorizing(self):
        from jsonschema import Draft202012Validator
        Draft202012Validator.check_schema(load_experiment_schema())
        contract = experiment_contract()
        proposal = valid_proposal(contract)
        result = validate_experiment(make_experiment(contract, proposal), contract, proposal, history=[])
        self.assertTrue(result["valid"])
        self.assertFalse(result["execution_authorized"])
        self.assertFalse(result["approval_granted"])
        self.assertEqual(result["remaining_attempts"], 2)

    def test_history_is_explicit_and_scope_is_allowlisted(self):
        contract = experiment_contract()
        proposal = valid_proposal(contract)
        item = make_experiment(contract, proposal)
        with self.assertRaisesRegex(ExperimentValidationError, "history must be a list"):
            validate_experiment(item, contract, proposal, history=None)

        item["scope"] = ["../outside"]
        item["fingerprint"] = compute_experiment_fingerprint(
            task_id=item["task_id"], strategy_id=item["strategy_id"],
            hypothesis_id=item["hypothesis_id"], action=item["action"],
            scope=item["scope"], input_evidence_ids=item["input_evidence_ids"],
        )
        with self.assertRaisesRegex(ExperimentValidationError, "allowed_paths"):
            validate_experiment(item, contract, proposal, history=[])

    def test_history_scope_must_also_be_allowlisted(self):
        contract = experiment_contract()
        proposal = valid_proposal(contract)
        previous = make_experiment(contract, proposal)
        previous["scope"] = ["../outside"]
        previous["fingerprint"] = compute_experiment_fingerprint(
            task_id=previous["task_id"], strategy_id=previous["strategy_id"],
            hypothesis_id=previous["hypothesis_id"], action=previous["action"],
            scope=previous["scope"], input_evidence_ids=previous["input_evidence_ids"],
        )
        with self.assertRaisesRegex(ExperimentValidationError, "history exceeds"):
            validate_experiment(
                make_experiment(contract, proposal), contract, proposal,
                history=[completed_record(previous)],
            )

    def test_rejects_same_fingerprint_retry(self):
        contract = experiment_contract()
        proposal = valid_proposal(contract)
        first = make_experiment(contract, proposal)
        with self.assertRaisesRegex(ExperimentValidationError, "identical experiment"):
            validate_experiment(first, contract, proposal, history=[completed_record(first)])

    def test_retry_requires_new_evidence(self):
        contract = experiment_contract()
        contract["evidence"].append({
            "id": "EV-02", "kind": "test_result",
            "claim": "A new bounded test produced additional evidence.",
            "observed_at": datetime.now(timezone.utc).isoformat(),
        })
        proposal = valid_proposal(contract)
        first = make_experiment(contract, proposal)
        retry = make_experiment(contract, proposal)
        retry["scope"] = ["tools/arps/tests"]
        retry["fingerprint"] = compute_experiment_fingerprint(
            task_id=retry["task_id"], strategy_id=retry["strategy_id"],
            hypothesis_id=retry["hypothesis_id"], action=retry["action"],
            scope=retry["scope"], input_evidence_ids=retry["input_evidence_ids"],
        )
        with self.assertRaisesRegex(ExperimentValidationError, "new evidence ID"):
            validate_experiment(retry, contract, proposal, history=[completed_record(first)])

        proposal["diagnosis"]["hypotheses"][0]["evidence_ids"].append("EV-02")
        proposal["strategies"][0]["evidence_ids"].append("EV-02")
        retry = make_experiment(contract, proposal, ["EV-01", "EV-02"])
        result = validate_experiment(
            retry, contract, proposal,
            history=[completed_record(first, result_evidence_ids=["EV-02"])],
        )
        self.assertTrue(result["valid"])

    def test_retry_evidence_must_be_a_recorded_prior_result(self):
        contract = experiment_contract()
        contract["evidence"].append({
            "id": "EV-02", "kind": "test_result",
            "claim": "Pre-existing but previously unused evidence.",
            "observed_at": datetime.now(timezone.utc).isoformat(),
        })
        proposal = valid_proposal(contract)
        proposal["diagnosis"]["hypotheses"][0]["evidence_ids"].append("EV-02")
        proposal["strategies"][0]["evidence_ids"].append("EV-02")
        first = make_experiment(contract, proposal)
        retry = make_experiment(contract, proposal, ["EV-01", "EV-02"])
        with self.assertRaisesRegex(ExperimentValidationError, "result of a prior experiment"):
            validate_experiment(retry, contract, proposal, history=[completed_record(first)])

    def test_attempt_budget_is_enforced(self):
        contract = experiment_contract()
        for index in range(2, 5):
            contract["evidence"].append({
                "id": f"EV-{index:02d}", "kind": "test_result",
                "claim": f"Historical test evidence {index}.",
                "observed_at": datetime.now(timezone.utc).isoformat(),
            })
        proposal = valid_proposal(contract)
        proposal["diagnosis"]["hypotheses"][0]["evidence_ids"].extend(["EV-02", "EV-03", "EV-04"])
        proposal["strategies"][0]["evidence_ids"].extend(["EV-02", "EV-03", "EV-04"])
        current = make_experiment(contract, proposal)
        history = []
        for index in range(3):
            item = make_experiment(contract, proposal, ["EV-01", f"EV-{index + 2:02d}"])
            item["experiment_id"] = str(uuid4())
            history.append(completed_record(item))
        with self.assertRaisesRegex(ExperimentValidationError, "attempt budget"):
            validate_experiment(current, contract, proposal, history=history)

    def test_budget_cannot_be_expanded_between_attempts(self):
        contract = experiment_contract()
        proposal = valid_proposal(contract)
        first = make_experiment(contract, proposal)
        first["budget"]["max_attempts"] = 1
        retry = make_experiment(contract, proposal, ["EV-01"])
        retry["scope"] = ["tools/arps/alternate"]
        retry["fingerprint"] = compute_experiment_fingerprint(
            task_id=retry["task_id"], strategy_id=retry["strategy_id"],
            hypothesis_id=retry["hypothesis_id"], action=retry["action"],
            scope=retry["scope"], input_evidence_ids=retry["input_evidence_ids"],
        )
        with self.assertRaisesRegex(ExperimentValidationError, "budget cannot be expanded"):
            validate_experiment(retry, contract, proposal, history=[completed_record(first)])

    def test_estimated_usage_must_fit_remaining_total_budget(self):
        contract = experiment_contract()
        contract["evidence"].append({
            "id": "EV-02", "kind": "test_result",
            "claim": "New test evidence.",
            "observed_at": datetime.now(timezone.utc).isoformat(),
        })
        proposal = valid_proposal(contract)
        proposal["diagnosis"]["hypotheses"][0]["evidence_ids"].append("EV-02")
        proposal["strategies"][0]["evidence_ids"].append("EV-02")
        first = make_experiment(contract, proposal)
        retry = make_experiment(contract, proposal, ["EV-01", "EV-02"])
        with self.assertRaisesRegex(ExperimentValidationError, "duration budget would be exceeded"):
            validate_experiment(retry, contract, proposal, history=[completed_record(first, duration=550, cost=1, result_evidence_ids=["EV-02"])])

    def test_privileged_action_cannot_run_under_propose_only(self):
        contract = experiment_contract()
        proposal = valid_proposal(contract)
        item = make_experiment(contract, proposal)
        item["action"] = "write_files"
        item["isolation"] = "approved_sandbox"
        item["fingerprint"] = compute_experiment_fingerprint(
            task_id=item["task_id"], strategy_id=item["strategy_id"],
            hypothesis_id=item["hypothesis_id"], action=item["action"],
            scope=item["scope"], input_evidence_ids=item["input_evidence_ids"],
        )
        with self.assertRaisesRegex(ExperimentValidationError, "ARPS v1 cannot authorize privileged actions"):
            validate_experiment(item, contract, proposal, history=[])

    def test_forged_task_contract_approval_cannot_authorize_experiment(self):
        contract = experiment_contract()
        contract["authority"]["mode"] = "approved_scope"
        contract["authority"]["approval_state"] = "approved"
        contract["authority"]["approval_id"] = "fake-approval"
        proposal = valid_proposal(contract)
        item = make_experiment(contract, proposal)
        with self.assertRaisesRegex(ExperimentValidationError, "invalid strategy proposal"):
            validate_experiment(item, contract, proposal, history=[])

    def test_fingerprint_tampering_is_rejected(self):
        contract = experiment_contract()
        proposal = valid_proposal(contract)
        item = make_experiment(contract, proposal)
        item["fingerprint"] = "0" * 64
        with self.assertRaisesRegex(ExperimentValidationError, "fingerprint"):
            validate_experiment(item, contract, proposal, history=[])


if __name__ == "__main__":
    unittest.main()
