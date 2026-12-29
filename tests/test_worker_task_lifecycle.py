import tempfile
import unittest
from pathlib import Path

from tools.cloud_gateway.job_control import JobConflict, JobStore
from tools.cloud_gateway.worker_tasks import WorkerTaskIntegrityError, WorkerTaskStore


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

    def test_idempotency_is_independent_of_delivery_provenance(self):
        first_delivery = "11111111-1111-4111-8111-111111111111"
        second_delivery = "22222222-2222-4222-8222-222222222222"
        first = self.tasks.enqueue(
            self.queue, repository="acme/dcp", source_sha="b" * 40,
            policy_version="audit-v1",
            provenance={"delivery_id": first_delivery, "actor_id": 101, "actor_login": "actor-one"},
        )[0]
        duplicate = self.tasks.enqueue(
            self.queue, repository="acme/dcp", source_sha="b" * 40,
            policy_version="audit-v1",
            provenance={"delivery_id": second_delivery, "actor_id": 202, "actor_login": "actor-two"},
        )[0]
        self.assertEqual(first["task_id"], duplicate["task_id"])
        self.assertEqual(duplicate["origin_delivery_id"], first_delivery)
        self.assertEqual(duplicate["origin_actor_id"], 101)

    def test_task_reads_and_idempotent_enqueue_fail_closed_on_audit_tampering(self):
        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_task_audit SET detail=? WHERE task_id=?",
                ('{"tampered":true}', self.task["task_id"]),
            )
        with self.assertRaises(WorkerTaskIntegrityError):
            self.tasks.get(self.task["task_id"])
        with self.assertRaises(WorkerTaskIntegrityError):
            self.tasks.list_recent()
        with self.assertRaises(WorkerTaskIntegrityError):
            self.tasks.enqueue(self.queue, repository="acme/dcp", source_sha="a" * 40)
        with self.assertRaises(WorkerTaskIntegrityError):
            self.tasks.recover_expired_leases()

    def test_truncated_audit_suffix_is_detected_by_persisted_chain_head(self):
        # Enqueue creates the initial audit row; claim appends a second row so
        # this regression specifically proves deletion of a terminal suffix.
        self.tasks.claim("audit-truncation-seed")
        with self.jobs.db() as db:
            before = db.execute(
                "SELECT head_id,head_hash FROM automation_task_audit_meta WHERE singleton_id=1"
            ).fetchone()
        self.assertGreater(before["head_id"], 1)
        with self.jobs.db() as db:
            db.execute(
                "DELETE FROM automation_task_audit WHERE id=?",
                (before["head_id"],),
            )
        with self.assertRaisesRegex(
            WorkerTaskIntegrityError, "audit chain head does not match persisted anchor"
        ):
            self.tasks.get(self.task["task_id"])

    def test_deleted_audit_chain_is_not_silently_rebuilt_on_restart(self):
        with self.jobs.db() as db:
            audit_count = db.execute(
                "SELECT COUNT(*) FROM automation_task_audit"
            ).fetchone()[0]
            legacy_count = db.execute(
                "SELECT COUNT(*) FROM automation_task_events"
            ).fetchone()[0]
        self.assertGreater(audit_count, 0)
        self.assertGreater(legacy_count, 0)

        with self.jobs.db() as db:
            db.execute("DELETE FROM automation_task_audit")

        with self.assertRaisesRegex(
            WorkerTaskIntegrityError, "audit chain is missing after initialization"
        ):
            WorkerTaskStore(self.jobs)

    def test_additive_migration_preserves_legacy_task_rows(self):
        legacy_path = str(Path(self.temp.name) / "legacy-jobs.sqlite3")
        legacy_jobs = JobStore(legacy_path)
        with legacy_jobs.db() as db:
            db.execute("""
                CREATE TABLE automation_tasks (
                    task_id TEXT PRIMARY KEY,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    fingerprint TEXT NOT NULL,
                    repository TEXT NOT NULL,
                    issue_number INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    issue_url TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    source_sha TEXT NOT NULL,
                    policy_version TEXT NOT NULL,
                    dependencies_json TEXT NOT NULL,
                    state TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    worker TEXT,
                    lease_until TEXT,
                    lease_generation INTEGER NOT NULL DEFAULT 0,
                    checkpoint_json TEXT,
                    checkpoint_seq INTEGER NOT NULL DEFAULT 0,
                    checkpoint_sha256 TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            db.execute(
                """INSERT INTO automation_tasks(
                    task_id,idempotency_key,fingerprint,repository,issue_number,title,issue_url,
                    revision,source_sha,policy_version,dependencies_json,state,created_at,updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    "legacy-task", "legacy-idem", "legacy-fingerprint", "acme/dcp", 77,
                    "Legacy task", "https://github.com/acme/dcp/issues/77",
                    "2026-12-01T00:00:00Z", "c" * 40, "legacy-v1", "[]", "ELIGIBLE",
                    "2026-12-01T00:00:00+00:00", "2026-12-01T00:00:00+00:00",
                ),
            )
            db.execute("""
                CREATE TABLE automation_task_events (
                    id INTEGER PRIMARY KEY, task_id TEXT NOT NULL, event TEXT NOT NULL,
                    detail TEXT NOT NULL, created_at TEXT NOT NULL
                )
            """)
            db.execute(
                "INSERT INTO automation_task_events(task_id,event,detail,created_at) VALUES(?,?,?,?)",
                ("legacy-task", "eligible", '{"issue":77}', "2026-12-01T00:00:00+00:00"),
            )
        migrated = WorkerTaskStore(legacy_jobs)
        row = migrated.get("legacy-task")
        self.assertEqual(row["title"], "Legacy task")
        self.assertEqual(row["state"], "ELIGIBLE")
        self.assertEqual(row["attempt_count"], 0)
        self.assertEqual(row["max_attempts"], 3)
        self.assertIsNone(row["origin_delivery_id"])
        migrated_events = migrated.events("legacy-task")
        self.assertEqual(len(migrated_events), 1)
        self.assertEqual(migrated_events[0]["event"], "eligible")
        self.assertEqual(migrated_events[0]["source_sha"], "c" * 40)
        self.assertEqual(migrated_events[0]["lease_generation"], 0)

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

    def test_release_on_final_attempt_dead_letters_instead_of_stranding(self):
        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_tasks SET max_attempts=1 WHERE task_id=?",
                (self.task["task_id"],),
            )
        final = self.tasks.claim("planner-final")
        self.assertEqual(final["attempt_count"], 1)
        released = self.tasks.release(
            self.task["task_id"], "planner-final", final["lease_generation"]
        )
        self.assertEqual(released["state"], "DEAD_LETTER")
        self.assertEqual(released["last_error_code"], "RETRY_BUDGET_EXHAUSTED")
        self.assertIsNotNone(released["dead_lettered_at"])
        self.assertIsNone(released["worker"])
        self.assertIsNone(released["lease_until"])
        self.assertIsNone(self.tasks.claim("planner-next"))
        self.assertEqual(self.tasks.events(self.task["task_id"])[-1]["event"], "dead_lettered")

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
        dead = self.tasks.get(self.task["task_id"])
        self.assertEqual(
            dead["last_error_code"], "LEASE_EXPIRED_RETRY_BUDGET_EXHAUSTED"
        )
        self.assertEqual(
            self.tasks.events(self.task["task_id"])[-1]["detail"]["last_error_code"],
            "LEASE_EXPIRED_RETRY_BUDGET_EXHAUSTED",
        )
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

    def test_cancel_ack_rejects_boolean_lease_generation(self):
        claimed = self.tasks.claim("planner-a")
        self.tasks.cancel(self.task["task_id"], "operator")
        with self.assertRaisesRegex(ValueError, "positive integer"):
            self.tasks.acknowledge_cancel(
                self.task["task_id"], "planner-a", True
            )
        cancelled = self.tasks.acknowledge_cancel(
            self.task["task_id"], "planner-a", claimed["lease_generation"]
        )
        self.assertEqual(cancelled["state"], "CANCELLED")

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


    def test_all_task_mutations_fail_closed_when_audit_chain_is_tampered(self):
        actions = (
            "claim", "heartbeat", "transition", "checkpoint", "release",
            "cancel", "acknowledge_cancel", "resume_unknown",
        )
        for action in actions:
            with self.subTest(action=action), tempfile.TemporaryDirectory() as temp:
                jobs = JobStore(str(Path(temp) / "jobs.sqlite3"))
                tasks = WorkerTaskStore(jobs)
                task = tasks.enqueue(
                    self.queue, repository="acme/dcp", source_sha="a" * 40
                )[0]
                task_id = task["task_id"]
                claimed = None

                if action in {
                    "heartbeat", "transition", "checkpoint", "release",
                    "acknowledge_cancel",
                }:
                    claimed = tasks.claim("planner-a")
                if action == "acknowledge_cancel":
                    requested = tasks.cancel(task_id, "operator")
                    self.assertEqual(requested["state"], "CANCEL_REQUESTED")
                if action == "resume_unknown":
                    tasks.claim("planner-a")
                    with jobs.db() as db:
                        db.execute(
                            "UPDATE automation_tasks SET lease_until=? WHERE task_id=?",
                            ("2000-01-01T00:00:00+00:00", task_id),
                        )
                    recovered = tasks.recover_expired_leases()
                    self.assertEqual(recovered[0]["state"], "UNKNOWN")

                with jobs.db() as db:
                    db.execute(
                        "UPDATE automation_task_audit SET detail=? "
                        "WHERE id=(SELECT MAX(id) FROM automation_task_audit)",
                        ('{"tampered":true}',),
                    )
                    before = db.execute(
                        "SELECT state,version FROM automation_tasks WHERE task_id=?",
                        (task_id,),
                    ).fetchone()

                with self.assertRaises(WorkerTaskIntegrityError):
                    if action == "claim":
                        tasks.claim("planner-a")
                    elif action == "heartbeat":
                        tasks.heartbeat(task_id, "planner-a", claimed["lease_generation"])
                    elif action == "transition":
                        tasks.transition(
                            task_id, "planner-a", claimed["lease_generation"],
                            "PLANNING", expected_version=claimed["version"],
                        )
                    elif action == "checkpoint":
                        tasks.checkpoint(
                            task_id, "planner-a", claimed["lease_generation"], 1,
                            {
                                "version": 1, "step": "plan",
                                "safe_to_resume": True, "data": {"issue": 42},
                            },
                        )
                    elif action == "release":
                        tasks.release(task_id, "planner-a", claimed["lease_generation"])
                    elif action == "cancel":
                        tasks.cancel(task_id, "operator")
                    elif action == "acknowledge_cancel":
                        tasks.acknowledge_cancel(
                            task_id, "planner-a", claimed["lease_generation"]
                        )
                    elif action == "resume_unknown":
                        tasks.resume_unknown(task_id, "operator")

                with jobs.db() as db:
                    after = db.execute(
                        "SELECT state,version FROM automation_tasks WHERE task_id=?",
                        (task_id,),
                    ).fetchone()
                self.assertEqual(tuple(after), tuple(before))


if __name__ == "__main__":
    unittest.main()
