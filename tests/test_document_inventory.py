from __future__ import annotations

import json
import re
import unittest
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs" / "DCP-DOCUMENT-INVENTORY-2026-12-22.json"


class DocumentInventoryTests(unittest.TestCase):
    def test_inventory_covers_all_tracked_document_artifacts(self) -> None:
        data = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], "1.0.0")
        self.assertRegex(data["baseline_main_sha"], r"^[0-9a-f]{40}$")
        rows = data["documents"]
        listed = [row["path"] for row in rows]
        self.assertEqual(len(listed), len(set(listed)))
        expected = set()
        for root in ("docs", "checkpoints", "schemas", ".github/ISSUE_TEMPLATE"):
            folder = ROOT / root
            if folder.exists():
                expected.update(p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in {".md", ".rst", ".txt", ".json", ".yaml", ".yml"})
        expected.add("README.md")
        # The manifest is counted in tracked_document_count but cannot list its own blob SHA.
        expected.discard(MANIFEST.relative_to(ROOT).as_posix())
        self.assertEqual(data["scope"]["tracked_document_count"], len(expected) + 1)
        self.assertEqual(data["scope"]["inventory_document_count"], len(listed))
        self.assertEqual(set(listed), expected)
        for row in rows:
            self.assertTrue((ROOT / PurePosixPath(row["path"])).is_file(), row["path"])
            self.assertTrue(row["category"])
            self.assertTrue(row["owner_workstream"])
            self.assertEqual(row["review_status"], "CONTENT_REVIEW_REQUIRED")

    def test_document_index_relative_links_exist(self) -> None:
        index = (ROOT / "docs" / "INDEX.md").read_text(encoding="utf-8")
        targets = re.findall(r"]\(([^)]+)\)", index)
        missing = []
        for target in targets:
            target = target.split("#", 1)[0]
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (ROOT / "docs" / target).resolve()
            if not resolved.exists():
                missing.append(target)
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
