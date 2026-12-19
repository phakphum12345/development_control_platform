"""Offline JobStore ownership migration tests using disposable SQLite databases."""
import os
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.cloud_gateway.job_ownership import (
    JOB_OWNER_MIGRATION_CHECKSUM,
    JOB_OWNER_MIGRATION_ID,
    migrate_job_store_ownership,
)


class JobStoreOwnershipMigrationTests(unittest.TestCase):
    def make_legacy_database(self, directory, *, partial_owner=False):
        path = Path(directory) / "jobs.sqlite3"
        with closing(sqlite3.connect(path)) as db, db:
            owner_column = ", owner_kind TEXT" if partial_owner else ""
            db.execute(
                "CREATE TABLE jobs (id TEXT PRIMARY KEY, idem TEXT UNIQUE NOT NULL, "
                "fingerprint TEXT NOT NULL, repository TEXT NOT NULL, commit_sha TEXT NOT NULL, "
                "target TEXT NOT NULL, state TEXT NOT NULL, payload TEXT NOT NULL, "
                "created_at TEXT NOT NULL, updated_at TEXT NOT NULL" + owner_column + ")"
            )
            db.execute(
                "INSERT INTO jobs(id,idem,fingerprint,repository,commit_sha,target,state,payload,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                ("legacy-job-1", "legacy-key", "fp", "org/repo", "a" * 40, "test",
                 "queued", '{"source_type":"github"}', "2026-12-01T00:00:00+00:00",
                 "2026-12-01T00:00:00+00:00"),
            )
        return path

    def test_migration_quarantines_legacy_rows_and_creates_verified_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_legacy_database(directory)
            self.assertTrue(migrate_job_store_ownership(str(path)))
            backup = Path(str(path) + ".pre-tenant-ownership.bak")
            self.assertTrue(backup.is_file())
            with closing(sqlite3.connect(path)) as db, db:
                owner = db.execute(
                    "SELECT owner_kind,tenant_id,principal_id FROM jobs WHERE id='legacy-job-1'"
                ).fetchone()
                ledger = db.execute(
                    "SELECT checksum FROM job_store_migrations WHERE migration_id=?",
                    (JOB_OWNER_MIGRATION_ID,),
                ).fetchone()
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            with closing(sqlite3.connect(backup)) as db, db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM jobs WHERE id='legacy-job-1'").fetchone()[0], 1
                )
            self.assertEqual(owner, ("quarantined", None, None))
            self.assertEqual(ledger[0], JOB_OWNER_MIGRATION_CHECKSUM)
            self.assertFalse(migrate_job_store_ownership(str(path)))

    def test_backup_collision_fails_before_schema_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_legacy_database(directory)
            backup = Path(str(path) + ".pre-tenant-ownership.bak")
            backup.write_text("preserve existing backup", encoding="utf-8")
            if os.name == "posix":
                os.chmod(backup, 0o600)
            with self.assertRaises(FileExistsError):
                migrate_job_store_ownership(str(path))
            with closing(sqlite3.connect(path)) as db, db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
            self.assertNotIn("owner_kind", columns)
            self.assertEqual(backup.read_text(encoding="utf-8"), "preserve existing backup")


    @unittest.skipUnless(os.name == "posix", "POSIX permission check")
    def test_matching_backup_with_group_or_other_permissions_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_legacy_database(directory)
            backup = Path(str(path) + ".pre-tenant-ownership.bak")
            with closing(sqlite3.connect(path)) as source, closing(
                sqlite3.connect(backup)
            ) as target:
                source.backup(target)
            os.chmod(backup, 0o644)

            with self.assertRaisesRegex(PermissionError, "owner-only permissions"):
                migrate_job_store_ownership(str(path))

            self.assertEqual(os.stat(backup).st_mode & 0o777, 0o644)
            with closing(sqlite3.connect(path)) as db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
            self.assertNotIn("owner_kind", columns)


    def test_valid_but_mismatched_backup_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_legacy_database(directory)
            backup = Path(str(path) + ".pre-tenant-ownership.bak")
            with closing(sqlite3.connect(backup)) as db, db:
                db.execute("CREATE TABLE unrelated (value TEXT NOT NULL)")
                db.execute("INSERT INTO unrelated(value) VALUES('preserve')")
            if os.name == "posix":
                os.chmod(backup, 0o600)
            with self.assertRaises(FileExistsError):
                migrate_job_store_ownership(str(path))
            with closing(sqlite3.connect(path)) as db, db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
            self.assertNotIn("owner_kind", columns)
            with closing(sqlite3.connect(backup)) as db, db:
                self.assertEqual(
                    db.execute("SELECT value FROM unrelated").fetchone()[0], "preserve"
                )

    def test_interrupted_migration_rolls_back_schema_and_preserves_complete_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_legacy_database(directory)
            with patch(
                "tools.cloud_gateway.job_ownership.ensure_job_owner_schema",
                side_effect=RuntimeError("simulated migration interruption"),
            ):
                with self.assertRaisesRegex(RuntimeError, "simulated migration interruption"):
                    migrate_job_store_ownership(str(path))
            with closing(sqlite3.connect(path)) as db, db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
                self.assertEqual(db.execute("SELECT state FROM jobs WHERE id='legacy-job-1'").fetchone()[0], "queued")
            self.assertNotIn("owner_kind", columns)
            backup = Path(str(path) + ".pre-tenant-ownership.bak")
            self.assertTrue(backup.is_file())
            with closing(sqlite3.connect(backup)) as db, db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            # The complete backup from the interrupted attempt is reusable only
            # because it exactly matches the rolled-back source database.
            self.assertTrue(migrate_job_store_ownership(str(path)))
            with closing(sqlite3.connect(path)) as db, db:
                owner = db.execute(
                    "SELECT owner_kind,tenant_id,principal_id FROM jobs WHERE id='legacy-job-1'"
                ).fetchone()
            self.assertEqual(owner, ("quarantined", None, None))

    def test_partial_owner_schema_requires_manual_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_legacy_database(directory, partial_owner=True)
            with self.assertRaisesRegex(RuntimeError, "Partial JobStore owner schema"):
                migrate_job_store_ownership(str(path))
            self.assertFalse(Path(str(path) + ".pre-tenant-ownership.bak").exists())

    def test_migration_checksum_mismatch_fails_closed_on_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_legacy_database(directory)
            self.assertTrue(migrate_job_store_ownership(str(path)))
            with closing(sqlite3.connect(path)) as db, db:
                db.execute(
                    "UPDATE job_store_migrations SET checksum='bad' WHERE migration_id=?",
                    (JOB_OWNER_MIGRATION_ID,),
                )
            with self.assertRaisesRegex(RuntimeError, "checksum mismatch"):
                migrate_job_store_ownership(str(path))


    def test_verified_backup_restores_to_isolated_disposable_database(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.make_legacy_database(directory)
            self.assertTrue(migrate_job_store_ownership(str(path)))

            backup_path = Path(str(path) + ".pre-tenant-ownership.bak")
            restored_path = Path(directory) / "restored-jobs.sqlite3"
            self.assertNotEqual(path.resolve(), restored_path.resolve())
            self.assertFalse(restored_path.exists())

            with closing(sqlite3.connect(backup_path)) as backup_db, closing(
                sqlite3.connect(restored_path)
            ) as restored_db:
                backup_db.backup(restored_db)
                self.assertEqual(
                    restored_db.execute("PRAGMA integrity_check").fetchone()[0], "ok"
                )
                restored_columns = {
                    row[1] for row in restored_db.execute("PRAGMA table_info(jobs)")
                }
                self.assertNotIn("owner_kind", restored_columns)
                restored_job = restored_db.execute(
                    "SELECT id,state,repository FROM jobs WHERE id='legacy-job-1'"
                ).fetchone()

            self.assertEqual(restored_job, ("legacy-job-1", "queued", "org/repo"))

            # The restore target is separate: the migrated source must retain
            # its quarantine state and ownership migration ledger.
            with closing(sqlite3.connect(path)) as migrated_db, migrated_db:
                migrated_owner = migrated_db.execute(
                    "SELECT owner_kind,tenant_id,principal_id FROM jobs WHERE id='legacy-job-1'"
                ).fetchone()
                migration_count = migrated_db.execute(
                    "SELECT COUNT(*) FROM job_store_migrations WHERE migration_id=?",
                    (JOB_OWNER_MIGRATION_ID,),
                ).fetchone()[0]
                self.assertEqual(
                    migrated_db.execute("PRAGMA integrity_check").fetchone()[0], "ok"
                )

            self.assertEqual(migrated_owner, ("quarantined", None, None))
            self.assertEqual(migration_count, 1)


if __name__ == "__main__":
    unittest.main()
