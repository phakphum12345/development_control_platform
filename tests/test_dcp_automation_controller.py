import unittest

from tools.dcp_automation_controller import (
    build_pr_inventory,
    build_queue,
    dependency_numbers,
)


def issue(number, labels=(), body="", title=None):
    return {
        "number": number,
        "title": title or f"Issue {number}",
        "html_url": f"https://github.com/example/repo/issues/{number}",
        "labels": [{"name": label} for label in labels],
        "body": body,
        "state": "open",
    }


def pull(number, head_sha, *, draft=False, mergeable=True):
    return {
        "number": number,
        "title": f"PR {number}",
        "html_url": f"https://github.com/example/repo/pull/{number}",
        "state": "open",
        "draft": draft,
        "mergeable": mergeable,
        "mergeable_state": "clean" if mergeable else "behind",
        "base": {"ref": "main", "sha": "a" * 40},
        "head": {"ref": f"feature/{number}", "sha": head_sha},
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
            "## Dependencies\n"
            "- Parent #230\n"
            "- #218 → #219 → #222\n"
            "## Safety\n"
            "- Do not block on #999 here\n"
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
        self.assertEqual(result["summary"]["open_pull_requests"], 0)
        self.assertFalse(result["policy"]["mutations_enabled"])
        self.assertFalse(result["policy"]["code_execution_enabled"])
        self.assertFalse(result["policy"]["merge_enabled"])

    def test_inventory_includes_all_open_issues_without_assigning_ready_label(self):
        result = build_queue([
            issue(1, [], "Depends on: #2"),
            issue(2, ["triage"]),
            {**issue(3), "state": "closed"},
        ])
        self.assertEqual([item["number"] for item in result["issue_inventory"]], [1, 2])
        self.assertEqual(result["issue_inventory"][0]["blocking_open_dependencies"], [2])
        self.assertEqual(result["summary"]["untriaged_open_issues"], 2)

    def test_pr_inventory_binds_checks_to_exact_head_sha(self):
        head = "b" * 40
        prs = [pull(12, head, draft=True)]
        runs = {
            head: [
                {
                    "id": 101,
                    "name": "Validate",
                    "status": "completed",
                    "conclusion": "success",
                    "head_sha": head,
                    "created_at": "2026-12-08T10:00:00Z",
                    "html_url": "https://github.com/example/repo/actions/runs/101",
                },
                {
                    "id": 102,
                    "name": "Recovery",
                    "status": "in_progress",
                    "conclusion": None,
                    "head_sha": head,
                    "created_at": "2026-12-08T10:01:00Z",
                    "html_url": "https://github.com/example/repo/actions/runs/102",
                },
            ]
        }
        inventory = build_pr_inventory(prs, runs)
        self.assertEqual(inventory[0]["head_sha"], head)
        self.assertEqual(inventory[0]["checks_state"], "pending")
        self.assertTrue(inventory[0]["draft"])
        self.assertEqual(len(inventory[0]["workflow_runs"]), 2)

    def test_unknown_and_skipped_checks_are_never_reported_as_success(self):
        head_unknown = "c" * 40
        head_skipped = "d" * 40
        inventory = build_pr_inventory(
            [pull(20, head_unknown), pull(21, head_skipped)],
            {
                head_skipped: [{
                    "id": 201,
                    "name": "Optional runner",
                    "status": "completed",
                    "conclusion": "skipped",
                    "head_sha": head_skipped,
                    "created_at": "2026-12-08T10:00:00Z",
                }]
            },
        )
        self.assertEqual(inventory[0]["checks_state"], "unknown")
        self.assertEqual(inventory[1]["checks_state"], "unknown")
        self.assertEqual(len(inventory[1]["missing_required_workflows"]), 4)

    def test_failed_workflow_is_reported_as_failed(self):
        head = "e" * 40
        inventory = build_pr_inventory(
            [pull(22, head)],
            {head: [{
                "id": 301,
                "name": "Validate",
                "status": "completed",
                "conclusion": "failure",
                "head_sha": head,
                "created_at": "2026-12-08T10:00:00Z",
            }]},
        )
        self.assertEqual(inventory[0]["checks_state"], "failed")

    def test_only_latest_run_per_workflow_is_retained(self):
        head = "f" * 40
        inventory = build_pr_inventory(
            [pull(23, head)],
            {head: [
                {
                    "id": 401, "name": "Validate Control Plane", "status": "completed",
                    "conclusion": "failure", "head_sha": head,
                    "created_at": "2026-12-08T09:00:00Z",
                },
                {
                    "id": 402, "name": "Validate Control Plane", "status": "completed",
                    "conclusion": "success", "head_sha": head,
                    "created_at": "2026-12-08T10:00:00Z",
                },
                {
                    "id": 403, "name": "Cross-platform Recovery Acceptance",
                    "status": "completed", "conclusion": "success",
                    "head_sha": head, "created_at": "2026-12-08T10:01:00Z",
                },
                {
                    "id": 404, "name": "Local-first Minimal Emulator",
                    "status": "completed", "conclusion": "success",
                    "head_sha": head, "created_at": "2026-12-08T10:02:00Z",
                },
                {
                    "id": 405, "name": "DCP CEEP Continuous Audit",
                    "status": "completed", "conclusion": "success",
                    "head_sha": head, "created_at": "2026-12-08T10:03:00Z",
                },
            ]},
        )
        self.assertEqual(len(inventory[0]["workflow_runs"]), 4)
        validate = next(run for run in inventory[0]["workflow_runs"] if run["name"] == "Validate Control Plane")
        self.assertEqual(validate["run_id"], 402)
        self.assertEqual(inventory[0]["checks_state"], "success")
        self.assertEqual(inventory[0]["missing_required_workflows"], [])


    def test_partial_success_does_not_report_required_workflows_green(self):
        head = "9" * 40
        inventory = build_pr_inventory(
            [pull(25, head)],
            {head: [{
                "id": 601,
                "name": "Validate Control Plane",
                "status": "completed",
                "conclusion": "success",
                "head_sha": head,
                "created_at": "2026-12-08T10:00:00Z",
            }]},
        )
        self.assertEqual(inventory[0]["checks_state"], "unknown")
        self.assertEqual(len(inventory[0]["missing_required_workflows"]), 3)

    def test_required_skipped_workflow_is_non_green(self):
        head = "8" * 40
        names = [
            "Validate Control Plane",
            "Cross-platform Recovery Acceptance",
            "Local-first Minimal Emulator",
            "DCP CEEP Continuous Audit",
        ]
        runs = []
        for index, name in enumerate(names):
            runs.append({
                "id": 700 + index,
                "name": name,
                "status": "completed",
                "conclusion": "skipped" if index == 3 else "success",
                "head_sha": head,
                "created_at": f"2026-12-08T10:0{index}:00Z",
            })
        inventory = build_pr_inventory([pull(26, head)], {head: runs})
        self.assertEqual(inventory[0]["checks_state"], "completed_non_green")
        self.assertEqual(inventory[0]["missing_required_workflows"], [])

    def test_pr_inventory_ignores_runs_with_missing_or_mismatched_head_sha(self):
        head = "1" * 40
        stale = "2" * 40
        inventory = build_pr_inventory(
            [pull(24, head)],
            {head: [
                {
                    "id": 501,
                    "name": "Validate",
                    "status": "completed",
                    "conclusion": "success",
                    "head_sha": stale,
                    "created_at": "2026-12-08T10:00:00Z",
                },
                {
                    "id": 502,
                    "name": "Recovery",
                    "status": "completed",
                    "conclusion": "success",
                    "created_at": "2026-12-08T10:01:00Z",
                },
            ]},
        )
        self.assertEqual(inventory[0]["checks_state"], "unknown")
        self.assertEqual(inventory[0]["workflow_runs"], [])


if __name__ == "__main__":
    unittest.main()
