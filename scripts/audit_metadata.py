"""Create and validate the exact-revision CEEP audit metadata artifact."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_FIELDS = {"event", "checkout_sha", "pr_head_sha", "pr_base_sha"}


def validate_audit_metadata(
    metadata: Any,
    *,
    expected_event: str | None = None,
    expected_checkout_sha: str | None = None,
    expected_pr_head_sha: str | None = None,
    expected_pr_base_sha: str | None = None,
) -> dict[str, str]:
    if not isinstance(metadata, dict) or set(metadata) != _FIELDS:
        raise ValueError("audit metadata must contain exactly the required fields")
    if not isinstance(metadata["event"], str) or not metadata["event"].strip():
        raise ValueError("event must be a non-empty string")
    if not isinstance(metadata["checkout_sha"], str) or not _SHA_RE.fullmatch(metadata["checkout_sha"]):
        raise ValueError("checkout_sha must be a full lowercase Git SHA")
    for field in ("pr_head_sha", "pr_base_sha"):
        value = metadata[field]
        if not isinstance(value, str) or (value and not _SHA_RE.fullmatch(value)):
            raise ValueError(f"{field} must be empty or a full lowercase Git SHA")
    if bool(metadata["pr_head_sha"]) != bool(metadata["pr_base_sha"]):
        raise ValueError("PR head and base SHAs must be supplied together")
    if metadata["event"] == "pull_request" and not metadata["pr_head_sha"]:
        raise ValueError("pull_request metadata requires both PR head and base SHAs")
    expected = {
        "event": expected_event,
        "checkout_sha": expected_checkout_sha,
        "pr_head_sha": expected_pr_head_sha,
        "pr_base_sha": expected_pr_base_sha,
    }
    for field, value in expected.items():
        if value is not None and metadata[field] != value:
            raise ValueError(f"{field} does not match the expected workflow value")
    return dict(metadata)


def write_audit_metadata(path: Path, metadata: dict[str, str]) -> Path:
    validated = validate_audit_metadata(metadata)
    path.parent.mkdir(parents=True, exist_ok=True)
    # A single escaped newline in Python source writes a real line terminator.
    path.write_text(json.dumps(validated, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_audit_metadata(
    path: Path,
    *,
    expected_event: str | None = None,
    expected_checkout_sha: str | None = None,
    expected_pr_head_sha: str | None = None,
    expected_pr_base_sha: str | None = None,
) -> dict[str, str]:
    try:
        metadata = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("audit metadata artifact is not valid UTF-8 JSON") from exc
    return validate_audit_metadata(
        metadata,
        expected_event=expected_event,
        expected_checkout_sha=expected_checkout_sha,
        expected_pr_head_sha=expected_pr_head_sha,
        expected_pr_base_sha=expected_pr_base_sha,
    )
