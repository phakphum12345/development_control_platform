from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.audit_test_inventory import inventory_repository


class AuditTestInventoryTests(unittest.TestCase):
    def _root(self) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "tests").mkdir()
        return root

    def test_inventory_counts_test_definitions_and_lifecycle_hooks_without_importing(self):
        root = self._root()
        (root / "tests" / "test_sample.py").write_text(
            "import subprocess\n"
            "import unittest\n"
            "class SampleTests(unittest.TestCase):\n"
            "    def setUp(self):\n"
            "        self.value = 1\n"
            "    @unittest.skipIf(False, 'host-specific')\n"
            "    def test_one(self):\n"
            "        self.skipTest('runtime condition')\n"
            "    def helper(self):\n"
            "        subprocess.run(['echo', 'not executed'])\n"
            "def setUpModule():\n"
            "    pass\n"
            "def test_module_level():\n"
            "    pass\n",
            encoding="utf-8",
        )

        report = inventory_repository(root)

        self.assertEqual(report["module_count"], 1)
        self.assertEqual(report["parse_error_count"], 0)
        self.assertEqual(report["test_definition_count"], 2)
        self.assertEqual(report["lifecycle_hook_count"], 2)
        self.assertEqual(report["skip_decorator_count"], 1)
        self.assertEqual(report["runtime_skip_call_count"], 1)
        self.assertEqual(report["subprocess_call_count"], 1)
        self.assertEqual(
            [item["name"] for item in report["modules"][0]["tests"]],
            ["SampleTests.test_one", "test_module_level"],
        )
        self.assertIn("source_declarations_only", report["inventory_kind"])

    def test_inventory_records_class_level_skip_decorators(self):
        root = self._root()
        (root / "tests" / "test_class_skip.py").write_text(
            "import unittest\n"
            "@unittest.skip('host-only class')\n"
            "class HostOnlyTests(unittest.TestCase):\n"
            "    def test_host_case(self):\n"
            "        pass\n",
            encoding="utf-8",
        )

        report = inventory_repository(root)

        self.assertEqual(report["test_definition_count"], 1)
        self.assertEqual(report["skip_decorator_count"], 1)
        self.assertEqual(
            report["modules"][0]["skip_decorators"][0]["function"],
            "HostOnlyTests",
        )

    def test_inventory_reports_pytest_fixture_and_parametrize_decorators(self):
        root = self._root()
        (root / "tests" / "test_pytest.py").write_text(
            "import pytest\n"
            "@pytest.fixture\n"
            "def sample():\n"
            "    return 1\n"
            "@pytest.mark.parametrize('value', [1, 2])\n"
            "def test_value(value):\n"
            "    assert value\n",
            encoding="utf-8",
        )

        report = inventory_repository(root)

        self.assertEqual(report["pytest_fixture_count"], 1)
        self.assertEqual(report["parametrize_decorator_count"], 1)
        self.assertEqual(report["test_definition_count"], 1)

    def test_inventory_records_parse_errors_instead_of_silently_skipping_modules(self):
        root = self._root()
        (root / "tests" / "test_broken.py").write_text(
            "def test_broken(:\n    pass\n",
            encoding="utf-8",
        )

        report = inventory_repository(root)

        self.assertEqual(report["module_count"], 1)
        self.assertEqual(report["parse_error_count"], 1)
        self.assertIn("SyntaxError", report["modules"][0]["parse_error"])

    def test_inventory_estimates_unittest_inherited_test_methods(self):
        root = self._root()
        (root / "tests" / "test_inheritance.py").write_text(
            "import unittest\n"
            "class BaseTests(unittest.TestCase):\n"
            "    def test_base(self): pass\n"
            "    def test_override(self): pass\n"
            "class ChildTests(BaseTests):\n"
            "    def test_override(self): pass\n"
            "    def test_child(self): pass\n",
            encoding="utf-8",
        )

        report = inventory_repository(root)
        module = report["modules"][0]

        self.assertEqual(report["test_definition_count"], 4)
        self.assertEqual(module["unittest_test_case_class_count"], 2)
        self.assertEqual(module["unittest_discovery_test_count"], 5)
        self.assertEqual(module["inherited_test_method_count"], 1)
        child = next(item for item in module["unittest_test_classes"] if item["class"] == "ChildTests")
        self.assertEqual(child["inherited_test_methods"], ["test_base"])
        self.assertEqual(child["overridden_test_methods"], ["test_override"])
        self.assertEqual(child["unittest_discovery_method_count"], 3)

    def test_inventory_includes_test_methods_in_non_testcase_mixins(self):
        root = self._root()
        (root / "tests" / "test_mixins.py").write_text(
            "import unittest\n"
            "class SharedAssertions:\n"
            "    def test_shared(self): pass\n"
            "    def test_overridden(self): pass\n"
            "class ConcreteTests(unittest.TestCase, SharedAssertions):\n"
            "    def test_overridden(self): pass\n"
            "    def test_concrete(self): pass\n",
            encoding="utf-8",
        )

        report = inventory_repository(root)
        module = report["modules"][0]
        concrete = next(
            item for item in module["unittest_test_classes"]
            if item["class"] == "ConcreteTests"
        )

        self.assertEqual(report["test_definition_count"], 4)
        self.assertEqual(module["unittest_test_case_class_count"], 1)
        self.assertEqual(module["unittest_discovery_test_count"], 3)
        self.assertEqual(module["inherited_test_method_count"], 1)
        self.assertEqual(module["overridden_test_method_count"], 1)
        self.assertEqual(concrete["inherited_test_methods"], ["test_shared"])
        self.assertEqual(concrete["overridden_test_methods"], ["test_overridden"])
        self.assertIn("SharedAssertions", concrete["mro"])
        self.assertEqual(module["unresolved_test_case_bases"], [])

    def test_inventory_respects_mro_precedence_across_multiple_mixins(self):
        root = self._root()
        (root / "tests" / "test_mixin_order.py").write_text(
            "import unittest\n"
            "class FirstMixin:\n"
            "    def test_precedence(self): pass\n"
            "class SecondMixin:\n"
            "    def test_precedence(self): pass\n"
            "    def test_second(self): pass\n"
            "class ConcreteTests(unittest.TestCase, FirstMixin, SecondMixin):\n"
            "    def test_concrete(self): pass\n",
            encoding="utf-8",
        )

        module = inventory_repository(root)["modules"][0]
        concrete = module["unittest_test_classes"][0]

        self.assertEqual(module["unittest_discovery_test_count"], 3)
        self.assertEqual(concrete["inherited_test_methods"], [
            "test_precedence", "test_second"
        ])
        self.assertLess(
            concrete["mro"].index("FirstMixin"),
            concrete["mro"].index("SecondMixin"),
        )

    def test_inventory_collapses_duplicate_test_method_definitions(self):
        root = self._root()
        (root / "tests" / "test_duplicate.py").write_text(
            "import unittest\n"
            "class DuplicateTests(unittest.TestCase):\n"
            "    def test_same(self): pass\n"
            "    def test_same(self): pass\n",
            encoding="utf-8",
        )

        report = inventory_repository(root)
        module = report["modules"][0]

        self.assertEqual(report["test_definition_count"], 2)
        self.assertEqual(module["unittest_test_method_definition_count"], 2)
        self.assertEqual(module["unittest_duplicate_test_definition_count"], 1)
        self.assertEqual(module["unittest_discovery_test_count"], 1)
        self.assertEqual(module["unittest_duplicate_test_definitions"], [
            {"class": "DuplicateTests", "method": "test_same", "definition_count": 2}
        ])
        self.assertTrue(report["test_count_reconciliation"]["arithmetic_reconciles"])

    def test_inventory_does_not_claim_collection_or_execution(self):
        root = self._root()
        (root / "tests" / "test_empty.py").write_text(
            "def helper():\n    return None\n",
            encoding="utf-8",
        )

        report = inventory_repository(root)
        encoded = json.dumps(report)

        self.assertEqual(report["test_definition_count"], 0)
        self.assertIn("do not establish actual test-runner collection", encoded)
        self.assertEqual(report["inventory_kind"], "source_declarations_only")


if __name__ == "__main__":
    unittest.main()
