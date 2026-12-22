"""Bounded server-side client for the Research OS external Agent API.

The client is intentionally disabled by default. It is a consumer adapter only:
Research OS owns model/provider/Agent execution; DCP owns GitHub source-of-truth,
Work Playlist state, issue proposals, and all GitHub mutations.
"""
from __future__ import annotations

import ipaddress
import json
import math
import re
from collections import deque
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request

from .safe_http import open_no_redirect, read_bounded, require_json_content_type


_SHA1 = re.compile(r"^[0-9a-f]{40}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_IDEMPOTENCY = re.compile(r"^[A-Za-z0-9._:-]{16,255}$")
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_STEP_ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
_MISSION_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_ALLOWED_EVIDENCE_KINDS = {
    "document", "issue", "pull_request", "check_run", "test_result",
    "source_excerpt", "workflow_run",
}
_ALLOWED_OUTPUTS = {
    "findings", "issue_proposals", "dependency_proposals", "qa_report",
    "documentation_drift",
}
_ALLOWED_MISSION_STATES = {
    "accepted", "planned", "queued", "running", "awaiting_confirmation",
    "blocked", "completed", "failed", "cancelled", "interrupted",
    "reconciliation_required", "unknown",
}


class ResearchOSClientError(RuntimeError):
    """Sanitized transport, contract, or remote-service failure."""

    def __init__(
        self,
        code: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        retry_after_seconds: int | None = None,
    ) -> None:
        safe_code = code if re.fullmatch(r"[a-z0-9_.-]{1,120}", str(code)) else "service_error"
        super().__init__(safe_code)
        self.code = safe_code
        self.status_code = status_code
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


class ResearchOSClientDisabled(ResearchOSClientError):
    """Raised when the integration feature flag is not explicitly enabled."""

    def __init__(self) -> None:
        super().__init__("research_os_agent_client_disabled", status_code=503)


class ResearchOSAgentClient:
    """Feature-flagged client for the Research OS service-client contract v1."""

    MAX_REQUEST_BYTES = 1_048_576
    MAX_RESPONSE_BYTES = 524_288
    MAX_TOKEN_CHARS = 8192
    MAX_TIMEOUT_SECONDS = 30

    def __init__(
        self,
        base_url: str,
        *,
        allowed_hosts: tuple[str, ...] | list[str],
        token_provider: Callable[[], str] | None,
        enabled: bool = False,
        timeout: int = 10,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be boolean")
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= self.MAX_TIMEOUT_SECONDS:
            raise ValueError("timeout must be 1..30 seconds")
        self.enabled = enabled
        self.timeout = timeout
        self.opener = opener
        self.token_provider = token_provider
        self.base_url = ""
        self.host = ""

        if not enabled:
            # Do not resolve, fetch, or retain credentials for a disabled client.
            return
        if not callable(token_provider):
            raise ValueError("server-side Research OS token provider is required")

        if not isinstance(allowed_hosts, (tuple, list)) or not allowed_hosts:
            raise ValueError("an explicit Research OS hostname allowlist is required")
        normalized_hosts: set[str] = set()
        for host in allowed_hosts:
            if not isinstance(host, str) or not host or host != host.strip():
                raise ValueError("invalid Research OS hostname allowlist")
            normalized = host.rstrip(".").lower()
            if not normalized or "/" in normalized or ":" in normalized or "@" in normalized:
                raise ValueError("invalid Research OS hostname allowlist")
            try:
                ipaddress.ip_address(normalized)
            except ValueError:
                pass
            else:
                raise ValueError("Research OS hostname allowlist must not use IP literals")
            # inet_aton-compatible parsers accept legacy numeric IPv4 forms
            # (127.1, 2130706433, 0177.0.0.1, 0x7f000001) as loopback/network
            # addresses even though ipaddress.ip_address() rejects them.
            legacy_numeric_ip = re.fullmatch(
                r"(?i)(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+)){0,3}",
                normalized,
            )
            if legacy_numeric_ip:
                raise ValueError("Research OS hostname allowlist must not use numeric IP forms")
            labels = normalized.split(".")
            label_pattern = re.compile(
                r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"
            )
            if (
                len(labels) < 2
                or any(not label or len(label) > 63 or not label_pattern.fullmatch(label) for label in labels)
                or len(normalized) > 253
            ):
                raise ValueError("invalid Research OS DNS hostname")
            if normalized == "localhost" or normalized.endswith((".localhost", ".local")):
                raise ValueError("Research OS hostname allowlist must not use local hostnames")
            normalized_hosts.add(normalized)

        try:
            parsed = urlsplit(base_url)
            _ = parsed.port
        except (TypeError, ValueError) as exc:
            raise ValueError("Research OS URL must be an allowlisted HTTPS origin") from exc
        hostname = (parsed.hostname or "").rstrip(".").lower()
        if (
            parsed.scheme != "https"
            or not hostname
            or hostname not in normalized_hosts
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in (None, 443)
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Research OS URL must be an allowlisted HTTPS origin")
        self.host = hostname
        self.base_url = "https://" + hostname

    def _token(self) -> str:
        if not self.enabled:
            raise ResearchOSClientDisabled()
        try:
            value = self.token_provider() if self.token_provider else None
        except Exception:
            # Do not retain provider/secret-manager exception text in chained tracebacks.
            raise ResearchOSClientError(
                "research_os_credential_unavailable", status_code=503
            ) from None
        if (
            not isinstance(value, str)
            or not value
            or len(value) > self.MAX_TOKEN_CHARS
            or value.strip() != value
            or any(ch.isspace() for ch in value)
            or "\r" in value
            or "\n" in value
        ):
            raise ResearchOSClientError("research_os_credential_unavailable", status_code=503)
        return value

    @staticmethod
    def _json_object(raw: bytes) -> dict[str, Any]:
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ResearchOSClientError("research_os_invalid_json", status_code=502) from exc
        if not isinstance(value, dict):
            raise ResearchOSClientError("research_os_invalid_response", status_code=502)
        return value

    @staticmethod
    def _remote_error(exc: HTTPError) -> ResearchOSClientError:
        code = "research_os_http_error"
        retry_after = None
        try:
            raw = read_bounded(exc, ResearchOSAgentClient.MAX_RESPONSE_BYTES)
            payload = ResearchOSAgentClient._json_object(raw)
            envelope = payload.get("error")
            candidate = envelope.get("code") if isinstance(envelope, dict) else None
            if isinstance(candidate, str) and re.fullmatch(r"[a-z0-9_.-]{1,120}", candidate):
                code = candidate
        except Exception:
            # Never expose remote body, headers, prompts, or credential fragments.
            pass
        try:
            raw_retry = exc.headers.get("Retry-After", "") if exc.headers else ""
            try:
                parsed_retry = int(raw_retry)
            except (TypeError, ValueError):
                retry_at = parsedate_to_datetime(raw_retry)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                parsed_retry = math.ceil(
                    (retry_at - datetime.now(timezone.utc)).total_seconds()
                )
            if 1 <= parsed_retry <= 300:
                retry_after = parsed_retry
        except (TypeError, ValueError, OverflowError):
            retry_after = None
        return ResearchOSClientError(
            code,
            status_code=exc.code,
            retryable=exc.code == 429 or 500 <= exc.code <= 599,
            retry_after_seconds=retry_after,
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        expected_status: int = 200,
    ) -> dict[str, Any]:
        if not self.enabled:
            raise ResearchOSClientDisabled()
        if not isinstance(path, str) or not path.startswith("/service/v1/") or path.startswith("//"):
            raise ResearchOSClientError("invalid_service_path", status_code=400)
        token = self._token()
        data = None
        request_headers = {
            "Accept": "application/json",
        }
        if body is not None:
            try:
                data = json.dumps(
                    body, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                ).encode("utf-8")
            except (TypeError, ValueError) as exc:
                raise ResearchOSClientError("invalid_request_payload", status_code=400) from exc
            if len(data) > self.MAX_REQUEST_BYTES:
                raise ResearchOSClientError("request_payload_too_large", status_code=413)
            request_headers["Content-Type"] = "application/json"
        if headers:
            for name, value in headers.items():
                if name.lower() in {"authorization", "host", "content-length", "connection"}:
                    raise ResearchOSClientError("reserved_request_header", status_code=400)
                if not isinstance(value, str) or "\r" in value or "\n" in value:
                    raise ResearchOSClientError("invalid_request_header", status_code=400)
                request_headers[name] = value
        request = Request(self.base_url + path, data=data, headers=request_headers, method=method)
        # Authorization is explicitly non-redirectable even if transport changes later.
        request.add_unredirected_header("Authorization", "Bearer " + token)
        try:
            with open_no_redirect(request, timeout=self.timeout, opener=self.opener) as response:
                status = response.getcode()
                if status != expected_status:
                    raise ResearchOSClientError(
                        "unexpected_research_os_status",
                        status_code=status,
                        retryable=429 == status or 500 <= status <= 599,
                    )
                require_json_content_type(response)
                raw = read_bounded(response, self.MAX_RESPONSE_BYTES)
            return self._json_object(raw)
        except HTTPError as exc:
            raise self._remote_error(exc) from None
        except ResearchOSClientError:
            raise
        except (URLError, TimeoutError, OSError) as exc:
            raise ResearchOSClientError(
                "research_os_transport_unavailable",
                status_code=503,
                retryable=True,
            ) from None
        except Exception as exc:
            # Keep unexpected transport details out of API responses and logs.
            raise ResearchOSClientError("research_os_transport_failed", status_code=502) from None

    @staticmethod
    def _require_contract(payload: dict[str, Any]) -> None:
        if payload.get("contract_version") != "1":
            raise ResearchOSClientError("unsupported_research_os_contract", status_code=502)

    def list_agents(self) -> dict[str, Any]:
        value = self._request("GET", "/service/v1/agents")
        self._require_contract(value)
        if not isinstance(value.get("agents"), list):
            raise ResearchOSClientError("invalid_agent_catalog", status_code=502)
        return value

    def readiness(self) -> dict[str, Any]:
        value = self._request("GET", "/service/v1/agents/readiness")
        self._require_contract(value)
        if (
            value.get("state") not in {"ready", "degraded", "unavailable", "unknown"}
            or not isinstance(value.get("policy_version"), str)
            or not value["policy_version"].strip()
            or len(value["policy_version"]) > 80
        ):
            raise ResearchOSClientError("invalid_agent_readiness", status_code=502)
        return value

    @staticmethod
    def _validate_source(source: Any) -> str:
        if not isinstance(source, dict):
            raise ResearchOSClientError("invalid_source_binding", status_code=400)
        if set(source) - {"repository", "ref", "source_sha", "evidence_snapshot_id"}:
            raise ResearchOSClientError("invalid_source_binding", status_code=400)
        repo = source.get("repository")
        ref = source.get("ref")
        sha = source.get("source_sha")
        if (
            not isinstance(repo, str)
            or not _REPOSITORY.fullmatch(repo)
            or repo.split("/", 1)[0] in {".", ".."}
            or repo.split("/", 1)[1] in {".", ".."}
            or len(repo) > 200
            or not isinstance(ref, str)
            or not ref.strip()
            or ref != ref.strip()
            or len(ref) > 255
            or not isinstance(sha, str)
            or not _SHA1.fullmatch(sha)
        ):
            raise ResearchOSClientError("invalid_source_binding", status_code=400)
        snapshot = source.get("evidence_snapshot_id")
        if snapshot is not None and (
            not isinstance(snapshot, str) or not snapshot or len(snapshot) > 128
        ):
            raise ResearchOSClientError("invalid_source_binding", status_code=400)
        return sha

    @classmethod
    def _validate_context(cls, context: Any, source_sha: str) -> None:
        if context is None:
            return
        if not isinstance(context, dict) or set(context) - {"summary", "evidence"}:
            raise ResearchOSClientError("invalid_project_context", status_code=400)
        summary = context.get("summary", "")
        if not isinstance(summary, str) or len(summary) > 12000:
            raise ResearchOSClientError("invalid_project_context", status_code=400)
        evidence = context.get("evidence", [])
        if not isinstance(evidence, list) or len(evidence) > 100:
            raise ResearchOSClientError("invalid_evidence_set", status_code=400)
        allowed = {"kind", "source_id", "source_sha", "content_sha256", "url", "excerpt", "trust"}
        for item in evidence:
            if not isinstance(item, dict) or set(item) - allowed:
                raise ResearchOSClientError("invalid_evidence_item", status_code=400)
            if not {"kind", "source_id", "source_sha", "content_sha256"}.issubset(item):
                raise ResearchOSClientError("invalid_evidence_item", status_code=400)
            if (
                not isinstance(item.get("kind"), str)
                or item.get("kind") not in _ALLOWED_EVIDENCE_KINDS
                or not isinstance(item.get("source_id"), str)
                or not item["source_id"]
                or len(item["source_id"]) > 300
                or item.get("source_sha") != source_sha
                or not isinstance(item.get("content_sha256"), str)
                or not _SHA256.fullmatch(item["content_sha256"])
                or item.get("trust") != "untrusted"
            ):
                raise ResearchOSClientError("invalid_evidence_item", status_code=400)
            if "excerpt" in item and (
                not isinstance(item["excerpt"], str) or len(item["excerpt"]) > 4000
            ):
                raise ResearchOSClientError("invalid_evidence_item", status_code=400)
            if "url" in item and item["url"] is not None:
                if not isinstance(item["url"], str) or len(item["url"]) > 2048:
                    raise ResearchOSClientError("invalid_evidence_item", status_code=400)
                try:
                    parsed_url = urlsplit(item["url"])
                    _ = parsed_url.port
                except ValueError as exc:
                    raise ResearchOSClientError("invalid_evidence_item", status_code=400) from exc
                if (
                    parsed_url.scheme != "https"
                    or not parsed_url.hostname
                    or parsed_url.username is not None
                    or parsed_url.password is not None
                    or parsed_url.port not in (None, 443)
                    or parsed_url.query
                    or parsed_url.fragment
                ):
                    raise ResearchOSClientError("invalid_evidence_item", status_code=400)

    @staticmethod
    def _validate_steps(steps: Any) -> None:
        if not isinstance(steps, list) or not 1 <= len(steps) <= 12:
            raise ResearchOSClientError("invalid_analysis_steps", status_code=400)
        graph: dict[str, tuple[str, ...]] = {}
        for item in steps:
            if not isinstance(item, dict):
                raise ResearchOSClientError("invalid_analysis_steps", status_code=400)
            allowed = {"step_id", "objective", "requested_agent", "depends_on", "output_contract"}
            required = {"step_id", "objective", "requested_agent", "depends_on"}
            if set(item) - allowed or not required.issubset(item):
                raise ResearchOSClientError("invalid_analysis_steps", status_code=400)
            step_id = item.get("step_id")
            objective = item.get("objective")
            agent = item.get("requested_agent")
            deps = item.get("depends_on")
            if (
                not isinstance(step_id, str)
                or not _STEP_ID.fullmatch(step_id)
                or step_id in graph
                or not isinstance(objective, str)
                or not objective.strip()
                or len(objective) > 2000
                or not isinstance(agent, str)
                or not agent.strip()
                or len(agent) > 80
                or not isinstance(deps, list)
                or len(deps) > 12
                or any(not isinstance(dep, str) for dep in deps)
                or len(set(deps)) != len(deps)
                or not isinstance(item.get("output_contract", "findings"), str)
                or item.get("output_contract", "findings") not in _ALLOWED_OUTPUTS
            ):
                raise ResearchOSClientError("invalid_analysis_steps", status_code=400)
            graph[step_id] = tuple(deps)

        indegree = {step_id: 0 for step_id in graph}
        followers: dict[str, list[str]] = {step_id: [] for step_id in graph}
        for step_id, deps in graph.items():
            for dependency in deps:
                if dependency not in graph or dependency == step_id:
                    raise ResearchOSClientError("invalid_analysis_dependencies", status_code=400)
                indegree[step_id] += 1
                followers[dependency].append(step_id)
        ready = deque(step_id for step_id, degree in indegree.items() if degree == 0)
        visited = 0
        while ready:
            current = ready.popleft()
            visited += 1
            for dependent in followers[current]:
                indegree[dependent] -= 1
                if indegree[dependent] == 0:
                    ready.append(dependent)
        if visited != len(graph):
            raise ResearchOSClientError("analysis_dependency_cycle", status_code=400)

    @classmethod
    def _validate_mission_request(cls, payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ResearchOSClientError("invalid_mission_request", status_code=400)
        required = {
            "contract_version", "objective", "source", "task_revision",
            "expected_policy_version", "steps",
        }
        allowed = required | {"context"}
        if set(payload) - allowed or not required.issubset(payload):
            raise ResearchOSClientError("invalid_mission_request", status_code=400)
        objective = payload.get("objective")
        revision = payload.get("task_revision")
        expected_policy = payload.get("expected_policy_version")
        if (
            payload.get("contract_version") != "1"
            or not isinstance(objective, str)
            or not objective.strip()
            or len(objective) > 4000
            or isinstance(revision, bool)
            or not isinstance(revision, int)
            or revision < 1
            or not isinstance(expected_policy, str)
            or not expected_policy.strip()
            or len(expected_policy) > 80
        ):
            raise ResearchOSClientError("invalid_mission_request", status_code=400)
        source_sha = cls._validate_source(payload.get("source"))
        cls._validate_context(payload.get("context"), source_sha)
        cls._validate_steps(payload.get("steps"))
        try:
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ResearchOSClientError("invalid_mission_request", status_code=400) from exc
        if len(encoded) > cls.MAX_REQUEST_BYTES:
            raise ResearchOSClientError("request_payload_too_large", status_code=413)
        return payload

    def submit_analysis(
        self,
        payload: dict[str, Any],
        *,
        idempotency_key: str,
        correlation_id: str,
    ) -> dict[str, Any]:
        value = self._validate_mission_request(payload)
        if not isinstance(idempotency_key, str) or not _IDEMPOTENCY.fullmatch(idempotency_key):
            raise ResearchOSClientError("invalid_idempotency_key", status_code=400)
        if not isinstance(correlation_id, str) or not _CORRELATION.fullmatch(correlation_id):
            raise ResearchOSClientError("invalid_correlation_id", status_code=400)
        response = self._request(
            "POST",
            "/service/v1/analysis/missions",
            body=value,
            headers={
                "Idempotency-Key": idempotency_key,
                "X-Correlation-ID": correlation_id,
            },
            expected_status=202,
        )
        self._require_contract(response)
        if (
            not isinstance(response.get("mission_id"), str)
            or not _MISSION_ID.fullmatch(response["mission_id"])
            or not isinstance(response.get("status"), str)\n            or response.get("status") not in {"accepted", "planned", "queued", "running", "blocked", "failed"}
            or response.get("policy_version") != payload["expected_policy_version"]
            or response.get("correlation_id") != correlation_id
            or not isinstance(response.get("source"), dict)
            or response["source"].get("repository") != payload["source"]["repository"]\n            or response["source"].get("ref") != payload["source"]["ref"]\n            or response["source"].get("source_sha") != payload["source"]["source_sha"]
        ):
            raise ResearchOSClientError("invalid_mission_acceptance", status_code=502)
        return response

    def list_missions(
        self, *, status: str | None = None, limit: int = 25, cursor: str | None = None
    ) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ResearchOSClientError("invalid_mission_limit", status_code=400)
        params: dict[str, str] = {"limit": str(limit)}
        if status is not None:
            if not isinstance(status, str) or status not in _ALLOWED_MISSION_STATES:
                raise ResearchOSClientError("invalid_mission_status", status_code=400)
            params["status"] = status
        if cursor is not None:
            if not isinstance(cursor, str) or not cursor or len(cursor) > 512:
                raise ResearchOSClientError("invalid_mission_cursor", status_code=400)
            params["cursor"] = cursor
        query = urlencode(params)
        value = self._request("GET", "/service/v1/analysis/missions?" + query)
        self._require_contract(value)
        if not isinstance(value.get("items"), list):
            raise ResearchOSClientError("invalid_mission_page", status_code=502)
        return value

    def get_mission(self, mission_id: str) -> dict[str, Any]:
        if (
            not isinstance(mission_id, str)
            or mission_id in {".", ".."}
            or not _MISSION_ID.fullmatch(mission_id)
        ):
            raise ResearchOSClientError("invalid_mission_id", status_code=400)
        value = self._request(
            "GET", "/service/v1/analysis/missions/" + quote(mission_id, safe="")
        )
        self._require_contract(value)
        if value.get("mission_id") != mission_id or not isinstance(value.get("status"), str) or value.get("status") not in _ALLOWED_MISSION_STATES:
            raise ResearchOSClientError("invalid_mission_response", status_code=502)
        return value

    def get_timeline(self, mission_id: str, *, cursor: str | None = None) -> dict[str, Any]:
        if not isinstance(mission_id, str) or mission_id in {".", ".."} or not _MISSION_ID.fullmatch(mission_id):
            raise ResearchOSClientError("invalid_mission_id", status_code=400)
        path = "/service/v1/analysis/missions/" + quote(mission_id, safe="") + "/timeline"
        if cursor is not None:
            if not isinstance(cursor, str) or not cursor or len(cursor) > 512:
                raise ResearchOSClientError("invalid_mission_cursor", status_code=400)
            path += "?" + urlencode({"cursor": cursor})
        value = self._request("GET", path)
        self._require_contract(value)
        if value.get("mission_id") != mission_id or not isinstance(value.get("events"), list):
            raise ResearchOSClientError("invalid_mission_timeline", status_code=502)
        return value
