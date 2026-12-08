#!/usr/bin/env python3
"""Read-only DCP issue/PR/check inventory and dependency-aware work queue.

The scheduled controller observes the exact main revision, all issues, open
pull requests, and workflow runs associated with each PR head. It never edits
issues, branches, pull requests, labels, code, or merge state.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

DEPENDENCY_LINE = re.compile(
    r"(?im)^\s*(?:depends on|dependencies|blocked by)\s*:\s*(.+?)\s*$"
)
ISSUE_REF = re.compile(r"#(\d+)")
READY_LABEL = "dcp:automation-ready"
REQUIRED_WORKFLOWS = (
    "Validate Control Plane",
    "Cross-platform Recovery Acceptance",
    "Local-first Minimal Emulator",
    "DCP CEEP Continuous Audit",
)
FAILURE_CONCLUSIONS = {"failure", "cancelled", "timed_out", "action_required", "startup_failure"}


def dependency_numbers(body: str) -> list[int]:
    text = body or ""
    found: set[int] = set()
    for match in DEPENDENCY_LINE.finditer(text):
        found.update(int(value) for value in ISSUE_REF.findall(match.group(1)))

    # Parse explicit dependency sections, but do not mistake the parent program
    # reference for a prerequisite of every child work package.
    section_pattern = re.compile(
        r"(?ims)^#{1,6}\s*dependencies\s*$([\s\S]*?)(?=^#{1,6}\s|\Z)"
    )
    for section in section_pattern.finditer(text):
        for line in section.group(1).splitlines():
            stripped = line.strip()
            if re.match(r"(?i)^[-*]\s*parent\b", stripped):
                continue
            if re.match(r"^[-*]\s*(?:issue\s+)?#\d+", stripped):
                found.update(int(value) for value in ISSUE_REF.findall(stripped))
    return sorted(found)


def _request_page(url: str, token: str) -> tuple[Any, str]:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DCP-Automation-Controller",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8")), response.headers.get("Link", "")


def _next_page(link_header: str) -> str | None:
    for part in (link_header or "").split(","):
        if 'rel="next"' in part:
            return part[part.find("<") + 1 : part.find(">")]
    return None


def _fetch_all_pages(url: str, token: str, *, collection_key: str | None = None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    while url:
        payload, link_header = _request_page(url, token)
        page_items = payload.get(collection_key, []) if collection_key else payload
        if not isinstance(page_items, list):
            raise ValueError("GitHub API collection response is not a list")
        items.extend(page_items)
        url = _next_page(link_header) or ""
    return items


def fetch_issues(repo: str, token: str, api_base: str = "https://api.github.com") -> list[dict[str, Any]]:
    encoded_repo = urllib.parse.quote(repo, safe="/")
    url = f"{api_base}/repos/{encoded_repo}/issues?state=all&per_page=100"
    items = _fetch_all_pages(url, token)
    return [item for item in items if "pull_request" not in item]


def fetch_pull_requests(repo: str, token: str, api_base: str = "https://api.github.com") -> list[dict[str, Any]]:
    encoded_repo = urllib.parse.quote(repo, safe="/")
    url = f"{api_base}/repos/{encoded_repo}/pulls?state=open&per_page=100"
    return _fetch_all_pages(url, token)


def fetch_workflow_runs(
    repo: str, head_sha: str, token: str, api_base: str = "https://api.github.com"
) -> list[dict[str, Any]]:
    encoded_repo = urllib.parse.quote(repo, safe="/")
    encoded_sha = urllib.parse.quote(head_sha, safe="")
    url = (
        f"{api_base}/repos/{encoded_repo}/actions/runs"
        f"?head_sha={encoded_sha}&event=pull_request&per_page=100"
    )
    return _fetch_all_pages(url, token, collection_key="workflow_runs")


def _latest_runs(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for run in runs:
        name = str(run.get("name") or run.get("path") or run.get("id") or "unnamed")
        current = latest.get(name)
        if current is None or str(run.get("created_at", "")) > str(current.get("created_at", "")):
            latest[name] = run
    result = []
    for name, run in sorted(latest.items()):
        result.append({
            "name": name,
            "run_id": run.get("id"),
            "status": run.get("status", "unknown"),
            "conclusion": run.get("conclusion"),
            "event": run.get("event"),
            "head_sha": run.get("head_sha"),
            "url": run.get("html_url", ""),
            "created_at": run.get("created_at"),
        })
    return result


def build_pr_inventory(
    pull_requests: list[dict[str, Any]],
    workflow_runs_by_sha: dict[str, list[dict[str, Any]]] | None = None,
) -> list[dict[str, Any]]:
    workflow_runs_by_sha = workflow_runs_by_sha or {}
    inventory: list[dict[str, Any]] = []
    for pr in sorted(pull_requests, key=lambda item: int(item["number"])):
        head = pr.get("head") or {}
        base = pr.get("base") or {}
        head_sha = str(head.get("sha") or "")
        # Do not trust the lookup key alone: retain only run records that explicitly
        # identify this exact PR head. Missing/mismatched SHAs stay UNKNOWN.
        exact_head_runs = [
            run for run in workflow_runs_by_sha.get(head_sha, [])
            if str(run.get("head_sha") or "") == head_sha
        ]
        runs = _latest_runs(exact_head_runs)
        runs_by_name = {run["name"]: run for run in runs}
        missing_required = sorted(set(REQUIRED_WORKFLOWS) - set(runs_by_name))
        required_runs = [runs_by_name[name] for name in REQUIRED_WORKFLOWS if name in runs_by_name]
        if any(run["conclusion"] in FAILURE_CONCLUSIONS for run in runs):
            checks_state = "failed"
        elif any(run["status"] != "completed" for run in runs):
            checks_state = "pending"
        elif missing_required:
            # A partial set of successful workflows is not a green PR.
            checks_state = "unknown"
        elif all(run["conclusion"] == "success" for run in required_runs):
            checks_state = "success"
        else:
            # Skipped, neutral, or absent required workflows are never PASS.
            checks_state = "completed_non_green"
        inventory.append({
            "number": int(pr["number"]),
            "title": pr.get("title", ""),
            "url": pr.get("html_url", ""),
            "state": pr.get("state", "open"),
            "draft": bool(pr.get("draft", False)),
            "base_ref": base.get("ref", ""),
            "base_sha": base.get("sha", ""),
            "head_ref": head.get("ref", ""),
            "head_sha": head_sha,
            "mergeable": pr.get("mergeable"),
            "merge_state_status": pr.get("mergeable_state"),
            "checks_state": checks_state,
            "required_workflows": list(REQUIRED_WORKFLOWS),
            "missing_required_workflows": missing_required,
            "workflow_runs": runs,
        })
    return inventory


def build_queue(
    issues: list[dict[str, Any]],
    pull_requests: list[dict[str, Any]] | None = None,
    workflow_runs_by_sha: dict[str, list[dict[str, Any]]] | None = None,
    main_sha: str | None = None,
) -> dict[str, Any]:
    by_number = {int(item["number"]): item for item in issues}
    open_issues = [item for item in issues if item.get("state", "open") == "open"]
    candidates: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    inventory: list[dict[str, Any]] = []
    untriaged = 0

    for issue in sorted(open_issues, key=lambda item: int(item["number"])):
        labels = {
            label.get("name", "") if isinstance(label, dict) else str(label)
            for label in issue.get("labels", [])
        }
        dependencies = dependency_numbers(issue.get("body") or "")
        unresolved = [
            number for number in dependencies
            if number in by_number and by_number[number].get("state", "open") == "open"
        ]
        missing = [number for number in dependencies if number not in by_number]
        inventory.append({
            "number": int(issue["number"]),
            "title": issue.get("title", ""),
            "url": issue.get("html_url", ""),
            "labels": sorted(labels),
            "dependencies": dependencies,
            "blocking_open_dependencies": unresolved,
            "missing_dependencies": missing,
        })
        if READY_LABEL not in labels:
            untriaged += 1
            continue

        record = {
            "number": int(issue["number"]),
            "title": issue.get("title", ""),
            "url": issue.get("html_url", ""),
            "dependencies": dependencies,
            "labels": sorted(labels),
        }
        if unresolved or missing:
            record["blocking_open_dependencies"] = unresolved
            record["missing_dependencies"] = missing
            blocked.append(record)
        else:
            candidates.append(record)

    prs = build_pr_inventory(pull_requests or [], workflow_runs_by_sha)
    pr_states = [item["checks_state"] for item in prs]
    pr_summary = {
        "open_pull_requests": len(prs),
        "checks_success": pr_states.count("success"),
        "checks_failed": pr_states.count("failed"),
        "checks_pending": pr_states.count("pending"),
        "checks_unknown": pr_states.count("unknown"),
        "checks_completed_non_green": pr_states.count("completed_non_green"),
        "draft_pull_requests": sum(1 for item in prs if item["draft"]),
        "diverged_or_unmergeable_candidates": sum(
            1 for item in prs if item["mergeable"] is False
        ),
    }

    return {
        "schema_version": 2,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "main_sha": main_sha,
        "mode": "read-only-repository-monitor",
        "policy": {
            "ready_label": READY_LABEL,
            "mutations_enabled": False,
            "code_execution_enabled": False,
            "merge_enabled": False,
            "unknown_or_skipped_checks_are_pass": False,
        },
        "summary": {
            "open_issues": len(open_issues),
            "ready_candidates": len(candidates),
            "blocked_ready_issues": len(blocked),
            "untriaged_open_issues": untriaged,
            **pr_summary,
        },
        "issue_inventory": inventory,
        "ready_queue": candidates,
        "blocked_queue": blocked,
        "pull_request_inventory": prs,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"))
    parser.add_argument("--output", default="dcp-automation-queue.json")
    parser.add_argument("--main-sha", default=os.environ.get("GITHUB_SHA"))
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not args.repo or not token:
        print("GITHUB_REPOSITORY/--repo and GITHUB_TOKEN are required", file=sys.stderr)
        return 2
    try:
        issues = fetch_issues(args.repo, token)
        pull_requests = fetch_pull_requests(args.repo, token)
        workflow_runs_by_sha = {
            sha: fetch_workflow_runs(args.repo, sha, token)
            for sha in sorted({
                str((pr.get("head") or {}).get("sha") or "")
                for pr in pull_requests
                if (pr.get("head") or {}).get("sha")
            })
        }
        report = build_queue(issues, pull_requests, workflow_runs_by_sha, args.main_sha)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
        print(f"Controller failed closed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    with open(args.output, "w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    summary = report["summary"]
    print(
        "DCP read-only monitor: "
        f"{summary['open_issues']} open issues, "
        f"{summary['open_pull_requests']} open PRs; "
        f"{summary['checks_success']} green, {summary['checks_failed']} failed, "
        f"{summary['checks_pending']} pending, {summary['checks_unknown']} unknown; "
        f"{summary['ready_candidates']} ready candidates, "
        f"{summary['blocked_ready_issues']} blocked, "
        f"{summary['untriaged_open_issues']} untriaged"
    )
    github_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if github_summary:
        with open(github_summary, "a", encoding="utf-8") as stream:
            stream.write("## DCP Repository Monitor (read-only)\n\n")
            stream.write(f"- Main SHA: `{args.main_sha or 'unknown'}`\n")
            stream.write(f"- Open issues: {summary['open_issues']}\n")
            stream.write(f"- Open pull requests: {summary['open_pull_requests']}\n")
            stream.write(f"- PR workflow runs: {summary['checks_success']} all-success; ")
            stream.write(f"{summary['checks_failed']} failed; {summary['checks_pending']} pending; ")
            stream.write(f"{summary['checks_unknown']} unknown; ")
            stream.write(f"{summary['checks_completed_non_green']} completed non-green/with skipped checks\n")
            stream.write(f"- Ready candidates: {summary['ready_candidates']}\n")
            stream.write(f"- Blocked ready issues: {summary['blocked_ready_issues']}\n")
            stream.write(f"- Untriaged open issues: {summary['untriaged_open_issues']}\n")
            stream.write("- Skipped, unknown, or missing checks are never reported as PASS.\n")
            stream.write("- No repository mutations, code execution, or merges were performed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
