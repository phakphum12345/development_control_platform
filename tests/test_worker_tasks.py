import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.cloud_gateway.job_control import JobConflict, JobStore
from tools.cloud_gateway.worker_tasks import WorkerTaskPolicyError, WorkerTaskStore


class DurableWorkerTaskStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "dcp-jobs.sqlite3")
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
                "title": "Implement safe queue checkpoint",
                "url": "https://github.com/acme/dcp/issues/42",
                "revision": "2026-12-07T10:00:00Z",
                "dependencies": [40, 41],
                "labels": ["dcp:automation-ready"],
                "status": "READY",
                "hasAcceptanceCriteria": True,
                "openDependencies": [],
                "missingDependencies": [],
                "pullRequests": [],
            }],
        }
        self.source_sha = "a" * 40

    def tearDown(self):
        self.temp.cleanup()

    def enqueue_one(self):
        return self.tasks.enqueue(
            self.queue, repository="acme/dcp", source_sha=self.source_sha
        )[0]

    def test_enqueue_is_durable_and_idempotent_for_same_revision(self):
        first = self.enqueue_one()
        again = self.enqueue_one()
        self.assertEqual(first["task_id"], again["task_id"])
        self.assertEqual(first["state"], "ELIGIBLE")
        self.assertEqual(first["dependencies"], [40, 41])
        self.assertEqual(self.tasks.get(first["task_id"])["source_sha"], self.source_sha)
        self.assertEqual(len(self.tasks.events(first["task_id"])), 1)

    def test_policy_must_disable_mutation_execution_and_merge(self):
        for key in ("mutations_enabled", "code_execution_enabled", "merge_enabled"):
            invalid = {**self.queue, "policy": {**self.queue["policy"], key: True}}
            with self.subTest(key=key), self.assertRaises(WorkerTaskPolicyError):
                self.tasks.enqueue(invalid, repository="acme/dcp", source_sha=self.source_sha)

    def test_issue_url_must_match_repository_and_issue_number(self):
        invalid_item = {**self.queue["ready_queue"][0], "url": "https://github.com/other/repo/issues/42"}
        invalid = {**self.queue, "ready_queue": [invalid_item]}
        with self.assertRaisesRegex(WorkerTaskPolicyError, "URL does not match"):
            self.tasks.enqueue(invalid, repository="acme/dcp", source_sha=self.source_sha)

    def test_issue_must_meet_explicit_automation_ready_gate(self):
        invalid_item = {**self.queue["ready_queue"][0], "labels": []}
        invalid = {**self.queue, "ready_queue": [invalid_item]}
        with self.assertRaisesRegex(WorkerTaskPolicyError, "explicit automation-ready gate"):
            self.tasks.enqueue(invalid, repository="acme/dcp", source_sha=self.source_sha)

    def test_queue_summary_must_match_ready_candidates(self):
        invalid = {**self.queue, "summary": {"ready_candidates": 0}}
        with self.assertRaisesRegex(WorkerTaskPolicyError, "summary does not match"):
            self.tasks.enqueue(invalid, repository="acme/dcp", source_sha=self.source_sha)

    def test_duplicate_issue_and_bad_dependency_are_rejected(self):
        duplicate = {**self.queue, "summary": {"ready_candidates": 2},
                     "ready_queue": self.queue["ready_queue"] * 2}
        with self.assertRaisesRegex(WorkerTaskPolicyError, "duplicate Issue"):
            self.tasks.enqueue(duplicate, repository="acme/dcp", source_sha=self.source_sha)
        bad = {**self.queue, "ready_queue": [{**self.queue["ready_queue"][0], "dependencies": [True]}]}
        with self.assertRaisesRegex(WorkerTaskPolicyError, "invalid dependencies"):
            self.tasks.enqueue(bad, repository="acme/dcp", source_sha=self.source_sha)

    def test_two_claimers_cannot_claim_the_same_task(self):
        self.enqueue_one()
        other_jobs = JobStore(self.path)
        other_tasks = WorkerTaskStore(other_jobs)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda pair: pair[1].claim(pair[0]),
                [("worker-a", self.tasks), ("worker-b", other_tasks)],
            ))
        self.assertEqual(sum(result is not None for result in results), 1)
        claimed = next(result for result in results if result is not None)
        self.assertEqual(claimed["lease_generation"], 1)
        self.assertEqual(claimed["state"], "CLAIMED")

    def test_stale_lease_generation_is_fenced_after_reclaim(self):
        task = self.enqueue_one()
        first = self.tasks.claim("worker-old")
        with self.jobs.db() as db:
            db.execute("UPDATE automation_tasks SET lease_until=? WHERE task_id=?",
                       ("2000-01-01T00:00:00+00:00", task["task_id"]))
        second = self.tasks.claim("worker-new")
        self.assertEqual(second["lease_generation"], first["lease_generation"] + 1)
        with self.assertRaisesRegex(JobConflict, "current fenced"):
            self.tasks.transition(task["task_id"], "worker-old", first["lease_generation"],
                                  "PLANNING", expected_version=first["version"])
        planned = self.tasks.transition(task["task_id"], "worker-new", second["lease_generation"],
                                        "PLANNING", expected_version=second["version"])
        self.assertEqual(planned["state"], "PLANNING")

    def test_version_fence_and_invalid_execution_transition(self):
        task = self.enqueue_one()
        claimed = self.tasks.claim("planner")
        with self.assertRaisesRegex(JobConflict, "stale worker task version"):
            self.tasks.transition(task["task_id"], "planner", claimed["lease_generation"],
                                  "PLANNING", expected_version=claimed["version"] - 1)
        with self.assertRaisesRegex(WorkerTaskPolicyError, "not allowed"):
            self.tasks.transition(task["task_id"], "planner", claimed["lease_generation"],
                                  "PATCHING", expected_version=claimed["version"])

    def test_retryable_failures_use_bounded_backoff_then_quarantine(self):
        task = self.enqueue_one()
        first = self.tasks.claim("planner")
        self.assertEqual(first["attempt_count"], 1)

        retry_one = self.tasks.record_failure(
            task["task_id"], "planner", first["lease_generation"],
            expected_version=first["version"],
            error_code="provider_timeout", retryable=True,
        )
        self.assertEqual(retry_one["state"], "RETRY_WAIT")
        self.assertEqual(retry_one["last_error_code"], "provider_timeout")
        self.assertTrue(retry_one["retry_after"])
        self.assertEqual(retry_one["attempt_count"], 1)

        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_tasks SET retry_after=? WHERE task_id=?",
                ("2000-01-01T00:00:00+00:00", task["task_id"]),
            )
        second = self.tasks.claim("planner")
        self.assertEqual(second["attempt_count"], 2)
        retry_two = self.tasks.record_failure(
            task["task_id"], "planner", second["lease_generation"],
            expected_version=second["version"],
            error_code="provider_timeout", retryable=True,
        )
        self.assertEqual(retry_two["state"], "RETRY_WAIT")

        with self.jobs.db() as db:
            db.execute(
                "UPDATE automation_tasks SET retry_after=? WHERE task_id=?",
                ("2000-01-01T00:00:00+00:00", task["task_id"]),
            )
        third = self.tasks.claim("planner")
        self.assertEqual(third["attempt_count"], 3)
        quarantined = self.tasks.record_failure(
            task["task_id"], "planner", third["lease_generation"],
            expected_version=third["version"],
            error_code="provider_timeout", retryable=True,
        )
        self.assertEqual(quarantined["state"], "QUARANTINED")
        self.assertEqual(quarantined["quarantine_reason"], "retry_budget_exhausted")
        self.assertIsNone(quarantined["worker"])
        self.assertIsNone(self.tasks.claim("planner"))
        events = self.tasks.events(task["task_id"])
        self.assertEqual(
            [event["event"] for event in events].count("retry_wait"), 2
        )
        self.assertEqual(
            [event["event"] for event in events].count("quarantined"), 1
        )

    def test_nonretryable_failure_is_terminal_without_retry(self):
        task = self.enqueue_one()
        claimed = self.tasks.claim("planner")
        failed = self.tasks.record_failure(
            task["task_id"], "planner", claimed["lease_generation"],
            expected_version=claimed["version"],
            error_code="policy_denied", retryable=False,
        )
        self.assertEqual(failed["state"], "FAILED")
        self.assertEqual(failed["last_error_code"], "policy_denied")
        self.assertIsNone(failed["retry_after"])
        self.assertIsNone(self.tasks.claim("another-planner"))

    def test_expired_lease_at_retry_budget_is_quarantined(self):
        task = self.enqueue_one()
        claimed = self.tasks.claim("planner")
        with self.jobs.db() as db:
            db.execute(
                """UPDATE automation_tasks
                   SET attempt_count=max_attempts,lease_until=?
                   WHERE task_id=?""",
                ("2000-01-01T00:00:00+00:00", task["task_id"]),
            )
        self.assertIsNone(self.tasks.claim("replacement-planner"))
        saved = self.tasks.get(task["task_id"])
        self.assertEqual(saved["state"], "QUARANTINED")
        self.assertEqual(
            saved["quarantine_reason"], "lease_retry_budget_exhausted"
        )
        self.assertIsNone(saved["worker"])

    def test_new_verified_revision_supersedes_old_unclaimed_plan(self):
        old = self.enqueue_one()
        new_queue = {
            **self.queue,
            "ready_queue": [{
                **self.queue["ready_queue"][0],
                "revision": "2026-12-20T03:00:00Z",
            }],
        }
        new = self.tasks.enqueue(
            new_queue, repository="acme/dcp", source_sha="b" * 40
        )[0]
        self.assertNotEqual(old["task_id"], new["task_id"])
        old_after = self.tasks.get(old["task_id"])
        self.assertEqual(old_after["state"], "SUPERSEDED")
        self.assertEqual(old_after["superseded_by_task_id"], new["task_id"])
        self.assertEqual(old_after["superseded_by_sha"], "b" * 40)
        self.assertEqual(new["state"], "ELIGIBLE")
        self.assertEqual(
            self.tasks.events(old["task_id"])[-1]["event"], "superseded"
        )

    def test_new_verified_revision_supersedes_quarantined_old_plan(self):
        old = self.enqueue_one()
        for attempt in range(3):
            claimed = self.tasks.claim("planner")
            self.assertEqual(claimed["attempt_count"], attempt + 1)
            failed = self.tasks.record_failure(
                old["task_id"], "planner", claimed["lease_generation"],
                expected_version=claimed["version"],
                error_code="provider_timeout", retryable=True,
            )
            if attempt < 2:
                self.assertEqual(failed["state"], "RETRY_WAIT")
                with self.jobs.db() as db:
                    db.execute(
                        "UPDATE automation_tasks SET retry_after=? WHERE task_id=?",
                        ("2000-01-01T00:00:00+00:00", old["task_id"]),
                    )
            else:
                self.assertEqual(failed["state"], "QUARANTINED")

        new_queue = {
            **self.queue,
            "ready_queue": [{
                **self.queue["ready_queue"][0],
                "revision": "2026-12-20T04:00:00Z",
            }],
        }
        new = self.tasks.enqueue(
            new_queue, repository="acme/dcp", source_sha="d" * 40
        )[0]
        saved = self.tasks.get(old["task_id"])
        self.assertEqual(saved["state"], "SUPERSEDED")
        self.assertEqual(saved["superseded_by_task_id"], new["task_id"])
        self.assertEqual(saved["superseded_by_sha"], "d" * 40)
        self.assertIsNone(saved["quarantine_reason"])

    def test_active_worker_can_supersede_after_source_revalidation(self):
        task = self.enqueue_one()
        claimed = self.tasks.claim("planner")
        superseded = self.tasks.supersede(
            task["task_id"], "planner", claimed["lease_generation"],
            expected_version=claimed["version"],
            replacement_source_sha="c" * 40,
            replacement_revision="issue-revision-2",
        )
        self.assertEqual(superseded["state"], "SUPERSEDED")
        self.assertEqual(superseded["superseded_by_sha"], "c" * 40)
        self.assertIsNone(superseded["worker"])
        with self.assertRaises(JobConflict):
            self.tasks.transition(
                task["task_id"], "planner", claimed["lease_generation"],
                "PLANNING", expected_version=claimed["version"],
            )

    def test_plan_created_requires_verified_checkpoint_then_waits_for_review(self):
        task = self.enqueue_one()
        claimed = self.tasks.claim("planner")
        planning = self.tasks.transition(
            task["task_id"], "planner", claimed["lease_generation"],
            "PLANNING", expected_version=claimed["version"],
        )
        checkpoint = {
            "version": 1,
            "step": "plan-created",
            "safe_to_resume": False,
            "data": {
                "plan_sha256": "d" * 64,
                "evidence_refs": ["github:acme/dcp/issues/42", "main:" + self.source_sha],
            },
        }
        saved = self.tasks.checkpoint(
            task["task_id"], "planner", claimed["lease_generation"], 1, checkpoint
        )
        review = self.tasks.transition(
            task["task_id"], "planner", claimed["lease_generation"],
            "NEEDS_REVIEW", expected_version=saved["version"],
        )
        self.assertEqual(review["state"], "NEEDS_REVIEW")
        self.assertEqual(review["checkpoint_integrity"], "verified")
        self.assertIsNone(review["worker"])
        events = [event["event"] for event in self.tasks.events(task["task_id"])]
        self.assertIn("plan_created", events)
        self.assertIn("needs_review", events)
        with self.assertRaises(WorkerTaskPolicyError):
            self.tasks.transition(
                task["task_id"], "planner", claimed["lease_generation"],
                "COMPLETED", expected_version=review["version"],
            )

    def test_blocked_state_requires_safe_auditable_reason_code(self):
        task = self.enqueue_one()
        claimed = self.tasks.claim("planner")
        blocked = self.tasks.transition(
            task["task_id"], "planner", claimed["lease_generation"],
            "BLOCKED", expected_version=claimed["version"],
            reason_code="dependency_snapshot_stale",
        )
        self.assertEqual(blocked["state"], "BLOCKED")
        self.assertEqual(blocked["blocked_reason"], "dependency_snapshot_stale")
        with self.assertRaises(WorkerTaskPolicyError):
            self.tasks.claim("another-planner")

    def test_ready_item_requires_measurable_acceptance_criteria(self):
        invalid = {
            **self.queue,
            "ready_queue": [{
                **self.queue["ready_queue"][0],
                "hasAcceptanceCriteria": False,
            }],
        }
        with self.assertRaisesRegex(WorkerTaskPolicyError, "verified Acceptance Criteria"):
            self.tasks.enqueue(
                invalid, repository="acme/dcp", source_sha=self.source_sha
            )

    def test_checkpoint_is_sequenced_idempotent_and_rejects_sensitive_fields(self):
        task = self.enqueue_one()
        claimed = self.tasks.claim("planner")
        checkpoint = {
            "version": 1, "step": "queue-inspected", "safe_to_resume": True,
            "data": {"issue": 42, "source_sha": self.source_sha},
        }
        saved = self.tasks.checkpoint(task["task_id"], "planner", claimed["lease_generation"], 1, checkpoint)
        replay = self.tasks.checkpoint(task["task_id"], "planner", claimed["lease_generation"], 1, checkpoint)
        self.assertEqual(saved["checkpoint_sha256"], replay["checkpoint_sha256"])
        self.assertEqual(replay["checkpoint_seq"], 1)
        with self.assertRaisesRegex(JobConflict, "advance exactly once"):
            self.tasks.checkpoint(task["task_id"], "planner", claimed["lease_generation"], 3, checkpoint)
        with self.assertRaisesRegex(ValueError, "sensitive field"):
            self.tasks.checkpoint(task["task_id"], "planner", claimed["lease_generation"], 2, {
                **checkpoint, "data": {"api_token": "never persist"},
            })

    def test_release_and_resume_preserve_state_but_rotate_lease_generation(self):
        task = self.enqueue_one()
        first = self.tasks.claim("planner-a")
        planned = self.tasks.transition(task["task_id"], "planner-a", first["lease_generation"],
                                        "PLANNING", expected_version=first["version"])
        released = self.tasks.release(task["task_id"], "planner-a", first["lease_generation"])
        self.assertEqual(released["state"], "PLANNING")
        self.assertIsNone(released["worker"])
        resumed = self.tasks.claim("planner-b")
        self.assertEqual(resumed["state"], "PLANNING")
        self.assertEqual(resumed["lease_generation"], first["lease_generation"] + 1)
        self.assertGreater(resumed["version"], planned["version"])


if __name__ == "__main__":
    unittest.main()
