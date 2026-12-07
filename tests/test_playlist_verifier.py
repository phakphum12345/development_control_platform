import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from tools.cloud_gateway.job_control import JobStore
from tools.cloud_gateway.playlist_verifier import (
    PlaylistVerificationError,
    REPOSITORY,
    verify_playlist_queue,
)
from tools.cloud_gateway.worker_tasks import WorkerTaskStore


MAIN = "a" * 40
ISSUE_UPDATED = "2026-12-07T10:00:00Z"


class FakeGitHub:
    def __init__(self):
        self.issues = {
            42: {
                "number": 42,
                "title": "Complete durable Play verification",
                "html_url": "https://github.com/" + REPOSITORY + "/issues/42",
                "state": "open",
                "updated_at": ISSUE_UPDATED,
                "body": "## Acceptance Criteria\n- [ ] Server verifies GitHub state.\n",
                "labels": [{"name": "dcp:automation-ready"}],
            },
            41: {
                "number": 41,
                "title": "Dependency",
                "html_url": "https://github.com/" + REPOSITORY + "/issues/41",
                "state": "closed",
                "updated_at": ISSUE_UPDATED,
                "body": "",
                "labels": [],
            },
        }
        self.pulls = []
        self.ref_reads = 0
        self.dependency_reads = 0
        self.flip_main_after_first_read = False
        self.reopen_dependency_after_first_read = False

    def __call__(self, path):
        if path == "/git/ref/heads/main":
            self.ref_reads += 1
            sha = "b" * 40 if self.flip_main_after_first_read and self.ref_reads > 1 else MAIN
            return {"object": {"sha": sha}}
        if path.startswith("/issues/"):
            number = int(path.rsplit("/", 1)[1])
            if number not in self.issues:
                raise PlaylistVerificationError("not found", 409)
            if number == 41:
                self.dependency_reads += 1
                if self.reopen_dependency_after_first_read and self.dependency_reads > 1:
                    return {**self.issues[number], "state": "open"}
            return self.issues[number]
        if path.startswith("/pulls?"):
            return self.pulls
        raise PlaylistVerificationError("unexpected path", 503)


def queue_for(issue=42, dependencies=None):
    return {
        "schema_version": 1,
        "mode": "read-only-planning",
        "policy": {
            "ready_label": "dcp:automation-ready",
            "mutations_enabled": False,
            "code_execution_enabled": False,
            "merge_enabled": False,
        },
        "summary": {"ready_candidates": 1},
        "ready_queue": [{
            "number": issue,
            "title": "Complete durable Play verification",
            "url": "https://github.com/" + REPOSITORY + "/issues/" + str(issue),
            "revision": ISSUE_UPDATED,
            "dependencies": dependencies or [],
            "labels": ["dcp:automation-ready"],
            "status": "READY",
            "hasAcceptanceCriteria": True,
            "openDependencies": [],
            "missingDependencies": [],
            "pullRequests": [],
        }],
    }


