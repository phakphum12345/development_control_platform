from __future__ import annotations
import hashlib
import json
import unittest
from copy import deepcopy

from tools.repository_assurance_contract import AssuranceContractError, SCHEMA, validate_assurance_envelope

REPOSITORY = "owner/calendar"
SHA = "a" * 40
OTHER_SHA = "b" * 40
EVENT = "pull_request"


def make_envelope(*, result="PASS", head_sha=SHA, complete=True, include_run=True):
    required = [{"workflow_id": 123, "name": "Build"}]
    results = []
    missing = []
    if include_run:
        conclusion = {
            "PASS": "success", "FAIL": "failure", "SKIPPED": "skipped",
            "STALE": "success", "UNKNOWN": None, "INSUFFICIENT_EVIDENCE": "neutral",
            "PENDING": None,
        }[result]
        status = "in_progress" if result == "PENDING" else "completed"
        actual_sha = OTHER_SHA if result == "STALE" else head_sha
        actual_result = "STALE" if actual_sha != SHA else result
        results.append({
            "workflow_id": 123, "name": "Build", "run_id": 1, "run_number": 1,
            "run_attempt": 1, "event": EVENT, "head_sha": actual_sha,
            "status": status, "conclusion": conclusion, "result": actual_result,
        })
    else:
        missing = deepcopy(required)
    aggregate = result if include_run else "INSUFFICIENT_EVIDENCE"
    if not complete:
        aggregate = "INSUFFICIENT_EVIDENCE"
    payload = {
        "schema": SCHEMA, "repository_full_name": REPOSITORY, "source_sha": SHA,
        "event": EVENT, "complete_snapshot": complete, "required_workflows": required,
        "missing_required_workflows": missing, "workflow_results": results, "status": aggregate,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    payload["evidence_id"] = hashlib.sha256(canonical).hexdigest()
    return payload


def validate(payload, **kwargs):
    expected = {"expected_repository": REPOSITORY, "expected_sha": SHA, "expected_event": EVENT}
    expected.update(kwargs)
    return validate_assurance_envelope(payload, **expected)


class RepositoryAssuranceContractTests(unittest.TestCase):
    def test_valid_pass_envelope_is_accepted(self):
        self.assertEqual(validate(make_envelope())["status"], "PASS")

    def test_fail_status_is_preserved_not_promoted(self):
        self.assertEqual(validate(make_envelope(result="FAIL"))["status"], "FAIL")

    def test_pending_status_is_preserved(self):
        self.assertEqual(validate(make_envelope(result="PENDING"))["status"], "PENDING")

    def test_skipped_status_is_not_pass(self):
        self.assertEqual(validate(make_envelope(result="SKIPPED"))["status"], "SKIPPED")

    def test_stale_sha_is_preserved(self):
        self.assertEqual(validate(make_envelope(result="STALE"))["status"], "STALE")

    def test_missing_required_workflow_is_insufficient(self):
        self.assertEqual(validate(make_envelope(include_run=False))["status"], "INSUFFICIENT_EVIDENCE")

    def test_incomplete_snapshot_is_insufficient(self):
        self.assertEqual(validate(make_envelope(complete=False))["status"], "INSUFFICIENT_EVIDENCE")

    def test_digest_tampering_is_rejected(self):
        payload = make_envelope()
        payload["status"] = "FAIL"
        with self.assertRaises(AssuranceContractError):
            validate(payload)

    def test_repository_mismatch_is_rejected(self):
        with self.assertRaises(AssuranceContractError):
            validate(make_envelope(), expected_repository="owner/other")

    def test_source_sha_mismatch_is_rejected(self):
        with self.assertRaises(AssuranceContractError):
            validate(make_envelope(), expected_sha=OTHER_SHA)

    def test_event_mismatch_is_rejected(self):
        with self.assertRaises(AssuranceContractError):
            validate(make_envelope(), expected_event="push")

    def test_wrong_event_inside_result_is_rejected(self):
        payload = make_envelope()
        payload["workflow_results"][0]["event"] = "push"
        with self.assertRaises(AssuranceContractError):
            validate(payload)

    def test_same_name_wrong_workflow_id_is_rejected(self):
        payload = make_envelope()
        payload["workflow_results"][0]["workflow_id"] = 999
        with self.assertRaises(AssuranceContractError):
            validate(payload)

    def test_aggregate_status_cannot_be_forged(self):
        payload = make_envelope()
        payload["status"] = "FAIL"
        body = {key: value for key, value in payload.items() if key != "evidence_id"}
        payload["evidence_id"] = hashlib.sha256(
            json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(AssuranceContractError):
            validate(payload)

    def test_duplicate_workflow_results_are_rejected(self):
        payload = make_envelope()
        payload["workflow_results"].append(deepcopy(payload["workflow_results"][0]))
        body = {key: value for key, value in payload.items() if key != "evidence_id"}
        payload["evidence_id"] = hashlib.sha256(
            json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(AssuranceContractError):
            validate(payload)

    def test_missing_workflow_name_mismatch_is_rejected(self):
        payload = make_envelope(include_run=False)
        payload["missing_required_workflows"][0]["name"] = "Other Workflow"
        body = {key: value for key, value in payload.items() if key != "evidence_id"}
        payload["evidence_id"] = hashlib.sha256(
            json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(AssuranceContractError):
            validate(payload)

    def test_unknown_top_level_fields_are_rejected(self):
        payload = make_envelope()
        payload["secret"] = "must-not-be-carried"
        with self.assertRaises(AssuranceContractError):
            validate(payload)


if __name__ == "__main__":
    unittest.main()
