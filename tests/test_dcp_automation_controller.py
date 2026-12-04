import unittest

from tools.dcp_automation_controller import build_queue, dependency_numbers


def issue(number, labels=(), body="", title=None):
    return {
        "number": number,
        "title": title or f"Issue {number}",
        "html_url": f"https://github.com/example/repo/issues/{number}",
        "labels": [{"name": label} for label in labels],
        "body": body,
        "state": "open",
    }


class AutomationQueueTests(unittest.TestCase):
    def test_dependency_parser_only_reads_explicit_dependency_lines(self):
        self.assertEqual(
            dependency_numbers("Related: #7\nDepends on: #2, #3\nblocked by: #9"),
            [2, 3, 9],
        )

    def test_only_explicitly_ready_issue_without_open_dependencies_is_queued(self):
        issues = [
            issue(1, ["dcp:automation-ready"], "Depends on: #2"),
            issue(2, ["triage"]),
            issue(3, ["dcp:automation-ready"], "Depends on: #99"),
            issue(4, ["dcp:automation-ready"]),
        ]
        result = build_queue(issues)
        self.assertEqual([item["number"] for item in result["ready_queue"]], [4])
        self.assertEqual(
            [item["number"] for item in result["blocked_queue"]],
            [1, 3],
        )
        self.assertEqual(result["summary"]["untriaged_open_issues"], 1)

    def test_dependency_section_ignores_parent_but_reads_explicit_issue_bullets(self):
        body = (
            "## Dependencies\\n"
            "- Parent #230\\n"
            "- #218 → #219 → #222\\n"
            "## Safety\\n"
            "- Do not block on #999 here\\n"
        )
        self.assertEqual(dependency_numbers(body), [218, 219, 222])

    def test_closed_dependencies_are_satisfied_but_missing_dependencies_block(self):
        issues = [
            issue(10, ["dcp:automation-ready"], "Depends on: #11"),
            {**issue(11), "state": "closed"},
            issue(12, ["dcp:automation-ready"], "Depends on: #404"),
        ]
        result = build_queue(issues)
        self.assertEqual([item["number"] for item in result["ready_queue"]], [10])
        self.assertEqual([item["number"] for item in result["blocked_queue"]], [12])
        self.assertEqual(result["blocked_queue"][0]["missing_dependencies"], [404])

    def test_pull_request_objects_are_not_required_by_planner(self):
        result = build_queue([issue(5, ["dcp:automation-ready"])])
        self.assertEqual(result["summary"]["ready_candidates"], 1)
        self.assertFalse(result["policy"]["mutations_enabled"])
        self.assertFalse(result["policy"]["code_execution_enabled"])
        self.assertFalse(result["policy"]["merge_enabled"])


if __name__ == "__main__":
    unittest.main()
