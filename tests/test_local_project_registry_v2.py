"""Synthetic tests for offline Local Project Registry v2 quarantine migration."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from tools.local_runner_agent.local_project_registry_v2 import (
    LocalProjectRegistryV2,
    RegistryV2Error,
    migrate_v1_offline,
    preview_v1_migration,
)


class LocalProjectRegistryV2MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.source = self.base / "legacy-v1.json"
        self.original = {
            "version": 1,
            "roots": {"root-a": {"path": "/synthetic/root", "created_at": "2026-01-01T00:00:00Z"}},
            "projects": {"project-a": {
                "root_id": "root-a", "path": "/synthetic/root/app",
                "relative_path": "app", "workspace_id": "legacy-workspace",
                "snapshot_sha256": "a" * 64, "file_count": 1, "total_bytes": 7,
            }},
        }
        self.source.write_text(json.dumps(self.original), encoding="utf-8")
        self.original_bytes = self.source.read_bytes()

    def tearDown(self):
        self.temp.cleanup()

    def test_preview_is_read_only_and_never_assigns_ownership(self):
        preview = preview_v1_migration(self.source)
        self.assertEqual(self.source.read_bytes(), self.original_bytes)
        self.assertEqual(preview["roots_to_quarantine"], 1)
        self.assertEqual(preview["projects_to_quarantine"], 1)
        self.assertEqual(preview["ownership_assignments"], 0)
        self.assertEqual(preview["tenant_adoptions"], 0)
        self.assertEqual(preview["active_projects_after_migration"], 0)

    def test_confirmation_required(self):
        with self.assertRaisesRegex(RegistryV2Error, "confirmation"):
            migrate_v1_offline(self.source, self.base / "v2.json", self.base / "backup.json")

    def test_migration_preserves_source_and_exact_backup_and_quarantines_all(self):
        destination, backup = self.base / "v2.json", self.base / "backup.json"
        result = migrate_v1_offline(self.source, destination, backup, confirm=True)
        self.assertEqual(self.source.read_bytes(), self.original_bytes)
        self.assertEqual(backup.read_bytes(), self.original_bytes)
        self.assertTrue(result["source_unchanged"])
        self.assertTrue(result["backup_verified"])
        self.assertTrue(result["destination_verified"])
        v2 = json.loads(destination.read_text(encoding="utf-8"))
        self.assertEqual(v2["version"], 2)
        self.assertEqual(v2["roots"]["root-a"]["ownership_state"], "quarantined")
        self.assertEqual(v2["projects"]["project-a"]["ownership_state"], "quarantined")
        self.assertEqual(v2["migration"]["tenant_adoptions"], 0)
        registry = LocalProjectRegistryV2(destination)
        self.assertEqual(registry.list_projects(), [])
        with self.assertRaisesRegex(RegistryV2Error, "quarantined"):
            registry.get_project("project-a")
        with self.assertRaisesRegex(RegistryV2Error, "quarantined"):
            registry.resolve_workspace("project-a")

    def test_existing_destination_or_backup_is_never_overwritten(self):
        destination = self.base / "v2.json"
        destination.write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(RegistryV2Error, "already exists"):
            migrate_v1_offline(self.source, destination, self.base / "backup.json", confirm=True)
        self.assertEqual(destination.read_text(encoding="utf-8"), "keep")

    def test_source_destination_and_backup_must_be_distinct(self):
        with self.assertRaisesRegex(RegistryV2Error, "distinct"):
            migrate_v1_offline(self.source, self.source, self.base / "backup.json", confirm=True)

    def test_invalid_or_future_schema_is_rejected(self):
        self.source.write_text(json.dumps({"version": 9, "roots": {}, "projects": {}}), encoding="utf-8")
        with self.assertRaisesRegex(RegistryV2Error, "v1"):
            preview_v1_migration(self.source)

    def test_local_active_flag_cannot_grant_access(self):
        destination = self.base / "v2.json"
        migrate_v1_offline(self.source, destination, self.base / "backup.json", confirm=True)
        raw = json.loads(destination.read_text(encoding="utf-8"))
        raw["projects"]["project-a"]["ownership_state"] = "active"
        destination.write_text(json.dumps(raw), encoding="utf-8")
        registry = LocalProjectRegistryV2(destination)
        self.assertEqual(registry.list_projects(), [])
        with self.assertRaisesRegex(RegistryV2Error, "disabled"):
            registry.get_project("project-a")
        with self.assertRaisesRegex(RegistryV2Error, "disabled"):
            registry.resolve_workspace("project-a")


if __name__ == "__main__":
    unittest.main()