class PlaylistVerifierTests(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub()

    def verify(self, queue=None, sha=MAIN):
        return verify_playlist_queue(
            queue or queue_for(), sha, repository=REPOSITORY, fetch_json=self.github
        )

    def test_rebuilds_verified_queue_from_github_truth(self):
        verified = self.verify()
        self.assertEqual(verified["ready_queue"][0]["number"], 42)
        self.assertEqual(verified["summary"]["ready_candidates"], 1)
        self.assertFalse(verified["policy"]["code_execution_enabled"])

    def test_empty_queue_is_a_valid_noop_but_still_checks_main_sha(self):
        empty = queue_for()
        empty["summary"] = {"ready_candidates": 0}
        empty["ready_queue"] = []
        self.assertEqual(self.verify(empty)["ready_queue"], [])
        with self.assertRaisesRegex(PlaylistVerificationError, "stale"):
            self.verify(empty, "b" * 40)

    def test_rejects_stale_main_sha(self):
        with self.assertRaisesRegex(PlaylistVerificationError, "stale"):
            self.verify(sha="b" * 40)

    def test_rejects_fabricated_issue(self):
        with self.assertRaisesRegex(PlaylistVerificationError, "missing or inaccessible"):
            self.verify(queue_for(issue=99))

    def test_rejects_forged_ready_label(self):
        self.github.issues[42]["labels"] = []
        with self.assertRaisesRegex(PlaylistVerificationError, "explicit automation-ready"):
            self.verify()

    def test_rejects_incomplete_acceptance_criteria(self):
        self.github.issues[42]["body"] = "No acceptance section."
        with self.assertRaisesRegex(PlaylistVerificationError, "acceptance criteria"):
            self.verify()

    def test_rejects_stale_issue_revision(self):
        candidate = queue_for()
        candidate["ready_queue"][0]["revision"] = "2026-12-06T00:00:00Z"
        with self.assertRaisesRegex(PlaylistVerificationError, "stale or fabricated"):
            self.verify(candidate)

    def test_rejects_open_or_missing_dependency(self):
        self.github.issues[42]["body"] += "\n## Dependencies\n- #41\n"
        candidate = queue_for(dependencies=[41])
        self.github.issues[41]["state"] = "open"
        with self.assertRaisesRegex(PlaylistVerificationError, "unresolved open dependency"):
            self.verify(candidate)
        self.github.issues.pop(41)
        with self.assertRaisesRegex(PlaylistVerificationError, "missing or inaccessible"):
            self.verify(candidate)

    def test_rejects_linked_open_pull_request(self):
        self.github.pulls = [{
            "number": 501,
            "title": "Implement work",
            "body": "Fixes #42",
        }]
        with self.assertRaisesRegex(PlaylistVerificationError, "linked Pull Request"):
            self.verify()

    def test_rejects_linked_closed_pull_request_too(self):
        self.github.pulls = [{
            "number": 502,
            "title": "Previously attempted work",
            "body": "Related work item: #42",
            "state": "closed",
        }]
        with self.assertRaisesRegex(PlaylistVerificationError, "linked Pull Request"):
            self.verify()

    def test_rejects_dependency_reopened_during_verification(self):
        self.github.issues[42]["body"] += "\n## Dependencies\n- #41\n"
        self.github.reopen_dependency_after_first_read = True
        with self.assertRaisesRegex(PlaylistVerificationError, "Dependency changed during verification"):
            self.verify(queue_for(dependencies=[41]))

    def test_rejects_main_sha_change_during_verification(self):
        self.github.flip_main_after_first_read = True
        with self.assertRaisesRegex(PlaylistVerificationError, "main changed during verification"):
            self.verify()

    def test_rejects_client_fabricated_title_even_when_issue_exists(self):
        candidate = queue_for()
        candidate["ready_queue"][0]["title"] = "Fabricated title"
        with self.assertRaisesRegex(PlaylistVerificationError, "stale or fabricated"):
            self.verify(candidate)

    def test_github_api_failure_fails_closed(self):
        def unavailable(path):
            if path == "/git/ref/heads/main":
                return {"object": {"sha": MAIN}}
            raise PlaylistVerificationError("upstream unavailable", 503)
        with self.assertRaisesRegex(PlaylistVerificationError, "upstream unavailable"):
            verify_playlist_queue(queue_for(), MAIN, repository=REPOSITORY, fetch_json=unavailable)

    def test_interrupted_enqueue_rolls_back_and_recovers_after_reopen(self):
        verified = self.verify()
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "jobs.sqlite3")
            tasks = WorkerTaskStore(JobStore(path))
            with patch.object(WorkerTaskStore, "_event", side_effect=RuntimeError("simulated interruption")):
                with self.assertRaisesRegex(RuntimeError, "simulated interruption"):
                    tasks.enqueue(verified, repository=REPOSITORY, source_sha=MAIN)
            reopened = WorkerTaskStore(JobStore(path))
            self.assertEqual(reopened.list_recent(200), [])
            recovered = reopened.enqueue(verified, repository=REPOSITORY, source_sha=MAIN)
            self.assertEqual(len(recovered), 1)
            self.assertEqual(len(reopened.list_recent(200)), 1)

    def test_sequential_and_concurrent_play_reuse_one_durable_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            jobs = JobStore(str(Path(directory) / "jobs.sqlite3"))
            tasks = WorkerTaskStore(jobs)

            def play_once():
                fresh = self.verify()
                return tasks.enqueue(
                    fresh, repository=REPOSITORY, source_sha=MAIN
                )[0]["task_id"]

            first = [play_once() for _ in range(10)]
            with ThreadPoolExecutor(max_workers=10) as pool:
                concurrent = list(pool.map(lambda _: play_once(), range(10)))
            self.assertEqual(len(set(first + concurrent)), 1)
            self.assertEqual(len(tasks.list_recent(200)), 1)


if __name__ == "__main__":
    unittest.main()