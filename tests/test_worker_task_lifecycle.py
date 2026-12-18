import tempfile
import unittest
from pathlib import Path

from tools.cloud_gateway.job_control import JobConflict, JobStore
from tools.cloud_gateway.worker_tasks import WorkerTaskStore


class WorkerTaskLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "jobs.sqlite3")
        self.jobs = JobStore(self.path)
        self.tasks = WorkerTaskStore(self.jobs)
        self.queue = {
            "mode": "read-only-planning",
            "policy": {
                "ready_label": "dcp:automation-ready",
                "mutations_enabled": False,
                "code_execution_enabled": False,
                "merge_enabled": False,
            },
            "summary": {"ready_candidates": 1},
            "ready_queue": [{
                "number": 42,
                "title": "Lifecycle acceptance task",
                "url": "https://github.com/acme/dcp/issues/42",
                "revision": "2026-12-18T10:00:00Z",
                "dependencies": [],
                "labels": ["dcp:automation-ready"],
                "status": "READY",
                "openDependencies": [],
                "missingDependencies": [],
                "pullRequests": [],
            }],
        }
        self.task = self.tasks.enqueue(
            self.queue, repository="acme/dcp", source_sha="a" * 40
        )[0]

    def tearDown(self):
        self.temp.cleanup()

    def expire(self):
        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_tasks SET lease_until=? WHERE task_id=?",
                ("2000-01-01T00:00:00+00:00", self.task["task_id"]),
            )

    def make_retry_due(self):
        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_tasks SET retry_after=? WHERE task_id=?",
                ("2000-01-01T00:00:00+00:00", self.task["task_id"]),
            )

    def test_failure_retries_are_bounded_and_end_in_dead_letter(self):
        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_tasks SET max_attempts=2 WHERE task_id=?",
                (self.task["task_id"],),
            )
        first = self.tasks.claim("planner-a")
        retry = self.tasks.transition(
            self.task["task_id"], "planner-a", first["lease_generation"],
            "FAILED", expected_version=first["version"],
        )
        self.assertEqual(retry["state"], "RETRY_WAIT")
        self.assertEqual(retry["attempt_count"], 1)
        self.assertIsNone(retry["worker"])
        self.assertIsNotNone(retry["retry_after"])
        self.make_retry_due()
        second = self.tasks.claim("planner-b")
        self.assertEqual(second["attempt_count"], 2)
        dead = self.tasks.transition(
            self.task["task_id"], "planner-b", second["lease_generation"],
            "FAILED", expected_version=second["version"],
        )
        self.assertEqual(dead["state"], "DEAD_LETTER")
        self.assertIsNotNone(dead["dead_lettered_at"])
        self.assertEqual(dead["last_error_code"], "PLANNING_FAILED")
        self.assertIsNone(self.tasks.claim("planner-c"))

    def test_expired_lease_without_safe_checkpoint_requires_explicit_recovery(self):
        first = self.tasks.claim("planner-a")
        self.expire()
        recovered = self.tasks.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "UNKNOWN")
        self.assertIsNone(self.tasks.claim("planner-b"))
        resumed = self.tasks.resume_unknown(self.task["task_id"], "operator")
        self.assertEqual(resumed["state"], "RETRY_WAIT")
        second = self.tasks.claim("planner-b")
        self.assertEqual(second["attempt_count"], first["attempt_count"] + 1)
        self.assertGreater(second["lease_generation"], first["lease_generation"])

    def test_expired_lease_resumes_only_from_verified_safe_checkpoint(self):
        first = self.tasks.claim("planner-a")
        checkpoint = {
            "version": 1, "step": "verified-plan", "safe_to_resume": True,
            "data": {"issue": 42, "source_sha": "a" * 40},
        }
        saved = self.tasks.checkpoint(
            self.task["task_id"], "planner-a", first["lease_generation"], 1, checkpoint
        )
        self.expire()
        recovered = self.tasks.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "RETRY_WAIT")
        self.make_retry_due()
        second = self.tasks.claim("planner-b")
        self.assertEqual(second["checkpoint_integrity"], "verified")
        self.assertEqual(second["checkpoint"], checkpoint)
        with self.assertRaisesRegex(JobConflict, "current fenced"):
            self.tasks.checkpoint(
                self.task["task_id"], "planner-a", first["lease_generation"], 2, checkpoint
            )

    def test_malformed_but_digest_consistent_checkpoint_is_not_auto_resumed(self):
        import hashlib
        import json

        first = self.tasks.claim("planner-a")
        self.tasks.checkpoint(
            self.task["task_id"], "planner-a", first["lease_generation"], 1,
            {
                "version": 1, "step": "verified-plan", "safe_to_resume": True,
                "data": {"issue": 42},
            },
        )
        malformed = json.dumps(
            {"version": 2, "step": "verified-plan", "safe_to_resume": True, "data": {}},
            sort_keys=True, separators=(",", ":"),
        )
        digest = hashlib.sha256(malformed.encode("utf-8")).hexdigest()
        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_tasks SET checkpoint_json=?,checkpoint_sha256=? WHERE task_id=?",
                (malformed, digest, self.task["task_id"]),
            )
        self.expire()
        recovered = self.tasks.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "UNKNOWN")
        self.assertIsNone(self.tasks.claim("planner-b"))

    def test_expired_lease_at_attempt_limit_goes_to_dead_letter(self):
        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_tasks SET max_attempts=1 WHERE task_id=?",
                (self.task["task_id"],),
            )
        self.tasks.claim("planner-a")
        self.expire()
        recovered = self.tasks.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "DEAD_LETTER")
        self.assertIsNone(self.tasks.claim("planner-b"))

    def test_queued_cancellation_is_terminal_and_audited(self):
        cancelled = self.tasks.cancel(self.task["task_id"], "operator")
        self.assertEqual(cancelled["state"], "CANCELLED")
        self.assertIsNone(self.tasks.claim("planner"))
        events = self.tasks.events(self.task["task_id"])
        self.assertEqual(events[-1]["event"], "cancelled")
        self.assertEqual(events[-1]["detail"]["actor"], "operator")

    def test_released_planning_task_cancels_without_waiting_for_a_worker(self):
        claimed = self.tasks.claim("planner-a")
        planned = self.tasks.transition(
            self.task["task_id"], "planner-a", claimed["lease_generation"],
            "PLANNING", expected_version=claimed["version"],
        )
        self.tasks.release(self.task["task_id"], "planner-a", claimed["lease_generation"])
        cancelled = self.tasks.cancel(self.task["task_id"], "operator")
        self.assertEqual(cancelled["state"], "CANCELLED")
        self.assertIsNone(cancelled["worker"])
        self.assertIsNone(cancelled["lease_until"])
        self.assertIsNone(self.tasks.claim("planner-b"))

    def test_already_expired_lease_cancels_immediately(self):
        self.tasks.claim("planner-a")
        self.expire()
        cancelled = self.tasks.cancel(self.task["task_id"], "operator")
        self.assertEqual(cancelled["state"], "CANCELLED")
        self.assertIsNone(cancelled["worker"])
        self.assertIsNone(self.tasks.claim("planner-b"))

    def test_running_cancellation_requires_current_lease_acknowledgement(self):
        claimed = self.tasks.claim("planner-a")
        requested = self.tasks.cancel(self.task["task_id"], "operator")
        repeated = self.tasks.cancel(self.task["task_id"], "operator")
        self.assertEqual(requested["state"], "CANCEL_REQUESTED")
        self.assertEqual(repeated["version"], requested["version"])
        with self.assertRaises(JobConflict):
            self.tasks.transition(
                self.task["task_id"], "planner-a", claimed["lease_generation"],
                "PLANNING", expected_version=requested["version"],
            )
        with self.assertRaises(JobConflict):
            self.tasks.acknowledge_cancel(
                self.task["task_id"], "planner-b", claimed["lease_generation"]
            )
        cancelled = self.tasks.acknowledge_cancel(
            self.task["task_id"], "planner-a", claimed["lease_generation"]
        )
        self.assertEqual(cancelled["state"], "CANCELLED")
        self.assertIsNone(cancelled["worker"])
        self.assertIsNone(self.tasks.claim("planner-b"))

    def test_cancellation_is_completed_after_expired_worker_lease(self):
        self.tasks.claim("planner-a")
        self.tasks.cancel(self.task["task_id"], "operator")
        self.expire()
        recovered = self.tasks.recover_expired_leases()
        self.assertEqual(recovered[0]["state"], "CANCELLED")
        self.assertIsNone(self.tasks.claim("planner-b"))

    def test_restart_preserves_attempt_and_recovery_metadata(self):
        claimed = self.tasks.claim("planner-a")
        self.tasks.cancel(self.task["task_id"], "operator")
        restarted_jobs = JobStore(self.path)
        restarted_tasks = WorkerTaskStore(restarted_jobs)
        restored = restarted_tasks.get(self.task["task_id"])
        self.assertEqual(restored["state"], "CANCEL_REQUESTED")
        self.assertEqual(restored["attempt_count"], claimed["attempt_count"])
        self.assertEqual(restored["lease_generation"], claimed["lease_generation"])
        self.assertEqual(restored["cancel_requested_at"], self.tasks.get(self.task["task_id"])["cancel_requested_at"])


if __name__ == "__main__":
    unittest.main()
