"""Structural validation for the source-backed UXQA matrix."""
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas" / "uxqa-browser-matrix.schema.json").read_text(encoding="utf-8"))
MATRIX = json.loads((ROOT / "docs" / "DCP-UXQA-SUPPORTED-MATRIX.json").read_text(encoding="utf-8"))


class UXQAMatrixTests(unittest.TestCase):
    def test_schema_is_valid_and_matrix_matches_it(self):
        Draft202012Validator.check_schema(SCHEMA)
        errors = sorted(Draft202012Validator(SCHEMA, format_checker=FormatChecker()).iter_errors(MATRIX), key=lambda e: list(e.path))
        self.assertEqual(errors, [], [error.message for error in errors])

    def test_configured_engines_do_not_claim_native_safari_or_mobile_support(self):
        engines = {item["engine"]: item for item in MATRIX["engines"]}
        self.assertEqual(set(engines), {"chromium", "firefox", "webkit", "safari_native"})
        self.assertEqual(engines["safari_native"]["coverage_status"], "not_tested")
        self.assertFalse(MATRIX["policy"]["webkit_is_native_safari"])
        platforms = {item["platform"]: item for item in MATRIX["platform_profiles"]}
        self.assertEqual(platforms["android_physical"]["coverage_status"], "not_tested")
        self.assertEqual(platforms["ios_physical"]["coverage_status"], "not_tested")

    def test_viewport_emulation_is_not_real_device_certification(self):
        widths = {item["width_css_px"] for item in MATRIX["viewport_profiles"]}
        self.assertEqual(widths, {360, 768, 1366})
        self.assertFalse(MATRIX["policy"]["real_device_certification_claimed"])

    def test_accessibility_scope_does_not_claim_wcag_conformance(self):
        accessibility = MATRIX["accessibility_profiles"]
        self.assertEqual(accessibility["coverage_status"], "partial_smoke_only")
        self.assertIn("WCAG_conformance", accessibility["not_tested"])
        self.assertFalse(MATRIX["policy"]["production_support_claimed"])


if __name__ == "__main__":
    unittest.main()
