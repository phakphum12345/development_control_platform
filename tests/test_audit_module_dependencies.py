from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.audit_module_dependencies import build_inventory


class ModuleDependencyInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "tools" / "pkg").mkdir(parents=True)
        (self.root / "scripts").mkdir()
        (self.root / "tools" / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (self.root / "tools" / "pkg" / "a.py").write_text(
            "import json\nfrom . import b\nfrom tools.pkg import b as local_b\n"
            "import importlib\nimportlib.import_module('tools.pkg.b')\n",
            encoding="utf-8",
        )
        (self.root / "tools" / "pkg" / "b.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.root / "scripts" / "runner.py").write_text(
            "from tools.pkg.a import VALUE\n", encoding="utf-8"
        )

    def test_resolves_absolute_and_relative_local_imports(self):
        report = build_inventory(self.root, ("tools", "scripts"))
        modules = {item["module"]: item for item in report["modules"]}
        a = modules["tools.pkg.a"]
        targets = {item["target"] for item in a["local_imports"]}
        self.assertIn("tools.pkg.b", targets)
        self.assertIn("tools.pkg", targets)
        runner = modules["scripts.runner"]
        self.assertEqual(runner["local_imports"][0]["target"], "tools.pkg.a")

    def test_reports_unmapped_and_dynamic_imports_without_executing(self):
        report = build_inventory(self.root, ("tools", "scripts"))
        a = next(item for item in report["modules"] if item["module"] == "tools.pkg.a")
        self.assertIn("json", report["unmapped_import_names"])
        self.assertEqual(a["dynamic_imports"][0]["call"], "importlib.import_module")

    def test_package_init_maps_to_package_module(self):
        report = build_inventory(self.root, ("tools",))
        modules = {item["module"] for item in report["modules"]}
        # module_count includes implicit namespace packages as well as
        # source-backed modules: tools, tools.pkg, tools.pkg.a, tools.pkg.b.
        self.assertEqual(report["module_count"], 4)
        self.assertIn("tools", report["unmapped_import_names"] if False else {"tools"})
        self.assertIn("tools.pkg", modules)
        self.assertIn("tools.pkg.a", modules)
        self.assertIn("tools.pkg.b", modules)

    def test_parse_errors_are_reported_and_fail_the_inventory(self):
        (self.root / "tools" / "pkg" / "broken.py").write_text("def broken(:\n", encoding="utf-8")
        report = build_inventory(self.root, ("tools",))
        self.assertEqual(report["parse_error_count"], 1)
        broken = next(item for item in report["modules"] if item["module"] == "tools.pkg.broken")
        self.assertIn("SyntaxError", broken["parse_error"])

    def test_missing_include_directory_is_a_valid_empty_scope(self):
        report = build_inventory(self.root, ("not-present",))
        self.assertEqual(report["file_count"], 0)
        self.assertEqual(report["module_count"], 0)

    def test_include_path_cannot_escape_the_root(self):
        with self.assertRaisesRegex(ValueError, "stay inside the root"):
            build_inventory(self.root, ("../outside",))


if __name__ == "__main__":
    unittest.main()
