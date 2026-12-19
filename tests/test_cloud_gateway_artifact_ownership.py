"""Artifact owner scoping and quarantine-first offline migration tests."""

import io
import os
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from unittest import mock
import uuid
from pathlib import Path

from tools.cloud_gateway.artifacts import (
    ArtifactError,
    ArtifactStore,
    ArtifactStoreOwnershipMigrationRequired,
    ARTIFACT_OWNER_MIGRATION_ID,
    migrate_artifact_store_ownership,
)
from tools.cloud_gateway.job_ownership import JobOwner




class SequenceJobStore:
    """Return the canonical owner observed at each fenced lease boundary."""

    def __init__(self, owners):
        self.owners = list(owners)
        self.calls = 0

    @contextmanager
    def lease_guard(self, job_id, worker_id, lease_generation):
        if self.calls >= len(self.owners):
            raise AssertionError("unexpected extra lease validation")
        owner = self.owners[self.calls]
        self.calls += 1
        yield dict(
            owner_kind=owner.owner_kind,
            tenant_id=owner.tenant_id,
            principal_id=owner.principal_id,
        )

class ArtifactOwnerScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "artifacts"
        self.store = ArtifactStore(self.root)
        self.tenant_a = JobOwner.tenant(
            "11111111-1111-4111-8111-111111111111",
            "22222222-2222-4222-8222-222222222222",
        )
        self.tenant_b = JobOwner.tenant(
            "33333333-3333-4333-8333-333333333333",
            "44444444-4444-4444-8444-444444444444",
        )

    def tearDown(self):
        self.temp.cleanup()

    def insert_artifact(self, owner, payload=b"scoped-artifact"):
        artifact_id = str(uuid.uuid4())
        job_id = str(uuid.uuid4())
        job_dir = self.root / job_id
        job_dir.mkdir(mode=0o700, exist_ok=True)
        storage_key = artifact_id + ".blob"
        (job_dir / storage_key).write_bytes(payload)
        import hashlib
        from datetime import datetime, timezone
        with self.store._db() as db:
            db.execute(
                """INSERT INTO artifacts(
                       id,job_id,worker_id,name,storage_key,size,sha256,created_at,
                       owner_kind,tenant_id,principal_id
                   ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    artifact_id, job_id, "test-worker", "private.zip", storage_key,
                    len(payload), hashlib.sha256(payload).hexdigest(),
                    datetime.now(timezone.utc).isoformat(),
                    owner.owner_kind, owner.tenant_id, owner.principal_id,
                ),
            )
        return artifact_id, job_id

    def test_owner_scoped_sql_reads_hide_foreign_and_platform_artifacts(self):
        artifact_id, job_id = self.insert_artifact(self.tenant_a)

        rows = self.store.list_for_owner(job_id, self.tenant_a)
        self.assertEqual([row["id"] for row in rows], [artifact_id])
        self.assertEqual(self.store.list_for_owner(job_id, self.tenant_b), [])
        self.assertEqual(self.store.list_for_job(job_id), [])

        with self.assertRaises(ArtifactError):
            self.store.get_for_owner(artifact_id, self.tenant_b)
        with self.assertRaises(ArtifactError):
            self.store.get(artifact_id)

        metadata, handle = self.store.open_for_owner(artifact_id, self.tenant_a)
        with handle:
            self.assertEqual(handle.read(), b"scoped-artifact")
        self.assertEqual(metadata["job_id"], job_id)

    def test_store_derives_owner_from_fenced_parent_job_and_rechecks_before_commit(self):
        job_id = str(uuid.uuid4())
        stable_jobs = SequenceJobStore([JobOwner.platform(), JobOwner.platform()])
        metadata = self.store.store(
            stable_jobs, job_id, "test-worker", 1,
            "platform-build.zip", io.BytesIO(b"platform-payload"), len(b"platform-payload"),
        )
        self.assertEqual(stable_jobs.calls, 2)
        with self.store._db() as db:
            row = db.execute(
                "SELECT owner_kind,tenant_id,principal_id FROM artifacts WHERE id=?",
                (metadata["id"],),
            ).fetchone()
        self.assertEqual(tuple(row), ("platform", None, None))
        self.assertEqual(self.store.get_for_owner(metadata["id"], JobOwner.platform())[0]["id"], metadata["id"])
        with self.assertRaises(ArtifactError):
            self.store.get_for_owner(metadata["id"], self.tenant_a)

        changed_job_id = str(uuid.uuid4())
        changed_jobs = SequenceJobStore([JobOwner.platform(), self.tenant_a])
        with self.assertRaises(ArtifactError):
            self.store.store(
                changed_jobs, changed_job_id, "test-worker", 1,
                "must-not-publish.zip", io.BytesIO(b"uncommitted"), len(b"uncommitted"),
            )
        self.assertEqual(changed_jobs.calls, 2)
        self.assertEqual(self.store.list_for_job(changed_job_id), [])
        self.assertFalse(list((self.root / changed_job_id).glob("*.tmp")))
        self.assertFalse(list((self.root / changed_job_id).glob("*.blob")))

    def test_owner_scope_is_immutable_and_database_validated(self):
        artifact_id, _ = self.insert_artifact(self.tenant_a)
        with self.store._db() as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(
                    "UPDATE artifacts SET tenant_id=? WHERE id=?",
                    (self.tenant_b.tenant_id, artifact_id),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(
                    """INSERT INTO artifacts(
                           id,job_id,worker_id,name,storage_key,size,sha256,created_at,
                           owner_kind,tenant_id,principal_id
                       ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        str(uuid.uuid4()), str(uuid.uuid4()), "worker", "bad.zip",
                        str(uuid.uuid4()) + ".blob", 1, "0" * 64, "2026-01-01T00:00:00+00:00",
                        "tenant", "x" * 36, self.tenant_a.principal_id,
                    ),
                )

    def create_legacy_database(self, root):
        root.mkdir(parents=True, exist_ok=True)
        database = root / "metadata.sqlite3"
        with sqlite3.connect(database) as db:
            db.execute("""
                CREATE TABLE artifacts (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    worker_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    storage_key TEXT NOT NULL UNIQUE,
                    size INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            artifact_id = str(uuid.uuid4())
            job_id = str(uuid.uuid4())
            db.execute(
                "INSERT INTO artifacts(id,job_id,worker_id,name,storage_key,size,sha256,created_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (
                    artifact_id, job_id, "legacy-worker", "unknown-owner.zip",
                    artifact_id + ".blob", 1, "a" * 64, "2026-01-01T00:00:00+00:00",
                ),
            )
        return database, artifact_id, job_id

    def test_legacy_artifacts_are_quarantined_by_explicit_backup_verified_migration(self):
        root = Path(self.temp.name) / "legacy"
        database, artifact_id, job_id = self.create_legacy_database(root)

        with self.assertRaises(ArtifactStoreOwnershipMigrationRequired):
            ArtifactStore(root)

        self.assertTrue(migrate_artifact_store_ownership(database))
        self.assertTrue(Path(str(database) + ".pre-tenant-ownership.bak").is_file())
        self.assertFalse(migrate_artifact_store_ownership(database))

        store = ArtifactStore(root)
        with store._db() as db:
            row = db.execute(
                "SELECT owner_kind,tenant_id,principal_id FROM artifacts WHERE id=?",
                (artifact_id,),
            ).fetchone()
            self.assertEqual(tuple(row), ("quarantined", None, None))
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

        self.assertEqual(store.list_for_owner(job_id, JobOwner.platform()), [])
        self.assertEqual(store.list_for_owner(job_id, self.tenant_a), [])
        with self.assertRaises(ArtifactError):
            store.get(artifact_id)
        with self.assertRaises(ArtifactError):
            store.get_for_owner(artifact_id, self.tenant_a)

    def test_interrupted_migration_rolls_back_and_resumes_from_verified_backup(self):
        root = Path(self.temp.name) / "interrupted"
        database, artifact_id, _ = self.create_legacy_database(root)

        with mock.patch(
            "tools.cloud_gateway.artifacts._ensure_artifact_owner_objects",
            side_effect=RuntimeError("simulated interruption after ALTER TABLE"),
        ):
            with self.assertRaisesRegex(RuntimeError, "simulated interruption"):
                migrate_artifact_store_ownership(database)

        backup = Path(str(database) + ".pre-tenant-ownership.bak")
        self.assertTrue(backup.is_file())
        with sqlite3.connect(database) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
            self.assertNotIn("owner_kind", columns)
            self.assertIsNotNone(
                db.execute("SELECT 1 FROM artifacts WHERE id=?", (artifact_id,)).fetchone()
            )

        self.assertTrue(migrate_artifact_store_ownership(database))
        store = ArtifactStore(root)
        with store._db() as db:
            row = db.execute(
                "SELECT owner_kind FROM artifacts WHERE id=?", (artifact_id,)
            ).fetchone()
            self.assertEqual(row[0], "quarantined")

    def test_migration_refuses_to_overwrite_a_mismatched_backup(self):
        root = Path(self.temp.name) / "backup-collision"
        database, artifact_id, _ = self.create_legacy_database(root)
        backup = Path(str(database) + ".pre-tenant-ownership.bak")
        with sqlite3.connect(backup) as db:
            db.execute("CREATE TABLE unrelated(value TEXT)")
            db.execute("INSERT INTO unrelated(value) VALUES('do-not-overwrite')")
        if os.name == "posix":
            os.chmod(backup, 0o600)

        with self.assertRaises(FileExistsError):
            migrate_artifact_store_ownership(database)

        with sqlite3.connect(database) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
            self.assertNotIn("owner_kind", columns)
            self.assertIsNotNone(db.execute("SELECT 1 FROM artifacts WHERE id=?", (artifact_id,)).fetchone())
        with sqlite3.connect(backup) as db:
            self.assertEqual(
                db.execute("SELECT value FROM unrelated").fetchone()[0],
                "do-not-overwrite",
            )

    @unittest.skipUnless(os.name == "posix", "POSIX permission check")
    def test_artifact_migration_rejects_permissive_matching_backup(self):
        root = Path(self.temp.name) / "permissive-backup"
        database, artifact_id, _ = self.create_legacy_database(root)
        backup = Path(str(database) + ".pre-tenant-ownership.bak")
        with sqlite3.connect(database) as source, sqlite3.connect(backup) as target:
            source.backup(target)
        os.chmod(backup, 0o644)

        with self.assertRaisesRegex(PermissionError, "owner-only permissions"):
            migrate_artifact_store_ownership(database)

        self.assertEqual(os.stat(backup).st_mode & 0o777, 0o644)
        with sqlite3.connect(database) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
        self.assertNotIn("owner_kind", columns)


    def test_constructor_rejects_owner_migration_checksum_mismatch(self):
        root = Path(self.temp.name) / "checksum"
        store = ArtifactStore(root)
        with store._db() as db:
            db.execute(
                "UPDATE artifact_store_migrations SET checksum='wrong' WHERE migration_id=?",
                (ARTIFACT_OWNER_MIGRATION_ID,),
            )
        with self.assertRaisesRegex(RuntimeError, "checksum mismatch"):
            ArtifactStore(root)


if __name__ == "__main__":
    unittest.main()
