"""Server-side, fail-closed verification for Dashboard Work Playlist plans.

Only public metadata from the fixed DCP repository is read. Issue/PR text is
untrusted data and is parsed only for bounded dependency/reference metadata.
No repository writes, code execution, or worker dispatch are performed.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request


REPOSITORY = "phakphum12345/development_control_platform"
API = "https://api.github.com"
SHA_RE = re.compile(r"[0-9a-f]{40}")
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_CANDIDATES = 100
MAX_DEPENDENCIES = 100
MAX_OPEN_PR_PAGES = 10


class PlaylistVerificationError(RuntimeError):
    """A sanitized fail-closed verification error with an HTTP status."""

    def __init__(self, message: str, status_code: int = 409):
        super().__init__(message)
        self.status_code = status_code


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request_json(path: str):
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise PlaylistVerificationError("GitHub verification path is invalid", 503)
    if not (
        path == "/git/ref/heads/main"
        or re.fullmatch(r"/issues/[1-9][0-9]{0,8}", path)
        or re.fullmatch(r"/pulls\?state=all&per_page=100&page=[1-9][0-9]?", path)
    ):
        raise PlaylistVerificationError("GitHub verification resource is not allowed", 503)
    request = urllib.request.Request(
        API + "/repos/" + REPOSITORY + path,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DCP-Work-Playlist-Readiness/1.0",
        },
        method="GET",
    )
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=8) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise PlaylistVerificationError("GitHub verification response exceeded its size limit", 503)
            content_type = response.headers.get("Content-Type", "")
            if raw and "json" not in content_type.lower():
                raise PlaylistVerificationError("GitHub verification response was not JSON", 503)
    except urllib.error.HTTPError as exc:
        status = 409 if exc.code == 404 else 503
        raise PlaylistVerificationError(
            "GitHub verification source returned HTTP " + str(exc.code), status
        ) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise PlaylistVerificationError("GitHub verification source is unavailable", 503) from None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise PlaylistVerificationError("GitHub verification source returned invalid JSON", 503) from None


def _dependencies(body: str) -> list[int]:
    found = set()
    text = str(body or "")
    line = re.compile(r"^\s*(?:depends on|dependencies|blocked by)\s*:\s*(.+?)\s*$", re.I | re.M)
    for match in line.finditer(text):
        found.update(int(value) for value in re.findall(r"#([0-9]+)", match.group(1)))
    section = re.compile(
        r"^#{1,6}\s*dependencies\s*$([\s\S]*?)(?=^#{1,6}\s|$(?![\s\S]))",
        re.I | re.M,
    )
    for match in section.finditer(text):
        for row in match.group(1).splitlines():
            if re.match(r"^\s*[-*]\s*parent\b", row, re.I):
                continue
            if re.match(r"^\s*[-*]\s*(?:issue\s+)?#[0-9]+", row, re.I):
                found.update(int(value) for value in re.findall(r"#([0-9]+)", row))
    return sorted(found)


def _has_acceptance_criteria(body: str) -> bool:
    match = re.search(
        r"^#{1,6}\s*(?:acceptance(?: criteria)?|definition of done)\s*$([\s\S]*?)(?=^#{1,6}\s|$(?![\s\S]))",
        str(body or ""),
        re.I | re.M,
    )
    return bool(match and any(
        re.match(r"^\s*(?:[-*]|\d+\.)\s+\S", line)
        for line in match.group(1).splitlines()
    ))


def _labels(issue: dict) -> list[str]:
    labels = issue.get("labels")
    if not isinstance(labels, list):
        raise PlaylistVerificationError("GitHub Issue labels are malformed", 503)
    result = []
    for label in labels:
        name = label if isinstance(label, str) else label.get("name") if isinstance(label, dict) else None
        if not isinstance(name, str):
            raise PlaylistVerificationError("GitHub Issue label metadata is malformed", 503)
        result.append(name)
    return result


def _pull_requests(fetch_json) -> list[dict]:
    result = []
    for page in range(1, MAX_OPEN_PR_PAGES + 1):
        data = fetch_json("/pulls?state=all&per_page=100&page=" + str(page))
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise PlaylistVerificationError("GitHub open Pull Request inventory is malformed", 503)
        result.extend(data)
        if len(data) < 100:
            return result
    raise PlaylistVerificationError("GitHub open Pull Request inventory exceeded its page limit", 503)


def _linked_pull_requests(issue: dict, pulls: list[dict]) -> list[int]:
    number = int(issue["number"])
    issue_body = str(issue.get("body") or "")
    linked = []
    for pr in pulls:
        pr_number = pr.get("number")
        if isinstance(pr_number, bool) or not isinstance(pr_number, int) or pr_number < 1:
            raise PlaylistVerificationError("GitHub Pull Request metadata is malformed", 503)
        body = str(pr.get("body") or "")
        title = str(pr.get("title") or "")
        closes = re.search(
            r"\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#?" + str(number) + r"\b",
            body, re.I,
        )
        reference = re.search(
            r"\b(?:issue|work item|work package|related(?: work)?)\s*:?\s*#" + str(number) + r"\b",
            body, re.I,
        )
        wp = re.search(r"\bWP[- ]?" + str(number) + r"\b", title + "\n" + body, re.I)
        issue_pr = re.search(
            r"\b(?:PR|pull request)\s*#?" + str(pr_number) + r"\b", issue_body, re.I
        )
        if closes or reference or wp or issue_pr:
            linked.append(pr_number)
    return sorted(set(linked))


def verify_playlist_queue(
    queue: dict,
    source_sha: str,
    *,
    repository: str = REPOSITORY,
    fetch_json=None,
) -> dict:
    """Rebuild a queue from current GitHub truth; never trust browser readiness."""
    if repository != REPOSITORY:
        raise PlaylistVerificationError("Playlist repository is not authorized", 403)
    if not isinstance(source_sha, str) or not SHA_RE.fullmatch(source_sha):
        raise PlaylistVerificationError("A valid lowercase source SHA is required", 400)
    fetch = fetch_json or _request_json

    ref = fetch("/git/ref/heads/main")
    obj = ref.get("object") if isinstance(ref, dict) else None
    current_sha = obj.get("sha") if isinstance(obj, dict) else None
    if not isinstance(current_sha, str) or not SHA_RE.fullmatch(current_sha):
        raise PlaylistVerificationError("GitHub main reference is unavailable or malformed", 503)
    if current_sha != source_sha:
        raise PlaylistVerificationError("Playlist snapshot is stale; refresh GitHub data and retry", 409)

    if not isinstance(queue, dict) or set(queue) != {
        "schema_version", "mode", "policy", "summary", "ready_queue"
    }:
        raise PlaylistVerificationError("Planner queue contract is invalid", 400)
    if queue.get("schema_version") != 1 or queue.get("mode") != "read-only-planning":
        raise PlaylistVerificationError("Planner queue is not read-only schema version 1", 400)
    policy = queue.get("policy")
    if not isinstance(policy, dict) or set(policy) != {
        "ready_label", "mutations_enabled", "code_execution_enabled", "merge_enabled"
    } or policy != {
        "ready_label": "dcp:automation-ready",
        "mutations_enabled": False,
        "code_execution_enabled": False,
        "merge_enabled": False,
    }:
        raise PlaylistVerificationError("Planner policy is not explicitly read-only", 400)
    summary = queue.get("summary")
    ready = queue.get("ready_queue")
    if (not isinstance(summary, dict) or set(summary) != {"ready_candidates"}
            or not isinstance(ready, list) or len(ready) > MAX_CANDIDATES
            or isinstance(summary.get("ready_candidates"), bool)
            or summary.get("ready_candidates") != len(ready)):
        raise PlaylistVerificationError("Planner candidate summary is invalid", 400)

    pulls = _pull_requests(fetch)
    verified = []
    seen = set()
    issue_cache = {}
    for candidate in ready:
        if not isinstance(candidate, dict) or set(candidate) != {
            "number", "title", "url", "revision", "dependencies", "labels", "status",
            "hasAcceptanceCriteria", "openDependencies", "missingDependencies", "pullRequests",
        }:
            raise PlaylistVerificationError("Planner candidate contract is invalid", 400)
        number = candidate.get("number")
        if isinstance(number, bool) or not isinstance(number, int) or number < 1 or number in seen:
            raise PlaylistVerificationError("Planner contains an invalid or duplicate Issue", 400)
        seen.add(number)
        try:
            issue = fetch("/issues/" + str(number))
        except PlaylistVerificationError as exc:
            if exc.status_code == 409:
                raise PlaylistVerificationError("Planner references a missing or inaccessible Issue", 409) from None
            raise
        if not isinstance(issue, dict) or issue.get("number") != number or issue.get("pull_request"):
            raise PlaylistVerificationError("GitHub Issue identity does not match the planner candidate", 409)
        expected_url = "https://github.com/" + REPOSITORY + "/issues/" + str(number)
        if issue.get("html_url") != expected_url or issue.get("state") != "open":
            raise PlaylistVerificationError("GitHub Issue is not the expected open repository Issue", 409)
        title = issue.get("title")
        revision = issue.get("updated_at")
        body = issue.get("body") or ""
        if not isinstance(title, str) or not title.strip() or not isinstance(revision, str):
            raise PlaylistVerificationError("GitHub Issue metadata is incomplete", 503)
        labels = _labels(issue)
        if "dcp:automation-ready" not in labels:
            raise PlaylistVerificationError("GitHub Issue lacks the explicit automation-ready label", 409)
        if not _has_acceptance_criteria(body):
            raise PlaylistVerificationError("GitHub Issue acceptance criteria are incomplete", 409)
        dependencies = _dependencies(body)
        if len(dependencies) > MAX_DEPENDENCIES or number in dependencies:
            raise PlaylistVerificationError("GitHub Issue dependency graph is invalid", 409)
        for dependency in dependencies:
            if dependency not in issue_cache:
                try:
                    dependency_issue = fetch("/issues/" + str(dependency))
                except PlaylistVerificationError as exc:
                    if exc.status_code == 409:
                        raise PlaylistVerificationError(
                            "A declared dependency is missing or inaccessible", 409
                        ) from None
                    raise
                if (not isinstance(dependency_issue, dict)
                        or dependency_issue.get("number") != dependency
                        or dependency_issue.get("pull_request")):
                    raise PlaylistVerificationError("Dependency Issue identity is invalid", 409)
                issue_cache[dependency] = dependency_issue
            dependency_issue = issue_cache[dependency]
            if dependency_issue.get("state") != "closed":
                raise PlaylistVerificationError("Issue has an unresolved open dependency", 409)

        linked = _linked_pull_requests(issue, pulls)
        if linked:
            raise PlaylistVerificationError("Issue already has a linked Pull Request", 409)

        expected = {
            "title": title,
            "url": expected_url,
            "revision": revision,
            "dependencies": dependencies,
            "labels": labels,
            "status": "READY",
            "hasAcceptanceCriteria": True,
            "openDependencies": [],
            "missingDependencies": [],
            "pullRequests": [],
        }
        for key, value in expected.items():
            supplied = candidate.get(key)
            if key == "labels":
                if not isinstance(supplied, list) or sorted(set(supplied)) != sorted(set(value)):
                    raise PlaylistVerificationError("Planner Issue labels are stale; refresh and retry", 409)
            elif key == "dependencies":
                if not isinstance(supplied, list) or supplied != value:
                    raise PlaylistVerificationError("Planner dependencies are stale; refresh and retry", 409)
            elif supplied != value:
                raise PlaylistVerificationError("Planner Issue snapshot is stale or fabricated; refresh and retry", 409)

        verified.append({
            "number": number,
            "title": title,
            "url": expected_url,
            "revision": revision,
            "dependencies": dependencies,
            "labels": labels,
            "status": "READY",
            "hasAcceptanceCriteria": True,
            "openDependencies": [],
            "missingDependencies": [],
            "pullRequests": [],
        })

    # Recheck source and candidates after the PR inventory read to reduce
    # cross-request TOCTOU windows. GitHub and SQLite cannot share a transaction,
    # so every observed change fails closed before durable enqueue.
    final_ref = fetch("/git/ref/heads/main")
    final_obj = final_ref.get("object") if isinstance(final_ref, dict) else None
    final_sha = final_obj.get("sha") if isinstance(final_obj, dict) else None
    if final_sha != source_sha:
        raise PlaylistVerificationError("Repository main changed during verification; refresh and retry", 409)
    for item in verified:
        current = fetch("/issues/" + str(item["number"]))
        if (not isinstance(current, dict) or current.get("state") != "open"
                or current.get("updated_at") != item["revision"]
                or current.get("title") != item["title"]
                or "dcp:automation-ready" not in _labels(current)
                or not _has_acceptance_criteria(current.get("body") or "")
                or _dependencies(current.get("body") or "") != item["dependencies"]):
            raise PlaylistVerificationError("GitHub Issue changed during verification; refresh and retry", 409)
        for dependency in item["dependencies"]:
            current_dependency = fetch("/issues/" + str(dependency))
            if not isinstance(current_dependency, dict) or current_dependency.get("state") != "closed":
                raise PlaylistVerificationError("Dependency changed during verification; refresh and retry", 409)
    final_pulls = _pull_requests(fetch)
    for item in verified:
        current = fetch("/issues/" + str(item["number"]))
        if _linked_pull_requests(current, final_pulls):
            raise PlaylistVerificationError("Issue acquired a linked Pull Request during verification", 409)
    last_ref = fetch("/git/ref/heads/main")
    last_obj = last_ref.get("object") if isinstance(last_ref, dict) else None
    if not isinstance(last_obj, dict) or last_obj.get("sha") != source_sha:
        raise PlaylistVerificationError("Repository main changed during final verification; refresh and retry", 409)

    return {
        "schema_version": 1,
        "mode": "read-only-planning",
        "policy": {
            "ready_label": "dcp:automation-ready",
            "mutations_enabled": False,
            "code_execution_enabled": False,
            "merge_enabled": False,
        },
        "summary": {"ready_candidates": len(verified)},
        "ready_queue": verified,
    }
