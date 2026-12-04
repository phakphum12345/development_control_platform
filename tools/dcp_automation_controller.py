#!/usr/bin/env python3
"""Read-only DCP work-queue planner for GitHub Actions.

Only issues explicitly labeled dcp:automation-ready enter the executable
candidate queue. This tool never edits issues, branches, pull requests, or code.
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


def dependency_numbers(body: str) -> list[int]:
    text = body or ""
    found: set[int] = set()
    for match in DEPENDENCY_LINE.finditer(text):
        found.update(int(value) for value in ISSUE_REF.findall(match.group(1)))

    # Parse explicit dependency sections, but do not mistake the parent program
    # reference for a prerequisite of every child work package.
    section_pattern = re.compile(
        r"(?ims)^#{1,6}\\s*dependencies\\s*$([\\s\\S]*?)(?=^#{1,6}\\s|\\Z)"
    )
    for section in section_pattern.finditer(text):
        for line in section.group(1).splitlines():
            stripped = line.strip()
            if re.match(r"(?i)^[-*]\\s*parent\\b", stripped):
                continue
            if re.match(r"^[-*]\\s*(?:issue\\s+)?#\\d+", stripped):
                found.update(int(value) for value in ISSUE_REF.findall(stripped))
    return sorted(found)


def _request_json(url: str, token: str) -> Any:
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
        return json.loads(response.read().decode("utf-8"))


def fetch_issues(repo: str, token: str, api_base: str = "https://api.github.com") -> list[dict[str, Any]]:
    encoded_repo = urllib.parse.quote(repo, safe="/")
    url = f"{api_base}/repos/{encoded_repo}/issues?state=all&per_page=100"
    items: list[dict[str, Any]] = []
    while url:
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
            page = json.loads(response.read().decode("utf-8"))
            items.extend(page)
            link = response.headers.get("Link", "")
        next_url = None
        for part in link.split(","):
            if 'rel="next"' in part:
                next_url = part[part.find("<") + 1 : part.find(">")]
                break
        url = next_url
    return [item for item in items if "pull_request" not in item]


def build_queue(issues: list[dict[str, Any]]) -> dict[str, Any]:
    by_number = {int(item["number"]): item for item in issues}
    open_issues = [item for item in issues if item.get("state", "open") == "open"]
    candidates: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    untriaged = 0

    for issue in sorted(open_issues, key=lambda item: int(item["number"])):
        labels = {
            label.get("name", "") if isinstance(label, dict) else str(label)
            for label in issue.get("labels", [])
        }
        if READY_LABEL not in labels:
            untriaged += 1
            continue

        dependencies = dependency_numbers(issue.get("body") or "")
        unresolved = [
            number for number in dependencies
            if number in by_number and by_number[number].get("state", "open") == "open"
        ]
        missing = [number for number in dependencies if number not in by_number]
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

    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "read-only-planning",
        "policy": {
            "ready_label": READY_LABEL,
            "mutations_enabled": False,
            "code_execution_enabled": False,
            "merge_enabled": False,
        },
        "summary": {
            "open_issues": len(open_issues),
            "ready_candidates": len(candidates),
            "blocked_ready_issues": len(blocked),
            "untriaged_open_issues": untriaged,
        },
        "ready_queue": candidates,
        "blocked_queue": blocked,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"))
    parser.add_argument("--output", default="dcp-automation-queue.json")
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not args.repo or not token:
        print("GITHUB_REPOSITORY/--repo and GITHUB_TOKEN are required", file=sys.stderr)
        return 2
    try:
        queue = build_queue(fetch_issues(args.repo, token))
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
        print(f"Controller failed closed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    with open(args.output, "w", encoding="utf-8") as stream:
        json.dump(queue, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    summary = queue["summary"]
    print(
        "DCP read-only queue: "
        f"{summary['ready_candidates']} ready, "
        f"{summary['blocked_ready_issues']} blocked, "
        f"{summary['untriaged_open_issues']} untriaged"
    )
    github_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if github_summary:
        with open(github_summary, "a", encoding="utf-8") as stream:
            stream.write("## DCP Automation Controller (read-only)\n\n")
            stream.write(f"- Open issues: {summary['open_issues']}\n")
            stream.write(f"- Ready candidates: {summary['ready_candidates']}\n")
            stream.write(f"- Blocked ready issues: {summary['blocked_ready_issues']}\n")
            stream.write(f"- Untriaged issues: {summary['untriaged_open_issues']}\n")
            stream.write("- No repository mutations, code execution, or merges were performed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
