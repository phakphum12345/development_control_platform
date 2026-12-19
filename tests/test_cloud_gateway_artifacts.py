"""ArtifactStore tests for ownership, bounded uploads, checksums, and retention."""
import hashlib
import io
import tempfile
import unittest
import uuid
from pathlib import Path

from tools.cloud_gateway.artifacts import ArtifactError, ArtifactStore
from tools.cloud_gateway.job_control import JobStore


class ArtifactStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.jobs = JobStore(str(self.root / "jobs.sqlite3"))
        self.artifacts = ArtifactStore(self.root / "artifacts", max_artifact_bytes=2048)
        self.job, _ = self.jobs.create_platform({
            "repository": "owner/repo", "commit_sha": "a" * 40, "target": "build"
        }, "artifact-test-key-001")
        self.claimed = self.jobs.claim("runner-artifact")
        self.assertEqual(self.claimed["id"], self.job["id"])

    def tearDown(self):
        self.temp.cleanup()

    def test_stores_hash_and_returns_immutable_metadata(self):
        payload = b"flutter-build-output"
        metadata = self.artifacts.store(
            self.jobs, self.job["id"], "runner-artifact", self.claimed["lease_generation"], "app-release.apk",
            io.BytesIO(payload), len(payload),
        )
        self.assertEqual(metadata["sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(metadata["size"], len(payload))
        self.assertEqual(self.artifacts.list_for_job(self.job["id"])[0]["id"], metadata["id"])
        read_metadata, handle = self.artifacts.open(metadata["id"])
        with handle:
            self.assertEqual(handle.read(), payload)
        self.assertEqual(read_metadata["name"], "app-release.apk")

    def test_rejects_path_names_oversize_and_non_owner(self):
        payload = b"payload"
        with self.assertRaises(ArtifactError):
            self.artifacts.store(self.jobs, self.job["id"], "runner-artifact", self.claimed["lease_generation"],
                                 "../escape.apk", io.BytesIO(payload), len(payload))
        with self.assertRaises(ArtifactError):
            self.artifacts.store(self.jobs, self.job["id"], "other-runner", self.claimed["lease_generation"],
                                 "app.apk", io.BytesIO(payload), len(payload))
        with self.assertRaises(ArtifactError):
            self.artifacts.store(self.jobs, self.job["id"], "runner-artifact", self.claimed["lease_generation"],
                                 "huge.bin", io.BytesIO(b"x" * 2049), 2049)

    def test_rejects_truncated_upload_and_removes_all_partial_files_and_empty_directory(self):
        job_dir = self.artifacts.root / self.job["id"]
        with self.assertRaises(ArtifactError):
            self.artifacts.store(
                self.jobs,
                self.job["id"],
                "runner-artifact",
                self.claimed["lease_generation"],
                "partial.zip",
                io.BytesIO(b"x"),
                10,
            )

        self.assertEqual(self.artifacts.list_for_job(self.job["id"]), [])
        self.assertFalse(list(self.artifacts.root.rglob("*.tmp")))
        self.assertFalse(list(self.artifacts.root.rglob("*.blob")))
        self.assertFalse(job_dir.exists())

    def test_rejects_invalid_artifact_id(self):
        with self.assertRaises(ArtifactError):
            self.artifacts.get("../../metadata.sqlite3")


    def test_download_rejects_blob_tampering(self):
        payload = b"original-build-output"
        metadata = self.artifacts.store(
            self.jobs, self.job["id"], "runner-artifact", self.claimed["lease_generation"], "bundle.zip",
            io.BytesIO(payload), len(payload),
        )
        _, path = self.artifacts.get(metadata["id"])
        path.write_bytes(b"tampered-build-output")
        with self.assertRaises(ArtifactError):
            self.artifacts.open(metadata["id"])


    def test_stale_generation_cannot_publish_artifact_after_same_worker_reclaim(self):
        first_generation = self.claimed["lease_generation"]
        checkpoint = {
            "version": 1, "step": "ready-to-finish", "safe_to_resume": True,
            "data": {"outcome": "succeeded", "result": {}},
        }
        self.jobs.checkpoint(self.job["id"], "runner-artifact", first_generation, 1, checkpoint)
        with self.jobs.db() as db:
            db.execute("UPDATE jobs SET lease_until=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", self.job["id"]))
        self.assertEqual(self.jobs.recover_expired_leases()[0]["state"], "retry_wait")
        with self.jobs.db() as db:
            db.execute("UPDATE jobs SET retry_after=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", self.job["id"]))
        reclaimed = self.jobs.claim("runner-artifact")
        self.assertGreater(reclaimed["lease_generation"], first_generation)
        with self.assertRaises(ArtifactError):
            self.artifacts.store(
                self.jobs, self.job["id"], "runner-artifact", first_generation,
                "stale-upload.zip", io.BytesIO(b"stale"), 5,
            )
        self.assertEqual(self.artifacts.list_for_job(self.job["id"]), [])

if __name__ == "__main__":
    unittest.main()
