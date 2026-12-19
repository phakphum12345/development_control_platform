"""Contract tests for DCP Infrastructure Manager; fake provider only."""
import os
import sqlite3
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from tools.cloud_gateway.infrastructure import (
    FakeInfrastructureProvider, InfrastructureManager, InfrastructureStore,
    InfrastructureStoreOwnershipMigrationRequired, LifecycleConflict,
    ResourceNotFound, migrate_infrastructure_store_ownership,
)


class InfrastructureManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.provider = FakeInfrastructureProvider()
        self.database = Path(self.temp.name) / "infra.sqlite3"
        self.store = InfrastructureStore(self.database)
        self.manager = InfrastructureManager(self.store, {"fake": self.provider})

    def tearDown(self):
        self.temp.cleanup()

    def create(self, key="infra-create-0001"):
        return self.manager.create(target_os="linux",
            image_id="dcp-linux-ubuntu-24.04", template_id="flutter-linux-small",
            idempotency_key=key)

    def assert_provider_and_inventory_state(self, row, expected_state):
        inventory = self.manager.get(row["id"])
        provider = self.provider.resources[row["provider_resource_id"]]
        self.assertEqual(inventory["state"], expected_state)
        self.assertEqual(provider["state"], expected_state)
        observed = self.manager.inspect(row["id"])
        self.assertEqual(observed["state"], expected_state)
        self.assertEqual(self.provider.resources[row["provider_resource_id"]]["state"],
                         expected_state)

    def test_catalog_is_provider_neutral_and_external_provisioning_disabled(self):
        catalog = self.manager.catalog()
        self.assertEqual(catalog["providers"][0]["id"], "fake")
        self.assertFalse(catalog["provisioning_enabled"])
        self.assertEqual(len(catalog["images"]), 3)
        self.assertEqual(len(catalog["templates"]), 3)

    def test_fake_lifecycle_keeps_provider_inventory_and_audit_in_sync(self):
        row, created = self.create()
        self.assertTrue(created)
        self.assertEqual(row["state"], "provisioned")
        resource_id = row["id"]
        self.assert_provider_and_inventory_state(row, "provisioned")

        row = self.manager.start(resource_id)
        self.assert_provider_and_inventory_state(row, "running")

        row = self.manager.stop(resource_id)
        self.assert_provider_and_inventory_state(row, "stopped")

        row = self.manager.restart(resource_id)
        self.assert_provider_and_inventory_state(row, "running")

        row = self.manager.delete(resource_id)
        self.assert_provider_and_inventory_state(row, "deleted")
        calls_before_repeat_delete = list(self.provider.calls)
        self.assertEqual(self.manager.delete(resource_id)["state"], "deleted")
        self.assertEqual(self.provider.calls, calls_before_repeat_delete)

        events = [event["event"] for event in self.store.events(resource_id)]
        self.assertEqual(events, [
            "resource_created", "running", "stopped", "running", "deleted"
        ])

        reopened_store = InfrastructureStore(self.database)
        persisted = reopened_store.get(resource_id)
        self.assertEqual(persisted["state"], "deleted")
        self.assertEqual(
            [event["event"] for event in reopened_store.events(resource_id)], events
        )

    def test_idempotency_returns_existing_without_second_provider_create(self):
        first, created = self.create()
        second, created_again = self.create()
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual([c[0] for c in self.provider.calls].count("create"), 1)

    def test_idempotency_key_cannot_be_reused_for_different_request(self):
        self.create()
        with self.assertRaises(LifecycleConflict):
            self.manager.create(target_os="windows", image_id="dcp-windows-2025",
                template_id="flutter-windows-small", idempotency_key="infra-create-0001")

    def test_image_and_template_os_must_match(self):
        with self.assertRaisesRegex(ValueError, "match target OS"):
            self.manager.create(target_os="linux", image_id="dcp-linux-ubuntu-24.04",
                template_id="flutter-windows-small", idempotency_key="infra-mismatch-001")

    def test_invalid_transitions_are_rejected_before_provider_side_effects(self):
        row, _ = self.create()
        calls_before = list(self.provider.calls)
        with self.assertRaises(LifecycleConflict):
            self.manager.stop(row["id"])
        self.assertEqual(self.provider.calls, calls_before)
        provider_row = self.provider.resources[row["provider_resource_id"]]
        self.assertEqual(provider_row["state"], "provisioned")
        self.assertEqual(self.manager.get(row["id"])["state"], "provisioned")

        self.manager.delete(row["id"])
        calls_after_delete = list(self.provider.calls)
        with self.assertRaises(LifecycleConflict):
            self.manager.start(row["id"])
        self.assertEqual(self.provider.calls, calls_after_delete)

    def test_unknown_resource_is_not_silently_accepted(self):
        with self.assertRaises(ResourceNotFound):
            self.manager.inspect("missing-resource")

    def test_new_infrastructure_rows_have_explicit_platform_owner_scope(self):
        row = self.create()
        with self.store.db() as conn:
            stored = conn.execute(
                "SELECT owner_kind FROM infrastructure_resources WHERE id=?",
                (row["id"],),
            ).fetchone()
        self.assertEqual(stored["owner_kind"], "platform")
        self.assertEqual(len(self.store.events(row["id"])), 1)

    def test_legacy_infrastructure_rows_are_quarantined_and_hidden(self):
        path = Path(self.temp.name) / "legacy-infra.sqlite3"
        resource_id = "legacy-resource-001"
        with sqlite3.connect(path) as conn:
            conn.execute("""
                CREATE TABLE infrastructure_resources (
                    id TEXT PRIMARY KEY,idempotency_key TEXT UNIQUE NOT NULL,
                    provider_id TEXT NOT NULL,provider_resource_id TEXT NOT NULL,
                    target_os TEXT NOT NULL,image_id TEXT NOT NULL,template_id TEXT NOT NULL,
                    state TEXT NOT NULL,metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,updated_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE infrastructure_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,resource_id TEXT NOT NULL,
                    event TEXT NOT NULL,detail_json TEXT NOT NULL,created_at TEXT NOT NULL
                )
            """)
            conn.execute(
                "INSERT INTO infrastructure_resources VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (resource_id, "legacy-key-001", "fake", "fake-legacy-001", "linux",
                 "dcp-linux-ubuntu-24.04", "flutter-linux-small", "running",
                 "{}", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
            )
            conn.execute(
                "INSERT INTO infrastructure_audit(resource_id,event,detail_json,created_at) "
                "VALUES(?,?,?,?)",
                (resource_id, "resource_created", "{}", "2026-01-01T00:00:00+00:00"),
            )

        with self.assertRaises(InfrastructureStoreOwnershipMigrationRequired):
            InfrastructureStore(path)
        self.assertTrue(migrate_infrastructure_store_ownership(path))
        self.assertFalse(migrate_infrastructure_store_ownership(path))
        self.assertTrue(Path(str(path) + ".pre-platform-owner.bak").is_file())

        store = InfrastructureStore(path)
        with store.db() as conn:
            owner = conn.execute(
                "SELECT owner_kind FROM infrastructure_resources WHERE id=?",
                (resource_id,),
            ).fetchone()[0]
        self.assertEqual(owner, "quarantined")
        self.assertIsNone(store.get(resource_id))
        self.assertEqual(store.list_resources(), [])
        self.assertEqual(store.events(resource_id), [])
        with self.assertRaises(LifecycleConflict):
            store.by_key("legacy-key-001")
        with self.assertRaises(ResourceNotFound):
            store.transition(resource_id, "stopped")

        provider = FakeInfrastructureProvider()
        manager = InfrastructureManager(store, {"fake": provider})
        with self.assertRaises(LifecycleConflict):
            manager.create(
                target_os="linux",
                image_id="dcp-linux-ubuntu-24.04",
                template_id="flutter-linux-small",
                idempotency_key="legacy-key-001",
            )
        self.assertEqual(provider.calls, [])

    def test_infrastructure_owner_scope_is_immutable_and_checksum_is_verified(self):
        row = self.create()
        with self.store.db() as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "UPDATE infrastructure_resources SET owner_kind='quarantined' WHERE id=?",
                    (row["id"],),
                )
        with self.store.db() as conn:
            conn.execute(
                "UPDATE infrastructure_migrations SET checksum='wrong' "
                "WHERE migration_id='infrastructure-platform-owner-v1'"
            )
        with self.assertRaisesRegex(RuntimeError, "checksum mismatch"):
            InfrastructureStore(self.database)

    def test_interrupted_infrastructure_migration_rolls_back_and_retries(self):
        path = Path(self.temp.name) / "interrupted-infra.sqlite3"
        resource_id = "legacy-resource-interrupted"
        with sqlite3.connect(path) as conn:
            conn.execute("""
                CREATE TABLE infrastructure_resources (
                    id TEXT PRIMARY KEY,idempotency_key TEXT UNIQUE NOT NULL,
                    provider_id TEXT NOT NULL,provider_resource_id TEXT NOT NULL,
                    target_os TEXT NOT NULL,image_id TEXT NOT NULL,template_id TEXT NOT NULL,
                    state TEXT NOT NULL,metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,updated_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                INSERT INTO infrastructure_resources VALUES(?,?,?,?,?,?,?,?,?,?,?)
            """, (resource_id, "legacy-interrupted-key", "fake", "fake-legacy", "linux",
                  "dcp-linux-ubuntu-24.04", "flutter-linux-small", "running", "{}",
                  "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"))

        with mock.patch(
            "tools.cloud_gateway.infrastructure._ensure_infra_owner_schema",
            side_effect=RuntimeError("simulated migration interruption"),
        ):
            with self.assertRaisesRegex(RuntimeError, "simulated migration interruption"):
                migrate_infrastructure_store_ownership(path)

        backup = Path(str(path) + ".pre-platform-owner.bak")
        self.assertTrue(backup.is_file())
        with sqlite3.connect(path) as conn:
            columns = {row[1] for row in conn.execute("PRAGMA table_info(infrastructure_resources)")}
            self.assertNotIn("owner_kind", columns)
            self.assertIsNotNone(
                conn.execute(
                    "SELECT 1 FROM infrastructure_resources WHERE id=?", (resource_id,)
                ).fetchone()
            )

        self.assertTrue(migrate_infrastructure_store_ownership(path))
        store = InfrastructureStore(path)
        with store.db() as conn:
            owner = conn.execute(
                "SELECT owner_kind FROM infrastructure_resources WHERE id=?", (resource_id,)
            ).fetchone()[0]
        self.assertEqual(owner, "quarantined")
        self.assertIsNone(store.get(resource_id))

    def test_infrastructure_migration_refuses_to_overwrite_mismatched_backup(self):
        path = Path(self.temp.name) / "backup-conflict.sqlite3"
        with sqlite3.connect(path) as conn:
            conn.execute("""
                CREATE TABLE infrastructure_resources (
                    id TEXT PRIMARY KEY,idempotency_key TEXT UNIQUE NOT NULL,
                    provider_id TEXT NOT NULL,provider_resource_id TEXT NOT NULL,
                    target_os TEXT NOT NULL,image_id TEXT NOT NULL,template_id TEXT NOT NULL,
                    state TEXT NOT NULL,metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,updated_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE infrastructure_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,resource_id TEXT NOT NULL,
                    event TEXT NOT NULL,detail_json TEXT NOT NULL,created_at TEXT NOT NULL
                )
            """)
        backup = Path(str(path) + ".pre-platform-owner.bak")
        with sqlite3.connect(backup) as conn:
            conn.execute("CREATE TABLE unrelated(value TEXT)")
            conn.execute("INSERT INTO unrelated(value) VALUES('preserve-me')")
        if os.name == "posix":
            os.chmod(backup, 0o600)
        with self.assertRaises(FileExistsError):
            migrate_infrastructure_store_ownership(path)
        with sqlite3.connect(path) as conn:
            cols = {row[1] for row in conn.execute("PRAGMA table_info(infrastructure_resources)")}
            self.assertNotIn("owner_kind", cols)
        with sqlite3.connect(backup) as conn:
            self.assertEqual(
                conn.execute("SELECT value FROM unrelated").fetchone()[0],
                "preserve-me",
            )


    @unittest.skipUnless(os.name == "posix", "POSIX permission check")
    def test_infrastructure_migration_rejects_permissive_matching_backup(self):
        path = Path(self.temp.name) / "legacy-permissive-backup.sqlite3"
        with sqlite3.connect(path) as source:
            source.execute("""CREATE TABLE infrastructure_resources (
                id TEXT PRIMARY KEY,idempotency_key TEXT UNIQUE NOT NULL,
                provider_id TEXT NOT NULL,provider_resource_id TEXT NOT NULL,
                target_os TEXT NOT NULL,image_id TEXT NOT NULL,template_id TEXT NOT NULL,
                state TEXT NOT NULL,metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL,updated_at TEXT NOT NULL
            )""")
        backup = Path(str(path) + ".pre-platform-owner.bak")
        with sqlite3.connect(path) as source, sqlite3.connect(backup) as target:
            source.backup(target)
        os.chmod(backup, 0o644)

        with self.assertRaisesRegex(PermissionError, "owner-only permissions"):
            migrate_infrastructure_store_ownership(path)

        self.assertEqual(os.stat(backup).st_mode & 0o777, 0o644)
        with sqlite3.connect(path) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(infrastructure_resources)")}
        self.assertNotIn("owner_kind", columns)

    def test_external_provider_fails_closed_when_provisioning_disabled(self):
        class External(FakeInfrastructureProvider):
            provider_id = "external"
        external = External()
        manager = InfrastructureManager(self.store, {"external": external},
                                        default_provider="external", provisioning_enabled=False)
        with self.assertRaisesRegex(Exception, "disabled"):
            manager.create(target_os="linux", image_id="dcp-linux-ubuntu-24.04",
                template_id="flutter-linux-small", idempotency_key="external-create-001")
        self.assertEqual(external.calls, [])


if __name__ == "__main__":
    unittest.main()
