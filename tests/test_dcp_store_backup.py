import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from tools.dcp_store_backup import BackupSafetyError, create_verified_backup, restore_verified_backup


class DCPStoreBackupTests(unittest.TestCase):
    def _create_source(self, path: Path):
        connection = sqlite3.connect(path)
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("CREATE TABLE parents (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("CREATE TABLE children (id INTEGER PRIMARY KEY, parent_id INTEGER NOT NULL REFERENCES parents(id))")
        connection.execute("INSERT INTO parents VALUES (1, 'sample')")
        connection.execute("INSERT INTO children VALUES (1, 1)")
        connection.execute("PRAGMA user_version=9")
        connection.commit()
        connection.close()

    def test_backup_is_verified_and_restore_rehearsal_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            destination = root / "backup.sqlite3"
            manifest = root / "backup.manifest.json"
            self._create_source(source)
            source_before = sqlite3.connect(source)
            before_tables = source_before.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
            source_before.close()

            result = create_verified_backup(source, destination, manifest)

            self.assertTrue(destination.is_file())
            self.assertTrue(manifest.is_file())
            self.assertEqual(result["backup"]["integrity_check"], ["ok"])
            self.assertEqual(result["backup"]["foreign_key_violations"], 0)
            self.assertTrue(result["restore_rehearsal"]["passed"])
            self.assertEqual(result["backup"]["row_counts"], {"children": 1, "parents": 1})
            self.assertEqual(
                result["restore_rehearsal"]["row_counts"],
                result["backup"]["row_counts"],
            )
            self.assertEqual(result["backup"]["user_version"], 9)
            self.assertEqual(result["backup"]["table_names"], ["children", "parents"])
            self.assertFalse(result["safety"]["source_rows_or_schema_modified"])
            stored = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(stored["backup"]["sha256"], result["backup"]["sha256"])
            self.assertEqual(stored["restore_rehearsal"]["passed"], True)

            source_after = sqlite3.connect(source)
            after_tables = source_after.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
            after_rows = source_after.execute("SELECT value FROM parents").fetchall()
            source_after.close()
            self.assertEqual(before_tables, after_tables)
            self.assertEqual(after_rows, [("sample",)])

    def test_backup_api_captures_uncheckpointed_wal_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "wal-source.sqlite3"
            connection = sqlite3.connect(source)
            mode = connection.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            self.assertEqual(mode.lower(), "wal")
            connection.execute("CREATE TABLE live_rows (value TEXT NOT NULL)")
            connection.execute("INSERT INTO live_rows VALUES ('committed-in-wal')")
            connection.commit()
            self.assertTrue(source.with_name(source.name + "-wal").exists())
            self.assertTrue(source.with_name(source.name + "-shm").exists())

            destination = root / "wal-backup.sqlite3"
            result = create_verified_backup(source, destination)
            backup = sqlite3.connect(destination)
            rows = backup.execute("SELECT value FROM live_rows").fetchall()
            backup.close()
            connection.close()

            self.assertEqual(rows, [("committed-in-wal",)])
            self.assertTrue(result["restore_rehearsal"]["passed"])

    def test_existing_destination_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            destination = root / "backup.sqlite3"
            self._create_source(source)
            destination.write_bytes(b"preserve-existing")
            with self.assertRaises(BackupSafetyError):
                create_verified_backup(source, destination)
            self.assertEqual(destination.read_bytes(), b"preserve-existing")

    def test_existing_manifest_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            destination = root / "backup.sqlite3"
            manifest = root / "backup.manifest.json"
            self._create_source(source)
            manifest.write_text("preserve-existing", encoding="utf-8")
            with self.assertRaises(BackupSafetyError):
                create_verified_backup(source, destination, manifest)
            self.assertFalse(destination.exists())
            self.assertEqual(manifest.read_text(encoding="utf-8"), "preserve-existing")

    def test_refuses_source_with_incomplete_wal_sidecars(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            self._create_source(source)
            source.with_name(source.name + "-wal").write_bytes(b"")
            with self.assertRaises(BackupSafetyError):
                create_verified_backup(source, root / "backup.sqlite3")
            self.assertFalse((root / "backup.sqlite3").exists())

    def test_refuses_source_with_rollback_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            self._create_source(source)
            source.with_name(source.name + "-journal").write_bytes(b"")
            with self.assertRaises(BackupSafetyError):
                create_verified_backup(source, root / "backup.sqlite3")
            self.assertFalse((root / "backup.sqlite3").exists())

    def test_refuses_symlink_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            self._create_source(source)
            link = root / "linked.sqlite3"
            try:
                link.symlink_to(source)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable on this host")
            with self.assertRaises(BackupSafetyError):
                create_verified_backup(link, root / "backup.sqlite3")

    def test_refuses_symlink_destination_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            self._create_source(source)
            real = root / "real"
            real.mkdir()
            link = root / "linked"
            try:
                link.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlink creation is unavailable on this host")
            with self.assertRaises(BackupSafetyError):
                create_verified_backup(source, link / "backup.sqlite3")


    def test_refuses_symlink_wal_sidecar(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            self._create_source(source)
            external = root / "external-wal"
            external.write_bytes(b"external")
            link = source.with_name(source.name + "-wal")
            try:
                link.symlink_to(external)
                source.with_name(source.name + "-shm").write_bytes(b"shared-memory-placeholder")
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable on this host")
            with self.assertRaises(BackupSafetyError):
                create_verified_backup(source, root / "backup.sqlite3")
            self.assertFalse((root / "backup.sqlite3").exists())

    def test_backup_file_is_private_on_posix(self):
        if os.name != "posix":
            self.skipTest("POSIX mode assertion is not applicable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            destination = root / "backup.sqlite3"
            self._create_source(source)
            create_verified_backup(source, destination)
            self.assertEqual(destination.stat().st_mode & 0o777, 0o600)

    def test_cli_failure_does_not_echo_configured_paths(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from tools.dcp_store_backup import BackupSafetyError, main

        output = StringIO()
        with patch("tools.dcp_store_backup.create_verified_backup",
                   side_effect=BackupSafetyError("private-path-marker")):
            with redirect_stdout(output):
                status = main(["--source", "/tmp/source.sqlite3",
                               "--destination", "/tmp/backup.sqlite3"])
        self.assertEqual(status, 1)
        self.assertNotIn("private-path-marker", output.getvalue())
        self.assertIn('"status": "FAILED"', output.getvalue())


    def test_interrupted_online_backup_removes_partial_output_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            destination = root / "backup.sqlite3"
            manifest = root / "backup.manifest.json"
            self._create_source(source)
            source_before = source.read_bytes()

            def interrupted_backup(_source, partial_destination):
                partial_destination.write_bytes(b"partial-backup-data")
                raise OSError("simulated interruption")

            with patch("tools.dcp_store_backup._online_backup",
                       side_effect=interrupted_backup):
                with self.assertRaises(OSError):
                    create_verified_backup(source, destination, manifest)

            self.assertEqual(source.read_bytes(), source_before)
            self.assertFalse(destination.exists())
            self.assertFalse(manifest.exists())

    def test_corrupt_backup_is_rejected_and_exclusive_output_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            destination = root / "backup.sqlite3"
            manifest = root / "backup.manifest.json"
            self._create_source(source)
            source_before = source.read_bytes()

            def corrupt_backup(_source, corrupt_destination):
                corrupt_destination.write_bytes(b"not-a-sqlite-database")

            with patch("tools.dcp_store_backup._online_backup",
                       side_effect=corrupt_backup):
                with self.assertRaises(sqlite3.DatabaseError):
                    create_verified_backup(source, destination, manifest)

            self.assertEqual(source.read_bytes(), source_before)
            self.assertFalse(destination.exists())
            self.assertFalse(manifest.exists())

    def test_failed_isolated_restore_rehearsal_discards_verified_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            destination = root / "backup.sqlite3"
            manifest = root / "backup.manifest.json"
            self._create_source(source)
            source_before = source.read_bytes()
            original_restore = __import__(
                "tools.dcp_store_backup", fromlist=["_restore_rehearsal"]
            )._restore_rehearsal

            def failed_restore(backup, destination_parent):
                result = original_restore(backup, destination_parent)
                result["integrity_check"] = ["simulated-corruption"]
                return result

            with patch("tools.dcp_store_backup._restore_rehearsal",
                       side_effect=failed_restore):
                with self.assertRaises(BackupSafetyError):
                    create_verified_backup(source, destination, manifest)

            self.assertEqual(source.read_bytes(), source_before)
            self.assertFalse(destination.exists())
            self.assertFalse(manifest.exists())


    def test_restore_verified_backup_to_new_location_and_preserves_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            backup = root / "backup.sqlite3"
            restored = root / "restored" / "gateway.sqlite3"
            restored.parent.mkdir()
            self._create_source(source)
            create_verified_backup(source, backup)
            backup_before = backup.read_bytes()
            manifest_before = Path(str(backup) + ".manifest.json").read_bytes()

            result = restore_verified_backup(backup, restored)

            self.assertEqual(result["status"], "RESTORED_VERIFIED")
            self.assertTrue(restored.is_file())
            self.assertEqual(result["sha256"], hashlib.sha256(backup_before).hexdigest())
            self.assertEqual(result["row_counts"], {"children": 1, "parents": 1})
            self.assertEqual(result["integrity_check"], ["ok"])
            self.assertEqual(result["foreign_key_violations"], 0)
            self.assertFalse(result["safety"]["backup_modified"])
            self.assertEqual(backup.read_bytes(), backup_before)
            self.assertEqual(Path(str(backup) + ".manifest.json").read_bytes(), manifest_before)

            restored_db = sqlite3.connect(restored)
            try:
                self.assertEqual(
                    restored_db.execute("SELECT value FROM parents").fetchall(),
                    [("sample",)],
                )
                self.assertEqual(
                    restored_db.execute("SELECT parent_id FROM children").fetchall(),
                    [(1,)],
                )
            finally:
                restored_db.close()

    def test_restore_refuses_existing_destination_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            backup = root / "backup.sqlite3"
            destination = root / "existing.sqlite3"
            self._create_source(source)
            create_verified_backup(source, backup)
            destination.write_bytes(b"preserve-existing")

            with self.assertRaises(BackupSafetyError):
                restore_verified_backup(backup, destination)

            self.assertEqual(destination.read_bytes(), b"preserve-existing")

    def test_restore_rejects_backup_that_no_longer_matches_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            backup = root / "backup.sqlite3"
            destination = root / "restored.sqlite3"
            self._create_source(source)
            create_verified_backup(source, backup)
            with backup.open("ab") as stream:
                stream.write(b"tamper")

            backup_after_tamper = backup.read_bytes()
            with self.assertRaises(BackupSafetyError):
                restore_verified_backup(backup, destination)

            self.assertEqual(backup.read_bytes(), backup_after_tamper)
            self.assertFalse(destination.exists())

    def test_interrupted_restore_removes_only_partial_new_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            backup = root / "backup.sqlite3"
            destination = root / "restored.sqlite3"
            self._create_source(source)
            create_verified_backup(source, backup)
            backup_before = backup.read_bytes()

            def interrupted_restore(_source, partial_destination):
                partial_destination.write_bytes(b"partial-restored-database")
                raise OSError("simulated restore interruption")

            with patch("tools.dcp_store_backup._online_backup",
                       side_effect=interrupted_restore):
                with self.assertRaises(OSError):
                    restore_verified_backup(backup, destination)

            self.assertEqual(backup.read_bytes(), backup_before)
            self.assertFalse(destination.exists())
            self.assertEqual(list(root.glob(".dcp-restore-*.sqlite3")), [])


    def test_cli_restores_verified_backup_to_new_location(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from tools.dcp_store_backup import main

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            backup = root / "backup.sqlite3"
            destination = root / "restored.sqlite3"
            self._create_source(source)
            create_verified_backup(source, backup)

            output = StringIO()
            with redirect_stdout(output):
                status = main([
                    "--restore-from", str(backup),
                    "--destination", str(destination),
                ])

            self.assertEqual(status, 0)
            self.assertTrue(destination.is_file())
            result = json.loads(output.getvalue())
            self.assertEqual(result["status"], "RESTORED_VERIFIED")
            self.assertEqual(result["backup_path"], str(backup))
            self.assertEqual(result["destination_path"], str(destination))
            self.assertFalse(result["source_backup_modified"])


    def test_restore_publication_race_never_overwrites_new_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            backup = root / "backup.sqlite3"
            destination = root / "raced-destination.sqlite3"
            self._create_source(source)
            create_verified_backup(source, backup)
            original_link = os.link

            def race_destination(staging, target):
                target.write_bytes(b"created-by-concurrent-owner")
                return original_link(staging, target)

            with patch("tools.dcp_store_backup.os.link", side_effect=race_destination):
                with self.assertRaises(FileExistsError):
                    restore_verified_backup(backup, destination)

            self.assertEqual(destination.read_bytes(), b"created-by-concurrent-owner")
            self.assertEqual(list(root.glob(".dcp-restore-*.sqlite3")), [])


if __name__ == "__main__":
    unittest.main()
