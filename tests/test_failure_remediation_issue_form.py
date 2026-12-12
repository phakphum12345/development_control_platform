"""Contract checks for the GitHub Failure / Remediation Issue Form."""
import unittest
from pathlib import Path

import yaml


class FailureRemediationIssueFormTests(unittest.TestCase):
    def test_issue_form_is_valid_yaml_with_unique_required_fields(self):
        path = Path(__file__).resolve().parents[1] / ".github" / "ISSUE_TEMPLATE" / "failure-remediation.yml"
        form = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(form["name"], "Failure / remediation")
        self.assertTrue(form["title"].startswith("[Failure] "))
        body = form["body"]
        self.assertIsInstance(body, list)

        ids = [item["id"] for item in body if "id" in item]
        self.assertEqual(len(ids), len(set(ids)), "Issue form field IDs must be unique")

        required_ids = {
            "subsystem", "failure_class", "evidence", "expected_actual",
            "reproduction", "root_cause_status", "root_cause", "research",
            "severity", "remediation", "dependencies", "acceptance",
            "tests", "documentation", "safety", "duplicate_check",
        }
        self.assertTrue(required_ids.issubset(set(ids)))

        fields = {item["id"]: item for item in body if "id" in item}
        for field_id in required_ids - {"duplicate_check"}:
            self.assertTrue(
                fields[field_id].get("validations", {}).get("required", False),
                f"{field_id} must be required",
            )

        research_text = fields["research"]["attributes"]["description"].lower()
        self.assertIn("official documentation", research_text)
        self.assertIn("canonical url", research_text)
        self.assertIn("version/date", research_text)

        acceptance_text = fields["acceptance"]["attributes"]["label"].lower()
        self.assertIn("acceptance", acceptance_text)

        options = fields["duplicate_check"]["attributes"]["options"]
        self.assertEqual(len(options), 2)
        self.assertTrue(all(option.get("required") for option in options))
        self.assertTrue(any("secrets" in option["label"].lower() for option in options))


if __name__ == "__main__":
    unittest.main()
