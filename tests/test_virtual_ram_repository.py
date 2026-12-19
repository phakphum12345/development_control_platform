"""Tests for isolated Virtual RAM configuration persistence and recovery."""
import copy
import os
from contextlib import closing
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from tools.virtual_ram.contract import config_digest
from tools.virtual_ram.repository import (
    VirtualRAMBackupError,
    VirtualRAMConfigRepository,
    VirtualRAMRevisionConflict,
    VirtualRAMRepositoryError,
)

VALID = {
    "schema_version": 1,
    "config_id": "123e4567-e89b-42d3-a456-426614174000",
    "revision": 1,
    "preset": "custom",
    "deployment_surfaces": ["dcp_control_panel"],
    "interfaces": ["graphical_ui", "command_line"],
    "modes": ["manual"],
    "capabilities": ["physical_ram_monitor"],
    "governance": {
        "preview_before_apply": True,
        "backup_configuration": True,
        "rollback": True,
        "audit_log_view": True,
        "permission_management_ui": True,
    },
}


class VirtualRAMRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.database = self.root / "vram-config.sqlite3"
        self.repository = VirtualRAMConfigRepository(self.database)

    def tearDown(self):
        self.temporary.cleanup()

    def config(self, revision, *, capabilities=None):
        value = copy.deepcopy(VALID)
        value["revision"] = revision
        if capabilities is not None:
            value["capabilities"] = capabilities
        return value

    def test_save_and_load_round_trip_with_digest_verification(self):
        saved = self.repository.save(self.config(1), expected_revision=0)
        loaded = self.repository.load(VALID["config_id"])
        self.assertEqual(loaded, saved)
        self.assertEqual(
            self.repository.list_history(VALID["config_id"])[0]["digest"],
            config_digest(loaded),
        )

    def test_stale_revision_is_rejected_without_overwriting_current_value(self):
        self.repository.save(self.config(1), expected_revision=0)
        self.repository.save(self.config(2, capabilities=["physical_ram_monitor", "linux_zram"]),
                             expected_revision=1)
        with self.assertRaises(VirtualRAMRevisionConflict):
            self.repository.save(self.config(2, capabilities=["windows_pagefile"]), expected_revision=1)
        self.assertEqual(self.repository.load(VALID["config_id"])["capabilities"],
                         ["linux_zram", "physical_ram_monitor"])

    def test_two_concurrent_writers_cannot_both_commit_same_revision(self):
        self.repository.save(self.config(1), expected_revision=0)
        barrier = threading.Barrier(2)
        outcomes = []
        lock = threading.Lock()

        def writer(capability):
            candidate = self.config(2, capabilities=[capability])
            barrier.wait()
            try:
                self.repository.save(candidate, expected_revision=1)
                result = "saved"
            except VirtualRAMRevisionConflict:
                result = "conflict"
            with lock:
                outcomes.append(result)

        threads = [
            threading.Thread(target=writer, args=("linux_zram",)),
            threading.Thread(target=writer, args=("windows_pagefile",)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertCountEqual(outcomes, ["saved", "conflict"])
        self.assertEqual(self.repository.load(VALID["config_id"])["revision"], 2)

    def test_history_is_bounded_and_rollback_creates_a_new_revision(self):
        bounded = VirtualRAMConfigRepository(self.database, history_limit=2)
        bounded.save(self.config(1), expected_revision=0)
        bounded.save(self.config(2, capabilities=["linux_zram"]), expected_revision=1)
        bounded.save(self.config(3, capabilities=["windows_pagefile"]), expected_revision=2)
        self.assertEqual([item["revision"] for item in bounded.list_history(VALID["config_id"])], [3, 2])
        restored = bounded.rollback(VALID["config_id"], target_revision=2, expected_revision=3)
        self.assertEqual(restored["revision"], 4)
        self.assertEqual(restored["capabilities"], ["linux_zram"])

    def test_named_custom_presets_round_trip_without_changing_active_config(self):
        self.repository.save(self.config(1), expected_revision=0)
        self.repository.save_preset("Laptop profile", self.config(7, capabilities=["linux_zram"]))
        self.repository.save_preset("Desktop profile", self.config(3, capabilities=["windows_pagefile"]))
        self.assertEqual(self.repository.list_presets(), ["Desktop profile", "Laptop profile"])
        loaded = self.repository.load_preset("Laptop profile")
        self.assertEqual(loaded["config"]["revision"], 7)
        self.assertEqual(loaded["config"]["capabilities"], ["linux_zram"])
        self.assertEqual(self.repository.load(VALID["config_id"])["revision"], 1)
        self.assertTrue(self.repository.delete_preset("Laptop profile"))
        self.assertFalse(self.repository.delete_preset("Laptop profile"))

    def test_preset_name_is_bounded_and_rejects_path_like_values(self):
        for name in ("", "../escape", "a/b", "x" * 65, " name"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.repository.save_preset(name, self.config(1))

    @unittest.skipUnless(os.name == "posix", "POSIX file mode check")
    def test_repository_database_is_owner_only_on_posix(self):
        self.assertEqual(os.stat(self.database).st_mode & 0o777, 0o600)

        # Reopening an existing database must re-secure an accidentally
        # permissive mode before SQLite uses it.
        os.chmod(self.database, 0o644)
        reopened = VirtualRAMConfigRepository(self.database)
        self.assertEqual(os.stat(self.database).st_mode & 0o777, 0o600)
        self.assertEqual(reopened.load(VALID["config_id"]), self.repository.load(VALID["config_id"]))

    def test_backup_and_restore_preserve_config_history_presets_and_integrity(self):
        self.repository.save(self.config(1), expected_revision=0)
        self.repository.save(self.config(2, capabilities=["linux_zram"]), expected_revision=1)
        self.repository.save_preset("Recovery profile", self.config(9, capabilities=["windows_pagefile"]))
        backup = self.repository.backup(self.root / "vram-config.backup.sqlite3")
        restored_path = self.root / "restored-vram.sqlite3"
        restored = VirtualRAMConfigRepository.restore_backup(backup, restored_path)
        self.assertEqual(restored.load(VALID["config_id"]), self.repository.load(VALID["config_id"]))
        self.assertEqual(restored.list_history(VALID["config_id"]), self.repository.list_history(VALID["config_id"]))
        self.assertEqual(restored.load_preset("Recovery profile"), self.repository.load_preset("Recovery profile"))

    @unittest.skipUnless(os.name == "posix", "POSIX file mode check")
    def test_backup_and_restored_database_keep_owner_only_permissions(self):
        backup = self.repository.backup(self.root / "private-vram.backup.sqlite3")
        self.assertEqual(os.stat(backup).st_mode & 0o777, 0o600)

        restored_path = self.root / "private-vram-restored.sqlite3"
        VirtualRAMConfigRepository.restore_backup(backup, restored_path)
        self.assertEqual(os.stat(restored_path).st_mode & 0o777, 0o600)

    def test_backup_refuses_overwrite_and_repository_self_target(self):
        self.repository.save(self.config(1), expected_revision=0)
        with self.assertRaises(VirtualRAMBackupError):
            self.repository.backup(self.database)
        target = self.root / "existing.backup"
        target.write_bytes(b"keep")
        with self.assertRaises(VirtualRAMBackupError):
            self.repository.backup(target)
        self.assertEqual(target.read_bytes(), b"keep")

    def test_restore_refuses_existing_target_and_invalid_or_corrupt_backup(self):
        corrupt = self.root / "corrupt.backup"
        corrupt.write_bytes(b"not a sqlite database")
        with self.assertRaises(VirtualRAMBackupError):
            VirtualRAMConfigRepository.restore_backup(corrupt, self.root / "bad-restore.sqlite3")
        existing = self.root / "existing.sqlite3"
        existing.write_bytes(b"untouched")
        valid_backup = self.root / "valid.backup"
        self.repository.save(self.config(1), expected_revision=0)
        self.repository.backup(valid_backup)
        with self.assertRaises(VirtualRAMBackupError):
            VirtualRAMConfigRepository.restore_backup(valid_backup, existing)
        self.assertEqual(existing.read_bytes(), b"untouched")

    def test_tampered_configuration_digest_fails_closed_on_read_and_backup(self):
        self.repository.save(self.config(1), expected_revision=0)
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute(
                "UPDATE configurations SET digest = ? WHERE config_id = ?",
                ("0" * 64, VALID["config_id"]),
            )
            connection.commit()
        with self.assertRaises(VirtualRAMRepositoryError):
            self.repository.load(VALID["config_id"])
        with self.assertRaises(VirtualRAMBackupError):
            self.repository.backup(self.root / "tampered.backup.sqlite3")

    def test_backup_rejects_unexpected_database_objects(self):
        self.repository.save(self.config(1), expected_revision=0)
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute("CREATE TABLE unrelated_data(payload TEXT)")
            connection.commit()
        with self.assertRaises(VirtualRAMBackupError):
            self.repository.backup(self.root / "unexpected-object.backup.sqlite3")

    def test_repository_rejects_symlinked_parent_directory(self):
        real = self.root / "real"
        real.mkdir()
        linked = self.root / "linked"
        try:
            linked.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlink creation is unavailable on this host")
        with self.assertRaises(ValueError):
            VirtualRAMConfigRepository(linked / "unsafe.sqlite3")

    def test_backup_and_restore_reject_symlinked_paths(self):
        self.repository.save(self.config(1), expected_revision=0)
        backup = self.root / "safe.backup.sqlite3"
        self.repository.backup(backup)
        real = self.root / "real-destination"
        real.mkdir()
        linked = self.root / "linked-destination"
        try:
            linked.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlink creation is unavailable on this host")
        with self.assertRaises(ValueError):
            self.repository.backup(linked / "backup.sqlite3")
        with self.assertRaises(ValueError):
            VirtualRAMConfigRepository.restore_backup(backup, linked / "restore.sqlite3")
        link_backup = self.root / "linked-backup.sqlite3"
        try:
            link_backup.symlink_to(backup)
        except (OSError, NotImplementedError):
            self.skipTest("file symlink creation is unavailable on this host")
        with self.assertRaises(ValueError):
            VirtualRAMConfigRepository.restore_backup(link_backup, self.root / "other-restore.sqlite3")

    def test_database_contains_only_vram_configuration_domains(self):
        self.repository.save(self.config(1), expected_revision=0)
        with closing(sqlite3.connect(self.database)) as connection:
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }
        self.assertEqual(tables, {
            "repository_meta", "configurations", "configuration_history", "custom_presets"
        })


if __name__ == "__main__":
    unittest.main()
