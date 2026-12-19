"""Tests for the local-first DCP job queue; no repository code is executed."""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, current_thread
import json
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from contextlib import closing
from pathlib import Path
from tools.cloud_gateway.job_control import JobConflict, JobNotFound, JobStore, JobStoreOwnershipMigrationRequired
from tools.cloud_gateway.job_ownership import JobOwner, tenant_submission_identity
from tools.cloud_gateway.terminal_catalog import preview_template
from tools.cloud_gateway.terminal_execution_contract import template_version_digest
from tools.cloud_gateway.terminal_grants import TerminalGrantStore

SHA = "a" * 40

class JobStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = JobStore(str(Path(self.tmp.name) / "jobs.sqlite3"))
        self.payload = {"repository": "owner/repo", "commit_sha": SHA, "target": "test"}

    def tearDown(self):
        self.tmp.cleanup()

    def create(self, key="job-key-0001"):
        return self.store.create_platform(self.payload, key)

    def test_idempotent_create_and_event(self):
        first, created = self.create()
        again, created_again = self.create()
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first["id"], again["id"])
        self.assertEqual(first["state"], "queued")
        self.assertEqual(first["attempt_count"], 0)
        self.assertEqual(first["max_attempts"], 3)
        self.assertEqual(self.store.events(first["id"])[0]["event"], "queued")

    def test_conflicting_idempotency_and_invalid_payload(self):
        self.create()
        with self.assertRaises(JobConflict):
            self.store.create_platform({**self.payload, "target": "build"}, "job-key-0001")
        with self.assertRaises(ValueError):
            self.store.create_platform({**self.payload, "commit_sha": "bad"}, "job-key-0002")


    def test_accepts_static_and_vite_web_targets(self):
        for target in ("build_static_web", "build_vite"):
            with self.subTest(target=target):
                row, created = self.store.create_platform(
                    {**self.payload, "target": target}, f"job-key-{target}"
                )
                self.assertTrue(created)
                self.assertEqual(row["target"], target)

    def test_local_folder_accepts_playwright_target_only_for_static_test_flow(self):
        payload = {
            "source_type": "local_folder",
            "project_id": "12345678-1234-4234-8234-123456789abc",
            "snapshot_sha256": "d" * 64,
            "target": "test_static_web",
        }
        row, created = self.store.create_platform(payload, "local-folder-playwright-01")
        self.assertTrue(created)
        self.assertEqual(row["target"], "test_static_web")
        self.assertEqual(row["payload"]["source_type"], "local_folder")

    def test_local_folder_job_uses_immutable_snapshot_identity(self):
        project_id = "12345678-1234-4234-8234-123456789abc"
        payload = {
            "source_type": "local_folder",
            "project_id": project_id,
            "snapshot_sha256": "b" * 64,
            "target": "build_static_web",
        }
        row, created = self.store.create_platform(payload, "local-folder-job-01")
        self.assertTrue(created)
        self.assertEqual(row["payload"]["source_type"], "local_folder")
        self.assertEqual(row["payload"]["source_id"], project_id)
        self.assertEqual(row["payload"]["source_sha256"], "b" * 64)
        self.assertEqual(row["repository"], "local-folder/" + project_id)
        self.assertRegex(row["commit_sha"], r"^[0-9a-f]{40}$")
        again, created_again = self.store.create_platform(payload, "local-folder-job-01")
        self.assertFalse(created_again)
        self.assertEqual(again["id"], row["id"])

    def test_local_folder_job_rejects_invalid_snapshot_and_non_web_targets(self):
        base = {
            "source_type": "local_folder",
            "project_id": "12345678-1234-4234-8234-123456789abc",
            "snapshot_sha256": "c" * 64,
            "target": "build_static_web",
        }
        for payload in (
            {**base, "snapshot_sha256": "bad"},
            {**base, "project_id": "../outside"},
            {**base, "target": "build_android"},
            {**base, "path": "C:/Users/owner"},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.store.create_platform(payload, "local-folder-invalid-" + str(len(json.dumps(payload))))

    def _terminal_payload(self):
        project_id = str(uuid.uuid4())
        workspace_id = str(uuid.uuid4())
        authorization_id = str(uuid.uuid4())
        parameters = {}
        template = preview_template("git_status", parameters)
        return {
            "source_type": "terminal_script",
            "project_id": project_id,
            "workspace_id": workspace_id,
            "snapshot_sha256": "d" * 64,
            "target": "terminal_script",
            "template_id": "git_status",
            "parameters": parameters,
            "authorization_id": authorization_id,
            "template_digest": template_version_digest("git_status", parameters),
            "parameters_sha256": TerminalGrantStore.parameters_digest(template["parameter_values"]),
        }

    def test_terminal_job_rejects_until_trusted_catalog_enables_execution(self):
        payload = self._terminal_payload()
        with self.assertRaisesRegex(ValueError, "execution is disabled"):
            self.store.create_platform(payload, "terminal-disabled-job-01")

    def test_terminal_job_requires_exact_typed_fields_and_rejects_browser_shell(self):
        payload = self._terminal_payload()
        with self.assertRaisesRegex(ValueError, "typed, app-authorized"):
            self.store.create_platform({**payload, "shell": "whoami"}, "terminal-shell-job-01")
        github_payload = {
            "repository": "owner/repo", "commit_sha": SHA, "target": "terminal_script",
        }
        with self.assertRaisesRegex(ValueError, "app-authorized local project"):
            self.store.create_platform(github_payload, "terminal-github-job-01")

    def test_enabled_terminal_job_is_bound_to_project_workspace_and_typed_template(self):
        payload = self._terminal_payload()
        enabled_preview = preview_template("git_status", {})
        enabled_preview["execution_enabled"] = True
        with patch("tools.cloud_gateway.job_control.preview_template", return_value=enabled_preview):
            job, created = self.store.create_platform(payload, "terminal-enabled-job-01")
        self.assertTrue(created)
        self.assertEqual(job["target"], "terminal_script")
        self.assertEqual(job["payload"]["source_type"], "terminal_script")
        self.assertEqual(job["payload"]["project_id"], payload["project_id"])
        self.assertEqual(job["payload"]["workspace_id"], payload["workspace_id"])
        self.assertEqual(job["payload"]["authorization_id"], payload["authorization_id"])
        claimed = self.store.claim("terminal-runner", 30, ["terminal_script"])
        self.assertEqual(claimed["id"], job["id"])
        self.assertEqual(claimed["payload"]["template_id"], "git_status")

    def test_claim_heartbeat_logs_and_finish(self):
        job, _ = self.create()
        claimed = self.store.claim("local-worker-1")
        self.assertEqual(claimed["id"], job["id"])
        self.store.heartbeat(job["id"], "local-worker-1", self.store.get(job["id"])["lease_generation"])
        self.store.append_log(job["id"], "local-worker-1", self.store.get(job["id"])["lease_generation"], "tests started")
        done = self.store.finish(job["id"], "local-worker-1", self.store.get(job["id"])["lease_generation"], "succeeded", {"exit_code": 0})
        self.assertEqual(done["state"], "succeeded")
        self.assertIsNone(done["worker"], "terminal jobs must release their active lease owner")
        self.assertEqual(done["last_worker"], "local-worker-1")
        self.assertIsNone(done["lease_until"])
        self.assertEqual(self.store.logs(job["id"])[0]["message"], "tests started")
        self.assertIsNone(self.store.claim("local-worker-2"))

    def test_legacy_jobs_database_adds_worker_provenance_column(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy-jobs.sqlite3"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("""
                    CREATE TABLE jobs (
                        id TEXT PRIMARY KEY, idem TEXT UNIQUE NOT NULL,
                        fingerprint TEXT NOT NULL, repository TEXT NOT NULL,
                        commit_sha TEXT NOT NULL, target TEXT NOT NULL,
                        state TEXT NOT NULL, payload TEXT NOT NULL,
                        created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                        worker TEXT, lease_until TEXT, cancel_at TEXT,
                        result TEXT, error_code TEXT
                    )
                """)
                db.execute(
                    "INSERT INTO jobs(id,idem,fingerprint,repository,commit_sha,target,state,payload,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?)",
                    ("legacy-job", "legacy-idem", "legacy-fingerprint", "owner/repo", "a" * 40,
                     "test", "queued", '{"repository":"owner/repo"}', "2026-01-01T00:00:00+00:00",
                     "2026-01-01T00:00:00+00:00"),
                )
            migrated = JobStore(str(path))
            with migrated.db() as db:
                columns = {row["name"] for row in db.execute("PRAGMA table_info(jobs)")}
            self.assertIn("last_worker", columns)
            self.assertIn("attempt_count", columns)
            self.assertIn("max_attempts", columns)
            self.assertIn("checkpoint_json", columns)
            self.assertIn("checkpoint_seq", columns)
            self.assertIn("checkpoint_sha256", columns)
            self.assertIn("retry_after", columns)
            self.assertIn("lease_generation", columns)
            with migrated.db() as db:
                legacy = db.execute("SELECT id,state,payload,lease_generation FROM jobs WHERE id='legacy-job'").fetchone()
            self.assertEqual(legacy["id"], "legacy-job")
            self.assertEqual(legacy["state"], "queued")
            self.assertEqual(legacy["payload"], '{"repository":"owner/repo"}')
            self.assertEqual(legacy["lease_generation"], 0)
            self.assertFalse(migrated.ownership_ready)
            self.assertIsNone(migrated.claim("legacy-worker"))
            with self.assertRaises(JobStoreOwnershipMigrationRequired):
                migrated.create_platform(self.payload, "legacy-create-key-01")


    def test_lease_generation_migration_preserves_existing_job_work_and_history(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "existing-jobs.sqlite3"
            checkpoint = {
                "version": 1, "step": "existing-checkpoint",
                "safe_to_resume": False, "data": {"preserve": "all"},
            }
            encoded = json.dumps(checkpoint, sort_keys=True, separators=(",", ":"))
            digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("""
                    CREATE TABLE jobs (
                        id TEXT PRIMARY KEY, idem TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL,
                        repository TEXT NOT NULL, commit_sha TEXT NOT NULL, target TEXT NOT NULL,
                        state TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL, worker TEXT, last_worker TEXT, lease_until TEXT,
                        cancel_at TEXT, result TEXT, error_code TEXT,
                        attempt_count INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 3,
                        checkpoint_json TEXT, checkpoint_seq INTEGER NOT NULL DEFAULT 0,
                        checkpoint_sha256 TEXT, retry_after TEXT
                    )
                """)
                db.execute("""
                    CREATE TABLE job_events (
                        id INTEGER PRIMARY KEY, job_id TEXT NOT NULL, event TEXT NOT NULL,
                        detail TEXT NOT NULL, created_at TEXT NOT NULL
                    )
                """)
                db.execute("""
                    CREATE TABLE job_logs (
                        id INTEGER PRIMARY KEY, job_id TEXT NOT NULL, stream TEXT NOT NULL,
                        message TEXT NOT NULL, created_at TEXT NOT NULL
                    )
                """)
                db.execute(
                    "INSERT INTO jobs(id,idem,fingerprint,repository,commit_sha,target,state,payload,created_at,updated_at,"
                    "worker,last_worker,lease_until,attempt_count,max_attempts,checkpoint_json,checkpoint_seq,checkpoint_sha256,retry_after) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    ("preserved-job", "preserved-idem", "preserved-fingerprint", "owner/repo", "a" * 40,
                     "test", "running", '{"repository":"owner/repo"}', "2026-01-01T00:00:00+00:00",
                     "2026-01-02T00:00:00+00:00", "same-worker", "prior-worker",
                     "2099-01-01T00:00:00+00:00", 2, 3, encoded, 4, digest,
                     "2026-01-03T00:00:00+00:00"),
                )
                db.execute(
                    "INSERT INTO job_events(job_id,event,detail,created_at) VALUES(?,?,?,?)",
                    ("preserved-job", "existing-event", '{"kept":true}', "2026-01-02T00:00:00+00:00"),
                )
                db.execute(
                    "INSERT INTO job_logs(job_id,stream,message,created_at) VALUES(?,?,?,?)",
                    ("preserved-job", "stdout", "existing log line", "2026-01-02T00:00:00+00:00"),
                )
            migrated = JobStore(str(path))
            preserved = migrated.get("preserved-job")
            self.assertEqual(preserved["state"], "running")
            self.assertEqual(preserved["worker"], "same-worker")
            self.assertEqual(preserved["last_worker"], "prior-worker")
            self.assertEqual(preserved["attempt_count"], 2)
            self.assertEqual(preserved["max_attempts"], 3)
            self.assertEqual(preserved["checkpoint"], checkpoint)
            self.assertEqual(preserved["checkpoint_seq"], 4)
            self.assertEqual(preserved["checkpoint_sha256"], digest)
            self.assertEqual(preserved["retry_after"], "2026-01-03T00:00:00+00:00")
            self.assertEqual(preserved["lease_generation"], 0)
            self.assertEqual(migrated.events("preserved-job")[0]["event"], "existing-event")
            self.assertEqual(migrated.logs("preserved-job")[0]["message"], "existing log line")

    def test_cancel_queued_and_running(self):
        queued, _ = self.create()
        self.assertEqual(self.store.cancel(queued["id"])["state"], "cancelled")
        running, _ = self.create("job-key-0002")
        self.store.claim("local-worker-1")
        self.assertEqual(self.store.cancel(running["id"])["state"], "cancel_requested")
        with self.assertRaises(JobConflict):
            self.store.finish(running["id"], "local-worker-1", self.store.get(running["id"])["lease_generation"], "succeeded")
        self.assertEqual(self.store.finish(running["id"], "local-worker-1", self.store.get(running["id"])["lease_generation"], "cancelled")["state"], "cancelled")

    def test_expired_lease_is_requeued_and_old_worker_is_fenced(self):
        job, _ = self.create()
        claimed = self.store.claim("local-worker-1")
        self.assertEqual(claimed["id"], job["id"])
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET lease_until=? WHERE id=?",
                ("2000-01-01T00:00:00+00:00", job["id"]),
            )
        with self.assertRaises(JobConflict):
            self.store.heartbeat(job["id"], "local-worker-1", self.store.get(job["id"])["lease_generation"])
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered, [{"id": job["id"], "state": "unknown", "retry_after": None}])
        self.assertEqual(self.store.get(job["id"])["state"], "unknown")
        self.assertIsNone(self.store.claim("local-worker-2"))
        resumed = self.store.resume_unknown(job["id"], "owner@example.test")
        self.assertEqual(resumed["state"], "queued")
        reclaimed = self.store.claim("local-worker-2")
        self.assertEqual(reclaimed["worker"], "local-worker-2")
        with self.assertRaises(JobConflict):
            self.store.finish(job["id"], "local-worker-1", self.store.get(job["id"])["lease_generation"], "succeeded")

    def test_heartbeat_cannot_revive_lease_recovered_by_concurrent_expiry(self):
        job, _ = self.create("heartbeat-expiry-race-01")
        heartbeat_store = JobStore(self.store.path)
        recovery_store = JobStore(self.store.path)
        claimed = heartbeat_store.claim("heartbeat-worker", lease_seconds=5)
        self.assertEqual(claimed["id"], job["id"])
        generation = claimed["lease_generation"]
        original_expiry = datetime.fromisoformat(claimed["lease_until"])
        before_expiry = original_expiry - timedelta(microseconds=1)
        after_expiry = original_expiry + timedelta(seconds=1)

        heartbeat_time_captured = Event()
        release_heartbeat = Event()

        def controlled_utcnow():
            if current_thread().name.startswith("heartbeat-racer"):
                heartbeat_time_captured.set()
                if not release_heartbeat.wait(timeout=5):
                    raise TimeoutError("test did not release the in-flight heartbeat")
                return before_expiry
            return after_expiry

        # The heartbeat captures a pre-expiry timestamp but pauses before its
        # SQL UPDATE. A separate JobStore connection then recovers the lease
        # after expiry. Releasing the stale heartbeat must not revive the job.
        with patch("tools.cloud_gateway.job_control.utcnow", side_effect=controlled_utcnow):
            with ThreadPoolExecutor(
                max_workers=1, thread_name_prefix="heartbeat-racer"
            ) as pool:
                heartbeat = pool.submit(
                    heartbeat_store.heartbeat,
                    job["id"], "heartbeat-worker", generation, 30,
                )
                self.assertTrue(
                    heartbeat_time_captured.wait(timeout=5),
                    "heartbeat did not reach the controlled pre-update interleaving",
                )
                recovered = recovery_store.recover_expired_leases()
                self.assertEqual(
                    recovered,
                    [{"id": job["id"], "state": "unknown", "retry_after": None}],
                )
                release_heartbeat.set()
                with self.assertRaises(JobConflict):
                    heartbeat.result(timeout=5)

        final = recovery_store.get(job["id"])
        self.assertEqual(final["state"], "unknown")
        self.assertIsNone(final["worker"])
        self.assertIsNone(final["lease_until"])
        self.assertEqual(final["lease_generation"], generation)
        self.assertEqual(final["last_worker"], "heartbeat-worker")
        events = recovery_store.events(job["id"])
        self.assertEqual(
            [event["event"] for event in events],
            ["queued", "running", "lease_expired_unknown"],
        )
        self.assertIsNone(heartbeat_store.claim("heartbeat-worker-2"))

    def test_expired_worker_lease_retries_are_bounded(self):
        job, _ = self.create("job-retry-limit-01")
        first = self.store.claim("retry-worker-1")
        self.assertEqual(first["id"], job["id"])
        self.assertEqual(first["attempt_count"], 1)
        self.assertEqual(first["max_attempts"], 3)

        for attempt in (1, 2):
            checkpoint = {
                "version": 1, "step": "ready-to-finish",
                "safe_to_resume": True,
                "data": {"outcome": "succeeded", "result": {"completed_units": attempt}},
            }
            self.store.checkpoint(job["id"], "retry-worker-" + str(attempt), self.store.get(job["id"])["lease_generation"], attempt, checkpoint)
            with self.store.db() as db:
                db.execute(
                    "UPDATE jobs SET lease_until=? WHERE id=?",
                    ("2000-01-01T00:00:00+00:00", job["id"]),
                )
            recovered = self.store.recover_expired_leases()
            self.assertEqual(recovered[0]["id"], job["id"])
            self.assertEqual(recovered[0]["state"], "retry_wait")
            self.assertIsNotNone(recovered[0]["retry_after"])
            self.assertIsNone(self.store.claim("retry-worker-" + str(attempt + 1)))
            with self.store.db() as db:
                db.execute(
                    "UPDATE jobs SET retry_after=? WHERE id=?",
                    ("2000-01-01T00:00:00+00:00", job["id"]),
                )
            claimed = self.store.claim("retry-worker-" + str(attempt + 1))
            self.assertEqual(claimed["attempt_count"], attempt + 1)
            self.assertEqual(claimed["checkpoint"]["step"], "ready-to-finish")

        self.store.checkpoint(
            job["id"], "retry-worker-3", self.store.get(job["id"])["lease_generation"], 3,
            {"version": 1, "step": "ready-to-finish", "safe_to_resume": True,
             "data": {"outcome": "succeeded", "result": {"done": False}}},
        )
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET lease_until=? WHERE id=?",
                ("2000-01-01T00:00:00+00:00", job["id"]),
            )
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered[0]["id"], job["id"])
        self.assertEqual(recovered[0]["state"], "failed")
        final = self.store.get(job["id"])
        self.assertEqual(final["state"], "failed")
        self.assertEqual(final["error_code"], "LEASE_EXPIRED")
        self.assertEqual(final["attempt_count"], 3)
        self.assertEqual(final["last_worker"], "retry-worker-3")
        self.assertIsNone(self.store.claim("retry-worker-4"))
        events = self.store.events(job["id"])
        self.assertEqual(
            [event["event"] for event in events].count("lease_expired_retry_wait"), 2
        )
        self.assertEqual(
            [event["event"] for event in events].count("lease_expired_failed"), 1
        )
        failed_event = next(event for event in events if event["event"] == "lease_expired_failed")
        self.assertEqual(failed_event["detail"]["worker"], "retry-worker-3")
        self.assertEqual(failed_event["detail"]["attempt_count"], 3)

    def test_checkpoint_is_monotonic_idempotent_and_lease_bound(self):
        job, _ = self.create("job-checkpoint-0001")
        self.store.claim("checkpoint-worker")
        checkpoint = {
            "version": 1, "step": "inventory-complete",
            "safe_to_resume": True, "data": {"files_seen": 12},
        }
        saved = self.store.checkpoint(job["id"], "checkpoint-worker", self.store.get(job["id"])["lease_generation"], 1, checkpoint)
        self.assertEqual(saved["checkpoint_seq"], 1)
        self.assertEqual(saved["checkpoint"], checkpoint)
        self.assertEqual(saved["checkpoint_integrity"], "verified")
        replay = self.store.checkpoint(job["id"], "checkpoint-worker", self.store.get(job["id"])["lease_generation"], 1, checkpoint)
        self.assertEqual(replay["checkpoint_sha256"], saved["checkpoint_sha256"])
        with self.assertRaises(JobConflict):
            self.store.checkpoint(
                job["id"], "checkpoint-worker", self.store.get(job["id"])["lease_generation"], 1,
                {**checkpoint, "data": {"files_seen": 13}},
            )
        with self.assertRaises(JobConflict):
            self.store.checkpoint(job["id"], "checkpoint-worker", self.store.get(job["id"])["lease_generation"], 3, checkpoint)
        with self.assertRaises(ValueError):
            self.store.checkpoint(
                job["id"], "checkpoint-worker", self.store.get(job["id"])["lease_generation"], 2,
                {"version": 1, "step": "bad", "safe_to_resume": True,
                 "data": {"api_token": "must-not-be-stored"}},
            )
        self.assertEqual(self.store.get(job["id"])["checkpoint_seq"], 1)

    def test_unsafe_or_missing_checkpoint_requires_owner_reconciliation(self):
        job, _ = self.create("job-unsafe-checkpoint-01")
        self.store.claim("unsafe-worker")
        self.store.checkpoint(
            job["id"], "unsafe-worker", self.store.get(job["id"])["lease_generation"], 1,
            {"version": 1, "step": "external-side-effect", "safe_to_resume": False, "data": {}},
        )
        with self.store.db() as db:
            db.execute("UPDATE jobs SET lease_until=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", job["id"]))
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "unknown")
        self.assertEqual(self.store.get(job["id"])["state"], "unknown")
        resumed = self.store.resume_unknown(job["id"], "owner@example.test")
        self.assertEqual(resumed["state"], "queued")

    def test_expired_lease_does_not_replay_tampered_checkpoint(self):
        job, _ = self.create("job-tampered-checkpoint-01")
        self.store.claim("tamper-worker")
        checkpoint = {
            "version": 1, "step": "ready-to-finish",
            "safe_to_resume": True,
            "data": {"outcome": "succeeded", "result": {"verified": True}},
        }
        self.store.checkpoint(job["id"], "tamper-worker", self.store.get(job["id"])["lease_generation"], 1, checkpoint)
        tampered = {
            "version": 1, "step": "ready-to-finish",
            "safe_to_resume": True,
            "data": {"outcome": "succeeded", "result": {"verified": False}},
        }
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET checkpoint_json=?,lease_until=? WHERE id=?",
                (json.dumps(tampered, sort_keys=True, separators=(",", ":")),
                 "2000-01-01T00:00:00+00:00", job["id"]),
            )
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "unknown")
        state = self.store.get(job["id"])
        self.assertEqual(state["error_code"], "OUTCOME_UNKNOWN")
        self.assertIsNone(state["checkpoint"])
        self.assertEqual(state["checkpoint_integrity"], "digest_mismatch")

    def test_expired_lease_treats_corrupt_checkpoint_json_as_unknown(self):
        job, _ = self.create("job-corrupt-checkpoint-01")
        self.store.claim("corrupt-worker")
        checkpoint = {
            "version": 1, "step": "ready-to-finish",
            "safe_to_resume": True,
            "data": {"outcome": "succeeded", "result": {}},
        }
        self.store.checkpoint(job["id"], "corrupt-worker", self.store.get(job["id"])["lease_generation"], 1, checkpoint)
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET checkpoint_json=?,checkpoint_sha256=?,lease_until=? WHERE id=?",
                ("{", hashlib.sha256(b"{").hexdigest(),
                 "2000-01-01T00:00:00+00:00", job["id"]),
            )
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "unknown")
        state = self.store.get(job["id"])
        self.assertEqual(state["error_code"], "OUTCOME_UNKNOWN")
        self.assertIsNone(state["checkpoint"])
        self.assertEqual(state["checkpoint_integrity"], "malformed_json")

    def test_expired_lease_does_not_replay_oversized_checkpoint(self):
        job, _ = self.create("job-oversized-checkpoint-01")
        self.store.claim("oversized-worker")
        oversized = '{"padding":"' + ("x" * 32768) + '"}'
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET checkpoint_json=?,checkpoint_sha256=?,lease_until=? WHERE id=?",
                (oversized, hashlib.sha256(oversized.encode("utf-8")).hexdigest(),
                 "2000-01-01T00:00:00+00:00", job["id"]),
            )
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "unknown")
        state = self.store.get(job["id"])
        self.assertEqual(state["error_code"], "OUTCOME_UNKNOWN")
        self.assertIsNone(state["checkpoint"])
        self.assertEqual(state["checkpoint_integrity"], "oversized")

    def test_expired_lease_rejects_malformed_checkpoint_digest(self):
        job, _ = self.create("job-malformed-checkpoint-digest-01")
        self.store.claim("malformed-digest-worker")
        checkpoint = {
            "version": 1, "step": "ready-to-finish",
            "safe_to_resume": True,
            "data": {"outcome": "succeeded", "result": {}},
        }
        self.store.checkpoint(job["id"], "malformed-digest-worker", self.store.get(job["id"])["lease_generation"], 1, checkpoint)
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET checkpoint_sha256=?,lease_until=? WHERE id=?",
                ("not-a-sha256", "2000-01-01T00:00:00+00:00", job["id"]),
            )
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "unknown")
        state = self.store.get(job["id"])
        self.assertEqual(state["error_code"], "OUTCOME_UNKNOWN")
        self.assertIsNone(state["checkpoint"])
        self.assertEqual(state["checkpoint_integrity"], "malformed_digest")

    def test_expired_lease_requires_checkpoint_digest_for_replay(self):
        job, _ = self.create("job-missing-checkpoint-digest-01")
        self.store.claim("digest-worker")
        checkpoint = {
            "version": 1, "step": "ready-to-finish",
            "safe_to_resume": True,
            "data": {"outcome": "succeeded", "result": {}},
        }
        self.store.checkpoint(job["id"], "digest-worker", self.store.get(job["id"])["lease_generation"], 1, checkpoint)
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET checkpoint_sha256=NULL,lease_until=? WHERE id=?",
                ("2000-01-01T00:00:00+00:00", job["id"]),
            )
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "unknown")
        state = self.store.get(job["id"])
        self.assertEqual(state["error_code"], "OUTCOME_UNKNOWN")
        self.assertIsNone(state["checkpoint"])
        self.assertEqual(state["checkpoint_integrity"], "missing_digest")

    def test_nonterminal_checkpoint_is_not_automatically_replayed(self):
        job, _ = self.create("job-nonterminal-checkpoint-01")
        self.store.claim("nonterminal-worker")
        self.store.checkpoint(
            job["id"], "nonterminal-worker", self.store.get(job["id"])["lease_generation"], 1,
            {"version": 1, "step": "source-materialized", "safe_to_resume": True,
             "data": {"source_sha256": "a" * 64}},
        )
        with self.store.db() as db:
            db.execute("UPDATE jobs SET lease_until=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", job["id"]))
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "unknown")
        self.assertEqual(self.store.get(job["id"])["error_code"], "OUTCOME_UNKNOWN")

    def test_checkpoint_rejects_wrong_worker_and_expired_lease(self):
        job, _ = self.create("job-checkpoint-fence-01")
        self.store.claim("right-worker")
        checkpoint = {"version": 1, "step": "safe", "safe_to_resume": True, "data": {}}
        with self.assertRaises(JobConflict):
            self.store.checkpoint(job["id"], "wrong-worker", self.store.get(job["id"])["lease_generation"], 1, checkpoint)
        with self.store.db() as db:
            db.execute("UPDATE jobs SET lease_until=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", job["id"]))
        with self.assertRaises(JobConflict):
            self.store.checkpoint(job["id"], "right-worker", self.store.get(job["id"])["lease_generation"], 1, checkpoint)

    def test_resume_unknown_requires_state_and_attempt_budget(self):
        job, _ = self.create("job-resume-unknown-01")
        with self.assertRaises(JobConflict):
            self.store.resume_unknown(job["id"], "owner@example.test")
        self.store.claim("resume-worker")
        with self.store.db() as db:
            db.execute("UPDATE jobs SET lease_until=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", job["id"]))
        self.store.recover_expired_leases()
        with self.assertRaises(ValueError):
            self.store.resume_unknown(job["id"], "")
        resumed = self.store.resume_unknown(job["id"], "owner@example.test")
        self.assertEqual(resumed["state"], "queued")
        self.assertIsNone(resumed["retry_after"])

    def test_concurrent_workers_cannot_claim_the_same_job(self):
        import threading

        job, _ = self.create("job-concurrent-claim-01")
        second_store = JobStore(self.store.path)
        barrier = threading.Barrier(3)
        results = []
        lock = threading.Lock()

        def claim(store, worker):
            barrier.wait()
            result = store.claim(worker)
            with lock:
                results.append(result)

        threads = [
            threading.Thread(target=claim, args=(self.store, "claim-worker-1")),
            threading.Thread(target=claim, args=(second_store, "claim-worker-2")),
        ]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())

        claimed = [item for item in results if item is not None]
        self.assertEqual(len(claimed), 1)
        self.assertEqual(claimed[0]["id"], job["id"])
        self.assertEqual(self.store.get(job["id"])["state"], "running")

    def test_expired_cancel_request_becomes_cancelled(self):
        job, _ = self.create()
        self.store.claim("local-worker-1")
        self.store.cancel(job["id"])
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET lease_until=? WHERE id=?",
                ("2000-01-01T00:00:00+00:00", job["id"]),
            )
        recovered = self.store.recover_expired_leases()
        self.assertEqual(recovered, [{"id": job["id"], "state": "cancelled", "retry_after": None}])
        self.assertEqual(self.store.get(job["id"])["state"], "cancelled")

    def test_retry_wait_job_can_be_cancelled_before_next_claim(self):
        job, _ = self.create("job-cancel-retry-wait-01")
        self.store.claim("retry-wait-worker")
        self.store.checkpoint(
            job["id"], "retry-wait-worker", self.store.get(job["id"])["lease_generation"], 1,
            {"version": 1, "step": "ready-to-finish", "safe_to_resume": True,
             "data": {"outcome": "succeeded", "result": {}}},
        )
        with self.store.db() as db:
            db.execute("UPDATE jobs SET lease_until=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", job["id"]))
        self.assertEqual(self.store.recover_expired_leases()[0]["state"], "retry_wait")
        cancelled = self.store.cancel(job["id"])
        self.assertEqual(cancelled["state"], "cancelled")
        self.assertIsNone(cancelled["retry_after"])
        self.assertIsNone(self.store.claim("retry-wait-worker-2"))

    def test_worker_ownership_and_missing_job(self):
        job, _ = self.create()
        self.store.claim("local-worker-1")
        with self.assertRaises(JobConflict):
            self.store.append_log(job["id"], "other-worker", self.store.get(job["id"])["lease_generation"], "forged")
        with self.assertRaises(JobNotFound):
            self.store.cancel("missing")


    def test_same_worker_stale_generation_cannot_mutate_reclaimed_job(self):
        job, _ = self.create("job-same-worker-fencing-01")
        first = self.store.claim("same-worker")
        first_generation = first["lease_generation"]
        checkpoint = {
            "version": 1, "step": "ready-to-finish", "safe_to_resume": True,
            "data": {"outcome": "succeeded", "result": {"version": 1}},
        }
        self.store.checkpoint(job["id"], "same-worker", first_generation, 1, checkpoint)
        with self.store.db() as db:
            db.execute("UPDATE jobs SET lease_until=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", job["id"]))
        self.assertEqual(self.store.recover_expired_leases()[0]["state"], "retry_wait")
        with self.store.db() as db:
            db.execute("UPDATE jobs SET retry_after=? WHERE id=?",
                       ("2000-01-01T00:00:00+00:00", job["id"]))
        second = self.store.claim("same-worker")
        second_generation = second["lease_generation"]
        self.assertGreater(second_generation, first_generation)
        with self.assertRaises(JobConflict):
            self.store.heartbeat(job["id"], "same-worker", first_generation)
        with self.assertRaises(JobConflict):
            self.store.checkpoint(job["id"], "same-worker", first_generation, 2,
                                  {"version": 1, "step": "stale", "safe_to_resume": False, "data": {}})
        with self.assertRaises(JobConflict):
            self.store.append_log(job["id"], "same-worker", first_generation, "stale log")
        with self.assertRaises(JobConflict):
            self.store.finish(job["id"], "same-worker", first_generation, "succeeded", {"stale": True})
        current = self.store.get(job["id"])
        self.assertEqual(current["state"], "running")
        self.assertEqual(current["lease_generation"], second_generation)
        self.assertEqual(current["checkpoint"]["data"]["result"]["version"], 1)
        self.assertEqual(self.store.logs(job["id"]), [])


    def test_runner_claim_is_platform_only_without_tenant_execution_grant(self):
        tenant_owner = JobOwner.tenant(
            "11111111-1111-4111-8111-111111111111",
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        )
        tenant_job, _ = self.store.create(
            self.payload, "tenant-runner-ungranted-01", owner=tenant_owner
        )
        platform_job, _ = self.create("platform-runner-job-0001")

        claimed = self.store.claim("shared-runner")

        self.assertEqual(claimed["id"], platform_job["id"])
        self.assertEqual(self.store.get(platform_job["id"])["state"], "running")
        self.assertEqual(self.store.get_for_owner(tenant_job["id"], tenant_owner)["state"], "queued")

    def test_tenant_job_lease_mutations_fail_closed_without_execution_grant(self):
        tenant_owner = JobOwner.tenant(
            "22222222-2222-4222-8222-222222222222",
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        )
        job, _ = self.store.create(
            self.payload, "tenant-runner-write-deny-01", owner=tenant_owner
        )
        worker = "ungranted-runner"
        generation = 1
        with self.store.db() as db:
            db.execute(
                "UPDATE jobs SET state='running',worker=?,lease_until=?,lease_generation=? WHERE id=?",
                (worker, "2999-01-01T00:00:00+00:00", generation, job["id"]),
            )

        with self.assertRaises(JobConflict):
            self.store.heartbeat(job["id"], worker, generation)
        with self.assertRaises(JobConflict):
            self.store.checkpoint(
                job["id"], worker, generation, 1,
                {"version": 1, "step": "test", "safe_to_resume": False, "data": {}},
            )
        with self.assertRaises(JobConflict):
            self.store.append_log(job["id"], worker, generation, "must not be persisted")
        with self.assertRaises(JobConflict):
            self.store.finish(job["id"], worker, generation, "succeeded", {"unexpected": True})
        with self.assertRaises(JobConflict):
            with self.store.lease_guard(job["id"], worker, generation):
                self.fail("tenant Runner lease guard must fail closed")

        current = self.store.get_for_owner(job["id"], tenant_owner)
        self.assertEqual(current["state"], "running")
        self.assertEqual(current["worker"], worker)
        self.assertEqual(current["lease_generation"], generation)
        self.assertEqual(self.store.logs(job["id"]), [])

    def test_tenant_job_ownership_scopes_get_list_count_and_idempotency(self):
        tenant_a = "11111111-1111-4111-8111-111111111111"
        tenant_b = "22222222-2222-4222-8222-222222222222"
        principal_a = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        principal_b = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        job_a, created_a = self.store.create_for_tenant(
            self.payload, "shared-idempotency-01", tenant_id=tenant_a, principal_id=principal_a
        )
        job_b, created_b = self.store.create_for_tenant(
            self.payload, "shared-idempotency-01", tenant_id=tenant_b, principal_id=principal_b
        )
        self.assertTrue(created_a)
        self.assertTrue(created_b)
        self.assertNotEqual(job_a["id"], job_b["id"])
        owner_a = JobOwner.tenant(tenant_a, principal_a)
        owner_b = JobOwner.tenant(tenant_b, principal_b)
        self.assertIsNone(self.store.get_by_idempotency_key_for_owner("not-created-key-01", owner_a))
        self.assertEqual(self.store.count_for_owner(owner_a), 1)
        self.assertEqual(self.store.get_by_idempotency_key_for_owner("shared-idempotency-01", owner_a)["id"], job_a["id"])
        self.assertEqual(self.store.get_by_idempotency_key_for_owner("shared-idempotency-01", owner_b)["id"], job_b["id"])
        self.assertEqual([row["id"] for row in self.store.list_for_owner(owner_a)], [job_a["id"]])
        with self.assertRaises(JobNotFound):
            self.store.get_for_owner(job_b["id"], owner_a)


    def test_concurrent_cross_tenant_idempotency_keys_are_isolated(self):
        tenant_a = "51515151-5151-4515-8515-515151515151"
        tenant_b = "62626262-6262-4626-8626-626262626262"
        principal_a = "73737373-7373-4737-8737-737373737373"
        principal_b = "84848484-8484-4848-8484-848484848484"
        owner_a = JobOwner.tenant(tenant_a, principal_a)
        owner_b = JobOwner.tenant(tenant_b, principal_b)
        shared_key = "cross-tenant-race-key-01"
        payload_a = {
            "repository": "tenant-a/private",
            "commit_sha": "a" * 40,
            "target": "test",
        }
        payload_b = {
            "repository": "tenant-b/private",
            "commit_sha": "b" * 40,
            "target": "test",
        }
        # Separate JobStore instances have independent process-local locks.
        # Both contenders therefore arbitrate through SQLite's transaction boundary.
        store_a = JobStore(self.store.path)
        store_b = JobStore(self.store.path)
        start = Barrier(2)

        def submit(store, owner, payload):
            start.wait(timeout=5)
            return store.create(payload, shared_key, owner=owner)

        with ThreadPoolExecutor(max_workers=2) as pool:
            future_a = pool.submit(submit, store_a, owner_a, payload_a)
            future_b = pool.submit(submit, store_b, owner_b, payload_b)
            job_a, created_a = future_a.result(timeout=10)
            job_b, created_b = future_b.result(timeout=10)

        self.assertTrue(created_a)
        self.assertTrue(created_b)
        self.assertNotEqual(job_a["id"], job_b["id"])
        self.assertEqual(job_a["owner_kind"], "tenant")
        self.assertEqual(job_a["tenant_id"], tenant_a)
        self.assertEqual(job_a["principal_id"], principal_a)
        self.assertEqual(job_b["owner_kind"], "tenant")
        self.assertEqual(job_b["tenant_id"], tenant_b)
        self.assertEqual(job_b["principal_id"], principal_b)

        lookup_a = self.store.get_by_idempotency_key_for_owner(shared_key, owner_a)
        lookup_b = self.store.get_by_idempotency_key_for_owner(shared_key, owner_b)
        self.assertEqual(lookup_a["id"], job_a["id"])
        self.assertEqual(lookup_b["id"], job_b["id"])
        self.assertEqual(lookup_a["payload"]["repository"], "tenant-a/private")
        self.assertEqual(lookup_b["payload"]["repository"], "tenant-b/private")
        self.assertEqual(self.store.count_for_owner(owner_a), 1)
        self.assertEqual(self.store.count_for_owner(owner_b), 1)

        same_tenant_key = "same-tenant-race-key-01"
        replay_store_one = JobStore(self.store.path)
        replay_store_two = JobStore(self.store.path)
        same_tenant_start = Barrier(2)

        def replay_same_tenant(store):
            same_tenant_start.wait(timeout=5)
            return store.create(payload_a, same_tenant_key, owner=owner_a)

        with ThreadPoolExecutor(max_workers=2) as pool:
            future_one = pool.submit(replay_same_tenant, replay_store_one)
            future_two = pool.submit(replay_same_tenant, replay_store_two)
            row_one, created_one = future_one.result(timeout=10)
            row_two, created_two = future_two.result(timeout=10)

        self.assertEqual(sorted([created_one, created_two]), [False, True])
        self.assertEqual(row_one["id"], row_two["id"])
        self.assertEqual(
            self.store.get_by_idempotency_key_for_owner(same_tenant_key, owner_a)["id"],
            row_one["id"],
        )
        self.assertEqual(self.store.count_for_owner(owner_a), 2)
        self.assertEqual(self.store.count_for_owner(owner_b), 1)


    def test_tenant_child_events_logs_and_orphans_fail_closed(self):
        tenant_a = "33333333-3333-4333-8333-333333333333"
        tenant_b = "44444444-4444-4444-8444-444444444444"
        principal_a = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
        principal_b = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
        owner_a = JobOwner.tenant(tenant_a, principal_a)
        owner_b = JobOwner.tenant(tenant_b, principal_b)
        job_a, _ = self.store.create(self.payload, "child-scope-key-01", owner=owner_a)
        with self.store.db() as db:
            db.execute(
                "INSERT INTO job_events(job_id,event,detail,created_at) VALUES(?,?,?,?)",
                (job_a["id"], "private_event", "{}", "2026-12-10T00:00:00+00:00"),
            )
            db.execute(
                "INSERT INTO job_logs(job_id,stream,message,created_at) VALUES(?,?,?,?)",
                (job_a["id"], "stdout", "tenant A only", "2026-12-10T00:00:00+00:00"),
            )
            db.execute(
                "INSERT INTO job_events(job_id,event,detail,created_at) VALUES(?,?,?,?)",
                ("orphan-job-id", "orphan", "{}", "2026-12-10T00:00:00+00:00"),
            )
            db.execute(
                "INSERT INTO job_logs(job_id,stream,message,created_at) VALUES(?,?,?,?)",
                ("orphan-job-id", "stdout", "orphan", "2026-12-10T00:00:00+00:00"),
            )
        self.assertEqual(self.store.events_for_owner(job_a["id"], owner_a)[0]["event"], "queued")
        self.assertEqual(self.store.logs_for_owner(job_a["id"], owner_a)[0]["message"], "tenant A only")
        with self.assertRaises(JobNotFound):
            self.store.events_for_owner(job_a["id"], owner_b)
        with self.assertRaises(JobNotFound):
            self.store.logs_for_owner(job_a["id"], owner_b)
        with self.assertRaises(JobNotFound):
            self.store.events_for_owner("orphan-job-id", owner_a)
        with self.assertRaises(JobNotFound):
            self.store.logs_for_owner("orphan-job-id", owner_a)

    def test_owner_scope_cannot_be_changed_after_job_creation(self):
        tenant_a = "55555555-5555-4555-8555-555555555555"
        tenant_b = "66666666-6666-4666-8666-666666666666"
        principal_a = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
        principal_b = "ffffffff-ffff-4fff-8fff-ffffffffffff"
        job, _ = self.store.create_for_tenant(
            self.payload, "immutable-owner-key-01", tenant_id=tenant_a, principal_id=principal_a
        )
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.db() as db:
                db.execute(
                    "UPDATE jobs SET tenant_id=?,principal_id=? WHERE id=?",
                    (tenant_b, principal_b, job["id"]),
                )
        self.assertEqual(self.store.get_for_owner(
            job["id"],
            JobOwner.tenant(tenant_a, principal_a),
        )["tenant_id"], tenant_a)

    def test_owner_scoped_retry_only_requeues_failed_jobs_with_remaining_budget(self):
        from tools.cloud_gateway.job_ownership import JobOwner
        tenant = "77777777-7777-4777-8777-777777777777"
        principal = "99999999-9999-4999-8999-999999999999"
        owner = JobOwner.tenant(tenant, principal)
        job, _ = self.store.create(self.payload, "retry-tenant-key-01", owner=owner)
        with self.store.db() as db:
            db.execute("UPDATE jobs SET state='failed',attempt_count=1,max_attempts=3 WHERE id=?", (job["id"],))
        retried = self.store.retry_for_owner(job["id"], "test-actor", owner)
        self.assertEqual(retried["state"], "queued")
        self.assertEqual(self.store.events_for_owner(job["id"], owner)[-1]["event"], "owner_retried_failed")
        with self.store.db() as db:
            db.execute("UPDATE jobs SET state='failed',attempt_count=3,max_attempts=3 WHERE id=?", (job["id"],))
        with self.assertRaises(JobConflict):
            self.store.retry_for_owner(job["id"], "test-actor", owner)

    def test_existing_owner_schema_is_not_repaired_automatically_at_startup(self):
        with self.store.db() as db:
            db.execute("DROP TRIGGER jobs_owner_scope_immutable")
        with self.assertRaises(JobStoreOwnershipMigrationRequired):
            JobStore(self.store.path)


    def test_tenant_scoped_search_pagination_and_cancel(self):
        owner_a = JobOwner.tenant(
            "12121212-1212-4212-8212-121212121212",
            "abababab-abab-4bab-8bab-abababababab",
        )
        owner_b = JobOwner.tenant(
            "34343434-3434-4434-8434-343434343434",
            "cdcdcdcd-cdcd-4dcd-8dcd-cdcdcdcdcdcd",
        )
        rows = []
        for index, repository in enumerate(("team/repo-alpha", "team/repo-beta", "other/repo-gamma")):
            row, _ = self.store.create(
                {**self.payload, "repository": repository},
                f"tenant-page-key-{index:02d}",
                owner=owner_a,
            )
            rows.append(row)
        foreign, _ = self.store.create(
            self.payload, "tenant-foreign-key-01", owner=owner_b
        )
        first_page = self.store.list_for_owner(owner_a, limit=1)
        self.assertEqual(len(first_page), 1)
        cursor = first_page[0]
        second_page = self.store.list_for_owner(
            owner_a, limit=1,
            before_created_at=cursor["created_at"], before_id=cursor["id"],
        )
        self.assertEqual(len(second_page), 1)
        self.assertNotEqual(first_page[0]["id"], second_page[0]["id"])
        matches = self.store.list_for_owner(owner_a, search="repo-beta")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["repository"], "team/repo-beta")
        target_job = rows[1]
        cancelled = self.store.cancel_for_owner(target_job["id"], owner_a)
        self.assertEqual(cancelled["state"], "cancelled")
        with self.assertRaises(JobNotFound):
            self.store.cancel_for_owner(foreign["id"], owner_a)
        self.assertEqual(self.store.count_for_owner(owner_a, state="cancelled"), 1)
        self.assertEqual(self.store.get_for_owner(foreign["id"], owner_b)["id"], foreign["id"])

    def test_tenant_job_waits_for_authorization_before_activation(self):
        owner = JobOwner.tenant(
            "12121212-1212-4212-8212-121212121212",
            "abababab-abab-4bab-8bab-abababababab",
        )
        creator_detail = {
            "actor_principal_id": owner.principal_id,
            "tenant_id": owner.tenant_id,
            "action": "jobs.submit",
            "request_role": "member",
            "submission_intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "submission_intent_expires_at": 1893457800,
        }
        pending, created = self.store.create(
            self.payload, "tenant-auth-pending-01", owner=owner,
            initial_state="authorization_pending", event_detail=creator_detail,
        )
        self.assertTrue(created)
        self.assertEqual(pending["state"], "authorization_pending")
        self.assertIsNone(self.store.claim("worker-pending-authorization-01"))
        self.assertEqual(
            self.store.list_for_owner(owner, state="authorization_pending")[0]["id"],
            pending["id"],
        )
        # A different verified member may complete the tenant-scoped replay.
        # Record that reservation before completion so recovery can distinguish
        # all pending attempts; duplicate delivery is idempotent.
        accepted_detail = {
            "actor_principal_id": "cdcdcdcd-cdcd-4dcd-8dcd-cdcdcdcdcdcd",
            "issuer": "https://identity.example.test/",
            "audience": "dcp-dashboard",
            "tenant_id": owner.tenant_id,
            "action": "jobs.submit",
            "grant_id": "dededede-dede-4ded-8ded-dededededede",
            "grant_version": 2,
            "repository_id": 67890,
            "installation_id": 12345,
            "reservation_id": "efefefef-efef-4fef-8fef-efefefefefef",
            "reservation_expires_at": 1893456000,
            "submission_intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "submission_intent_expires_at": 1893457800,
        }
        recorded = self.store.record_authorization_reservation(
            pending["id"], owner, accepted_detail
        )
        self.assertEqual(recorded["state"], "authorization_pending")
        self.store.record_authorization_reservation(
            pending["id"], owner, accepted_detail
        )
        accepted = self.store.activate_authorized_for_owner(
            pending["id"], owner, event_detail=accepted_detail
        )
        self.assertEqual(accepted["state"], "queued")
        events = self.store.events(pending["id"])
        self.assertEqual(events[-2]["event"], "authorization_reservation")
        self.assertEqual(events[-2]["detail"], accepted_detail)
        self.assertEqual(events[-1]["event"], "authorization_accepted")
        self.assertEqual(events[-1]["detail"], accepted_detail)
        # Activation is idempotent for a replay of an already accepted job;
        # another replay cannot overwrite the actual accepting actor.
        replayed = self.store.activate_authorized_for_owner(
            pending["id"], owner,
            event_detail={"actor_principal_id": "ffffffff-ffff-4fff-8fff-ffffffffffff"},
        )
        self.assertEqual(replayed["state"], "queued")
        events = self.store.events(pending["id"])
        self.assertEqual(events[-1]["detail"], accepted_detail)
        self.assertEqual(
            [event["event"] for event in events],
            ["authorization_pending", "authorization_reservation", "authorization_accepted"],
        )
    def test_authorization_reservation_journal_rejects_malformed_or_conflicting_provenance(self):
        owner = JobOwner.tenant(
            "12121212-1212-4212-8212-121212121212",
            "abababab-abab-4bab-8bab-abababababab",
        )
        pending, _ = self.store.create(
            self.payload, "tenant-auth-journal-guard-01", owner=owner,
            initial_state="authorization_pending",
        )
        detail = {
            "actor_principal_id": owner.principal_id,
            "issuer": "https://identity.example.test/",
            "audience": "dcp-dashboard",
            "tenant_id": owner.tenant_id,
            "action": "jobs.submit",
            "grant_id": "dededede-dede-4ded-8ded-dededededede",
            "grant_version": 1,
            "repository_id": 67890,
            "installation_id": 12345,
            "reservation_id": "efefefef-efef-4fef-8fef-efefefefefef",
            "reservation_expires_at": 1893456000,
            "submission_intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "submission_intent_expires_at": 1893457800,
        }
        self.store.record_authorization_reservation(pending["id"], owner, detail)
        changed = {**detail, "actor_principal_id": "cdcdcdcd-cdcd-4dcd-8dcd-cdcdcdcdcdcd"}
        with self.assertRaises(JobConflict):
            self.store.record_authorization_reservation(pending["id"], owner, changed)

        malformed, _ = self.store.create(
            self.payload, "tenant-auth-journal-guard-02", owner=owner,
            initial_state="authorization_pending",
            event_detail={
                "submission_intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "submission_intent_expires_at": 1893457800,
            },
        )
        with self.store.db() as db:
            db.execute(
                "INSERT INTO job_events(job_id,event,detail,created_at) VALUES(?,?,?,?)",
                (malformed["id"], "authorization_reservation", "[]", datetime.now(timezone.utc).isoformat()),
            )
        with self.assertRaises(JobConflict):
            self.store.record_authorization_reservation(malformed["id"], owner, detail)

    def test_tenant_submission_identity_is_stable_and_tenant_scoped(self):
        owner_a = JobOwner.tenant(
            "12121212-1212-4212-8212-121212121212",
            "abababab-abab-4bab-8bab-abababababab",
        )
        owner_b = JobOwner.tenant(
            "34343434-3434-4434-8434-343434343434",
            "cdcdcdcd-cdcd-4dcd-8dcd-cdcdcdcdcdcd",
        )
        digest_a, job_a = tenant_submission_identity(owner_a, "same-key-123456")
        digest_a_again, job_a_again = tenant_submission_identity(owner_a, "same-key-123456")
        digest_b, job_b = tenant_submission_identity(owner_b, "same-key-123456")
        self.assertEqual((digest_a, job_a), (digest_a_again, job_a_again))
        self.assertNotEqual(digest_a, digest_b)
        self.assertNotEqual(job_a, job_b)
        self.assertEqual(str(uuid.UUID(job_a)), job_a)
        self.assertEqual(str(uuid.UUID(job_b)), job_b)
        with self.assertRaises(ValueError):
            tenant_submission_identity(owner_a, "short")
        with self.assertRaises(ValueError):
            tenant_submission_identity(JobOwner.platform(), "same-key-123456")

    def test_pending_submission_recovery_activates_only_the_canonical_accepted_reservation(self):
        owner = JobOwner.tenant(
            "12121212-1212-4212-8212-121212121212",
            "abababab-abab-4bab-8bab-abababababab",
        )
        pending, _ = self.store.create(
            self.payload, "pending-recovery-accepted-01", owner=owner,
            initial_state="authorization_pending",
            event_detail={
                "tenant_id": owner.tenant_id, "action": "jobs.submit",
                "submission_intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "submission_intent_expires_at": 1893457800,
            },
        )
        accepted_detail = {
            "actor_principal_id": owner.principal_id,
            "issuer": "https://identity.example.test/",
            "audience": "dcp-dashboard",
            "tenant_id": owner.tenant_id,
            "action": "jobs.submit",
            "grant_id": "dededede-dede-4ded-8ded-dededededede",
            "grant_version": 1,
            "repository_id": 67890,
            "installation_id": 12345,
            "reservation_id": "efefefef-efef-4fef-8fef-efefefefefef",
            "reservation_expires_at": 1893456000,
            "submission_intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "submission_intent_expires_at": 1893457800,
        }
        self.store.record_authorization_reservation(pending["id"], owner, accepted_detail)

        class GrantRecovery:
            def __init__(self):
                self.marked = []
                self.args = None

            def reconcile_pending_submission_intents(inner, *, now, limit):
                inner.args = (now, limit)
                return [{
                    "intent_id": accepted_detail["submission_intent_id"],
                    "tenant_id": owner.tenant_id,
                    "job_id": pending["id"],
                    "state": "accepted",
                    "reservation_id": accepted_detail["reservation_id"],
                }]

            def mark_submission_intent_reconciled(inner, *, intent_id, now):
                inner.marked.append((intent_id, now))

        grants = GrantRecovery()
        result = self.store.reconcile_authorization_pending(grants, now=1893457000, limit=7)
        self.assertEqual(grants.args, (1893457000, 7))
        self.assertEqual(result[0]["job_state"], "queued")
        self.assertEqual(self.store.get_for_owner(pending["id"], owner)["state"], "queued")
        events = self.store.events_for_owner(pending["id"], owner)
        self.assertEqual(events[-1]["event"], "authorization_accepted")
        self.assertEqual(events[-1]["detail"], accepted_detail)
        self.assertEqual(
            grants.marked,
            [(accepted_detail["submission_intent_id"], 1893457000)],
        )

    def test_pending_submission_recovery_expires_only_inert_jobs(self):
        owner = JobOwner.tenant(
            "12121212-1212-4212-8212-121212121212",
            "abababab-abab-4bab-8bab-abababababab",
        )
        intent_ids = [
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        ]
        pending, _ = self.store.create(
            self.payload, "pending-recovery-expired-01", owner=owner,
            initial_state="authorization_pending",
            event_detail={
                "submission_intent_id": intent_ids[0],
                "submission_intent_expires_at": 1893457800,
            },
        )
        queued, _ = self.store.create(
            self.payload, "pending-recovery-queued-01", owner=owner,
        )

        class GrantRecovery:
            def __init__(self):
                self.marked = []

            def reconcile_pending_submission_intents(inner, *, now, limit):
                return [
                    {
                        "intent_id": intent_ids[0],
                        "tenant_id": owner.tenant_id,
                        "job_id": pending["id"],
                        "state": "expired",
                        "reservation_id": None,
                    },
                    {
                        "intent_id": intent_ids[1],
                        "tenant_id": owner.tenant_id,
                        "job_id": queued["id"],
                        "state": "expired",
                        "reservation_id": None,
                    },
                ]

            def mark_submission_intent_reconciled(inner, *, intent_id, now):
                inner.marked.append(intent_id)

        grants = GrantRecovery()
        result = self.store.reconcile_authorization_pending(grants, now=1893457000, limit=10)
        self.assertEqual(
            [item["job_state"] for item in result],
            ["cancelled", "queued"],
        )
        self.assertEqual(self.store.get_for_owner(pending["id"], owner)["state"], "cancelled")
        self.assertEqual(self.store.get_for_owner(queued["id"], owner)["state"], "queued")
        self.assertEqual(
            [event["event"] for event in self.store.events_for_owner(pending["id"], owner)],
            ["authorization_pending", "authorization_expired"],
        )
        self.assertEqual(grants.marked, intent_ids)


    def test_pending_submission_recovery_refuses_to_expire_job_bound_to_another_intent(self):
        owner = JobOwner.tenant(
            "12121212-1212-4212-8212-121212121212",
            "abababab-abab-4bab-8bab-abababababab",
        )
        pending, _ = self.store.create(
            self.payload, "pending-recovery-mismatched-intent-01", owner=owner,
            initial_state="authorization_pending",
            event_detail={
                "submission_intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "submission_intent_expires_at": 1893457800,
            },
        )

        class GrantRecovery:
            def __init__(self):
                self.marked = []

            def reconcile_pending_submission_intents(inner, *, now, limit):
                return [{
                    "intent_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                    "tenant_id": owner.tenant_id,
                    "job_id": pending["id"],
                    "state": "expired",
                    "reservation_id": None,
                }]

            def mark_submission_intent_reconciled(inner, *, intent_id, now):
                inner.marked.append(intent_id)

        grants = GrantRecovery()
        with self.assertRaisesRegex(JobConflict, "does not match the expired submission intent"):
            self.store.reconcile_authorization_pending(grants, now=1893457000, limit=5)
        self.assertEqual(
            self.store.get_for_owner(pending["id"], owner)["state"],
            "authorization_pending",
        )
        self.assertEqual(
            [event["event"] for event in self.store.events_for_owner(pending["id"], owner)],
            ["authorization_pending"],
        )
        self.assertEqual(grants.marked, [])

    def test_pending_submission_recovery_fails_closed_without_accepted_reservation_event(self):
        owner = JobOwner.tenant(
            "12121212-1212-4212-8212-121212121212",
            "abababab-abab-4bab-8bab-abababababab",
        )
        pending, _ = self.store.create(
            self.payload, "pending-recovery-missing-event-01", owner=owner,
            initial_state="authorization_pending",
        )

        class GrantRecovery:
            marked = []

            def reconcile_pending_submission_intents(inner, *, now, limit):
                return [{
                    "intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                    "tenant_id": owner.tenant_id,
                    "job_id": pending["id"],
                    "state": "accepted",
                    "reservation_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                }]

            def mark_submission_intent_reconciled(inner, *, intent_id, now):
                inner.marked.append(intent_id)

        grants = GrantRecovery()
        with self.assertRaisesRegex(JobConflict, "provenance is missing"):
            self.store.reconcile_authorization_pending(grants, now=1893457000, limit=5)
        self.assertEqual(self.store.get_for_owner(pending["id"], owner)["state"], "authorization_pending")
        self.assertEqual(grants.marked, [])

    def test_pending_submission_recovery_keeps_accepted_missing_job_unreconciled(self):
        class GrantRecovery:
            marked = []

            def reconcile_pending_submission_intents(inner, *, now, limit):
                return [{
                    "intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                    "tenant_id": "12121212-1212-4212-8212-121212121212",
                    "job_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                    "state": "accepted",
                    "reservation_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                }]

            def mark_submission_intent_reconciled(inner, *, intent_id, now):
                inner.marked.append(intent_id)

        grants = GrantRecovery()
        with self.assertRaisesRegex(JobConflict, "no matching JobStore row"):
            self.store.reconcile_authorization_pending(grants, now=1893457000, limit=3)
        self.assertEqual(grants.marked, [])

    def test_pending_submission_recovery_marks_missing_job_without_recreating_it(self):
        class GrantRecovery:
            def __init__(self):
                self.marked = []

            def reconcile_pending_submission_intents(inner, *, now, limit):
                return [{
                    "intent_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                    "tenant_id": "12121212-1212-4212-8212-121212121212",
                    "job_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                    "state": "expired",
                    "reservation_id": None,
                }]

            def mark_submission_intent_reconciled(inner, *, intent_id, now):
                inner.marked.append(intent_id)

        grants = GrantRecovery()
        result = self.store.reconcile_authorization_pending(grants, now=1893457000, limit=3)
        self.assertEqual(result[0]["job_state"], "missing")
        self.assertEqual(grants.marked, ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"])


if __name__ == "__main__":
    unittest.main()
