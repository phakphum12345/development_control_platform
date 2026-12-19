"""Project Intelligence v1 output contract regression tests."""
import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from tools.project_intelligence import discover_project

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas" / "project-intelligence-result.schema.json").read_text(encoding="utf-8"))


class ProjectIntelligenceResultContractTests(unittest.TestCase):
    def test_schema_is_valid_and_existing_discovery_output_matches(self):
        Draft202012Validator.check_schema(SCHEMA)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text("value = 1\\n", encoding="utf-8")
            (root / "pyproject.toml").write_text('[project]\\ndependencies = ["fastapi"]\\n', encoding="utf-8")
            result = discover_project(root)
        errors = list(Draft202012Validator(SCHEMA).iter_errors(result))
        self.assertEqual(errors, [], [error.message for error in errors])

    def test_inventory_pass_is_not_compatibility_or_toolchain_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(json.dumps({"dependencies": {"react": "^19"}}), encoding="utf-8")
            result = discover_project(root)
        self.assertEqual(result["status"], "pass")
        detection = result["inventory"]["framework_detection"]
        self.assertEqual(detection["toolchain_readiness"], "NOT_CHECKED")
        self.assertFalse(detection["execution_performed"])
        self.assertEqual(result["runner_profile"]["execution_mode"], "dry-run")
        self.assertTrue(result["runner_profile"]["approval_required_for_execution"])
        self.assertIn("PASS means bounded inventory completed, not that the project builds or tests pass.", result["notes"])

    def test_accepts_manifest_paths_longer_than_the_previous_artificial_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text("<main>hello</main>", encoding="utf-8")
            result = discover_project(root)
        result["inventory"]["manifests"] = [{
            "path": "nested/" + ("segment/" * 270) + "package.json",
            "kind": "node",
        }]
        self.assertGreater(len(result["inventory"]["manifests"][0]["path"]), 2048)
        errors = list(Draft202012Validator(SCHEMA).iter_errors(result))
        self.assertEqual(errors, [], [error.message for error in errors])

    def test_closed_contract_rejects_undeclared_compatibility_authority_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text("<main>hello</main>", encoding="utf-8")
            result = discover_project(root)
        result["inventory"]["framework_detection"]["compatibility_status"] = "supported"
        errors = list(Draft202012Validator(SCHEMA).iter_errors(result))
        self.assertTrue(any("Additional properties are not allowed" in error.message for error in errors))


if __name__ == "__main__":
    unittest.main()
