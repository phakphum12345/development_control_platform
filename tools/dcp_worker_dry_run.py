#!/usr/bin/env python3
"""Deterministic, read-only dry-run state planner for the DCP repository worker.

Consumes the existing #267 queue artifact. It does not create a second queue,
claim a real lease, call GitHub, execute repository content, or mutate a repo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

TERMINAL = {"BLOCKED", "FAILED", "CANCELLED", "VERIFIED"}
TRANSITIONS = {
    "DISCOVERED": {"ELIGIBLE", "BLOCKED", "CANCELLED"},
    "ELIGIBLE": {"CLAIMED", "BLOCKED", "CANCELLED"},
    "CLAIMED": {"PLANNING", "BLOCKED", "FAILED", "CANCELLED"},
    "PLANNING": {"PATCHING", "TESTING", "REVIEW_REQUIRED", "BLOCKED", "FAILED", "CANCELLED"},
    "PATCHING": {"TESTING", "BLOCKED", "FAILED", "CANCELLED"},
    "TESTING": {"REVIEW_REQUIRED", "BLOCKED", "FAILED", "CANCELLED"},
    "REVIEW_REQUIRED": {"APPROVED_TO_MERGE", "BLOCKED", "FAILED", "CANCELLED"},
    "APPROVED_TO_MERGE": {"MERGED", "BLOCKED", "FAILED", "CANCELLED"},
    "MERGED": {"VERIFIED", "FAILED"},
    "BLOCKED": set(),
    "FAILED": set(),
    "CANCELLED": set(),
    "VERIFIED": set(),
}
EXECUTION_BOUNDARY = {"PATCHING", "TESTING", "REVIEW_REQUIRED", "APPROVED_TO_MERGE", "MERGED", "VERIFIED"}


class PolicyError(ValueError):
    """Raised when a dry-run input violates the worker's fail-closed policy."""


def idempotency_key(*, repository: str, issue: int, revision: str,
                    source_sha: str, policy_version: str = "dcp-worker-dry-run-v1") -> str:
    fields = {
        "repository": repository.strip().lower(),
        "issue": int(issue),
        "revision": revision.strip(),
        "source_sha": source_sha.strip().lower(),
        "policy_version": policy_version,
    }
    if not fields["repository"] or not fields["revision"] or not fields["source_sha"]:
        raise PolicyError("repository, revision, and source_sha are required")
    canonical = json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def transition(current: str, target: str, *, expected_version: int,
               actual_version: int, dry_run: bool = True) -> dict[str, Any]:
    """Validate one version-fenced state transition without persisting it."""
    if current not in TRANSITIONS or target not in TRANSITIONS:
        raise PolicyError("unknown task state")
    if expected_version != actual_version:
        raise PolicyError("stale task version")
    if target not in TRANSITIONS[current]:
        raise PolicyError(f"invalid transition: {current} -> {target}")
    if dry_run and target in EXECUTION_BOUNDARY:
        raise PolicyError("execution boundary is disabled in dry-run mode")
    return {"from": current, "to": target, "version": actual_version + 1,
            "persisted": False, "dry_run": dry_run}


def plan_queue(queue: dict[str, Any], *, source_sha: str,
               repository: str) -> dict[str, Any]:
    """Create deterministic task proposals from the existing #267 queue."""
    if queue.get("mode") != "read-only-planning":
        raise PolicyError("input is not the approved read-only #267 queue format")
    policy = queue.get("policy") or {}
    if (policy.get("mutations_enabled") is not False\n            or policy.get("code_execution_enabled") is not False\n            or policy.get("merge_enabled") is not False):
        raise PolicyError("queue policy is not read-only; refusing input")
    ready = queue.get("ready_queue")
    if not isinstance(ready, list):
        raise PolicyError("ready_queue must be a list")
    tasks = []
    seen: set[int] = set()
    for item in ready:
        if not isinstance(item, dict) or not isinstance(item.get("number"), int):
            raise PolicyError("malformed queue item")
        number = item["number"]
        if number in seen:
            raise PolicyError(f"duplicate issue #{number}")
        seen.add(number)
        if not item.get("title") or not item.get("url"):
            raise PolicyError(f"issue #{number} is missing title or URL")
        key = idempotency_key(
            repository=repository, issue=number,
            revision=str(item.get("revision") or item.get("updated_at") or "queue-snapshot"),
            source_sha=source_sha,
        )
        tasks.append({
            "task_id": key[:24], "idempotency_key": key,
            "issue": number, "title": item["title"], "url": item["url"],
            "dependencies": sorted(set(item.get("dependencies") or [])),
            "state": "PLANNING", "version": 3,
            "transitions": [
                {"from": "DISCOVERED", "to": "ELIGIBLE", "version": 1},
                {"from": "ELIGIBLE", "to": "CLAIMED", "version": 2},
                {"from": "CLAIMED", "to": "PLANNING", "version": 3},
            ],
            "execution_enabled": False,
            "repository_mutations_enabled": False,
        })
    return {
        "schema_version": 1,
        "mode": "worker-dry-run",
        "repository": repository,
        "source_sha": source_sha,
        "policy_version": "dcp-worker-dry-run-v1",
        "summary": {"proposed": len(tasks), "execution_enabled": 0,
                    "repository_mutations": 0},
        "tasks": tasks,
        "limitations": [
            "No durable task store or real lease is acquired.",
            "No issue, branch, commit, pull request, or repository file is changed.",
            "No repository content, script, test, or workflow is executed.",
            "PATCHING and later states require a separate security and Owner approval gate.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", required=True, help="Existing #267 queue JSON")
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--output", default="dcp-worker-dry-run.json")
    args = parser.parse_args()
    try:
        queue = json.loads(Path(args.queue).read_text(encoding="utf-8"))
        result = plan_queue(queue, source_sha=args.source_sha, repository=args.repository)
        Path(args.output).write_text(json.dumps(result, indent=2) + "\\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, PolicyError) as exc:
        parser.exit(1, f"Dry-run failed closed: {type(exc).__name__}: {exc}\\n")
    print(f"DCP worker dry-run: {result['summary']['proposed']} task proposals; 0 executions; 0 repository mutations")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
