import unittest

from tools.dcp_worker_dry_run import (
    PolicyError,
    idempotency_key,
    plan_queue,
    transition,
)


class WorkerDryRunTests(unittest.TestCase):
    def setUp(self):
        self.queue = {
            "mode": "read-only-planning",
            "policy": {
                "mutations_enabled": False,
                "code_execution_enabled": False,
                "merge_enabled": False,
            },
            "ready_queue": [
                {"number": 12, "title": "First task", "url": "https://github.com/acme/dcp/issues/12",
                 "dependencies": [10, 11], "updated_at": "2026-12-07T00:00:00Z"},
            ],
        }

    def test_plans_existing_queue_without_enabling_execution_or_writes(self):
        result = plan_queue(
            self.queue, source_sha="a" * 40, repository="acme/dcp"
        )
        self.assertEqual(result["summary"], {
            "proposed": 1, "execution_enabled": 0, "repository_mutations": 0
        })
        task = result["tasks"][0]
        self.assertEqual(task["state"], "PLANNING")
        self.assertEqual(task["dependencies"], [10, 11])
        self.assertFalse(task["execution_enabled"])
        self.assertFalse(task["repository_mutations_enabled"])
        self.assertEqual([step["to"] for step in task["transitions"]],
                         ["ELIGIBLE", "CLAIMED", "PLANNING"])

    def test_idempotency_key_is_stable_and_bound_to_source_sha(self):
        first = idempotency_key(
            repository="Acme/DCP", issue=12, revision="r1",
            source_sha="A" * 40,
        )
        same = idempotency_key(
            repository="acme/dcp", issue=12, revision="r1",
            source_sha="a" * 40,
        )
        changed = idempotency_key(
            repository="acme/dcp", issue=12, revision="r1",
            source_sha="b" * 40,
        )
        self.assertEqual(first, same)
        self.assertNotEqual(first, changed)

    def test_stale_version_is_rejected(self):
        with self.assertRaisesRegex(PolicyError, "stale task version"):
            transition("ELIGIBLE", "CLAIMED", expected_version=1,
                       actual_version=2)

    def test_invalid_transition_is_rejected(self):
        with self.assertRaisesRegex(PolicyError, "invalid transition"):
            transition("DISCOVERED", "MERGED", expected_version=0,
                       actual_version=0)

    def test_dry_run_cannot_cross_into_execution(self):
        with self.assertRaisesRegex(PolicyError, "execution boundary"):
            transition("PLANNING", "PATCHING", expected_version=3,
                       actual_version=3, dry_run=True)

    def test_non_read_only_queue_is_rejected(self):
        self.queue["policy"]["mutations_enabled"] = True
        with self.assertRaisesRegex(PolicyError, "not read-only"):
            plan_queue(self.queue, source_sha="a" * 40, repository="acme/dcp")

    def test_merge_enabled_queue_is_rejected(self):
        self.queue["policy"]["merge_enabled"] = True
        with self.assertRaisesRegex(PolicyError, "not read-only"):
            plan_queue(self.queue, source_sha="a" * 40, repository="acme/dcp")

    def test_duplicate_issue_is_rejected(self):
        self.queue["ready_queue"].append(dict(self.queue["ready_queue"][0]))
        with self.assertRaisesRegex(PolicyError, "duplicate issue"):
            plan_queue(self.queue, source_sha="a" * 40, repository="acme/dcp")

    def test_malformed_queue_item_is_rejected(self):
        self.queue["ready_queue"] = [{"number": "12"}]
        with self.assertRaisesRegex(PolicyError, "malformed queue item"):
            plan_queue(self.queue, source_sha="a" * 40, repository="acme/dcp")


if __name__ == "__main__":
    unittest.main()
