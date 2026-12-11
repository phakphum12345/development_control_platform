import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.dcp_store_inventory import (
    build_inventory,
    discover_store_targets,
    inspect_sqlite,
)


class DCPStoreInventoryTests(unittest.TestCase):
    def test_default_paths_match_gateway_store_composition(self):
        targets = {item.name: item for item in discover_store_targets({})}
        self.assertEqual(str(targets["gateway_runner_store"].path), "dcp-gateway.sqlite3")
        self.assertEqual(str(targets["job_store"].path), "dcp-gateway.sqlite3.jobs")
        self.assertEqual(str(targets["runner_registry"].path), "dcp-gateway.sqlite3.runners")
        self.assertEqual(str(targets["terminal_template_store"].path), "dcp-gateway.sqlite3.terminal")
        self.assertEqual(str(targets["terminal_grant_store"].path), "dcp-gateway.sqlite3.terminal-grants")
        self.assertEqual(str(targets["infrastructure_gate_store"].path), "dcp-gateway.sqlite3.gates")
        self.assertEqual(str(targets["infrastructure_store"].path), "dcp-gateway.sqlite3.infra")
        self.assertEqual(targets["artifact_metadata"].path.name, "metadata.sqlite3")
        self.assertEqual(targets["artifact_metadata"].path.parent.name, "dcp-gateway.sqlite3.artifacts")

    def test_environment_overrides_and_optional_stores_are_reported(self):
        env = {
            "DCP_GATEWAY_DATABASE": "/var/tmp/gateway.db",
            "DCP_GATEWAY_JOBS_DATABASE": "/var/tmp/jobs.db",
            "DCP_GATEWAY_ARTIFACTS_ROOT": "/var/tmp/artifacts",
            "DCP_DOCUMENT_WORKFLOW_DATABASE": "/var/tmp/docs.db",
            "DCP_LOCAL_PROJECT_REGISTRY": "/var/tmp/projects.json",
            "DCP_OIDC_SESSION_DB_PATH": "/var/tmp/oidc.sqlite",
            "DCP_DOCUMENT_WORKFLOW_JOURNAL": "/var/tmp/docs.writer",
        }
        targets = {item.name: item for item in discover_store_targets(env)}
        self.assertEqual(str(targets["job_store"].path), "/var/tmp/jobs.db")
        self.assertEqual(str(targets["artifact_metadata"].path), "/var/tmp/artifacts/metadata.sqlite3")
        self.assertTrue(targets["document_workflow_store"].optional)
        self.assertEqual(targets["local_project_registry"].kind, "json")
        self.assertEqual(str(targets["oidc_session_store"].path), "/var/tmp/oidc.sqlite")
        self.assertEqual(str(targets["document_workflow_journal"].path), "/var/tmp/docs.writer")

    def test_existing_database_is_inspected_read_only_without_reading_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "existing.sqlite3"
            connection = sqlite3.connect(path)
            connection.execute("CREATE TABLE sample (secret_value TEXT)")
            connection.execute("INSERT INTO sample VALUES ('must-not-be-returned')")
            connection.execute("PRAGMA user_version = 7")
            connection.commit()
            connection.close()
            before = path.read_bytes()
            result = inspect_sqlite(path)
            after = path.read_bytes()
            self.assertEqual(result["status"], "READ_ONLY_OK")
            self.assertEqual(result["user_version"], 7)
            self.assertEqual(result["table_names"], ["sample"])
            self.assertNotIn("must-not-be-returned", json.dumps(result))
            self.assertEqual(before, after)
            self.assertFalse(path.with_name(path.name + "-wal").exists())
            self.assertFalse(path.with_name(path.name + "-shm").exists())
            self.assertFalse(path.with_name(path.name + "-journal").exists())

    def test_missing_database_is_not_created(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "not-created.sqlite3"
            result = inspect_sqlite(path)
            self.assertEqual(result["status"], "MISSING")
            self.assertFalse(path.exists())

    def test_symlink_is_refused_without_following_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.sqlite3"
            sqlite3.connect(target).close()
            link = root / "link.sqlite3"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable on this host")
            result = inspect_sqlite(link)
            self.assertEqual(result["status"], "REFUSED_SYMLINK")

    def test_any_sqlite_sidecar_is_marked_for_review_without_opening(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wal.sqlite3"
            sqlite3.connect(path).close()
            path.with_name(path.name + "-wal").write_bytes(b"")
            result = inspect_sqlite(path)
            self.assertEqual(result["status"], "SIDECAR_REQUIRES_REVIEW")

    def test_parent_symlink_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir()
            db = real / "db.sqlite3"
            sqlite3.connect(db).close()
            link_dir = root / "linked"
            try:
                link_dir.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlink creation is unavailable on this host")
            result = inspect_sqlite(link_dir / "db.sqlite3")
            self.assertEqual(result["status"], "REFUSED_SYMLINK")

    def test_inventory_declares_non_mutating_behavior(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "gateway.sqlite3"
            sqlite3.connect(db).close()
            inventory = build_inventory({"DCP_GATEWAY_DATABASE": str(db)})
            self.assertFalse(inventory["mutations_performed"])
            self.assertFalse(inventory["database_rows_read"])
            self.assertFalse(inventory["secrets_read"])
            self.assertEqual(inventory["schema"], "dcp.store-inventory.v1")
            self.assertGreaterEqual(inventory["summary"]["total"], 8)


if __name__ == "__main__":
    unittest.main()
