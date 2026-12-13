"""Authenticated, control-plane-only client for the DCP local Runner Agent."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


_WORKER_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,100}$")
_ERROR_CODE = re.compile(r"^[A-Z0-9_]{1,64}$")


class _NoRedirect(HTTPRedirectHandler):
    """Never forward a Runner credential to a redirected origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RunnerGatewayError(RuntimeError):
    """Sanitized Gateway transport or contract error."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class RunnerAgentConfig:
    gateway_url: str
    worker_id: str
    token: str = field(repr=False)
    timeout_seconds: int = 20

    def __post_init__(self):
        parsed = urlparse(self.gateway_url)
        try:
            loopback_http = (
                parsed.scheme == "http"
                and parsed.hostname in ("127.0.0.1", "localhost", "::1")
            )
            secure_origin = parsed.scheme == "https" or loopback_http
            valid_origin = (
                secure_origin
                and bool(parsed.hostname)
                and parsed.username is None
                and parsed.password is None
                and parsed.path in ("", "/")
                and not parsed.params
                and not parsed.query
                and not parsed.fragment
                and (parsed.port is None or 1 <= parsed.port <= 65535)
            )
        except ValueError:
            valid_origin = False
        if not valid_origin:
            raise ValueError(
                "DCP_GATEWAY_URL must be an HTTPS origin (HTTP is allowed only on loopback)"
            )
        if not isinstance(self.worker_id, str) or not _WORKER_ID.fullmatch(self.worker_id):
            raise ValueError("DCP_RUNNER_WORKER_ID is invalid")
        if not isinstance(self.token, str) or len(self.token) < 32:
            raise ValueError("DCP_RUNNER_TOKEN must contain at least 32 characters")
        if (
            isinstance(self.timeout_seconds, bool)
            or not isinstance(self.timeout_seconds, int)
            or not 1 <= self.timeout_seconds <= 60
        ):
            raise ValueError("DCP_RUNNER_TIMEOUT_SECONDS must be between 1 and 60")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "RunnerAgentConfig":
        env = os.environ if environ is None else environ
        raw_timeout = env.get("DCP_RUNNER_TIMEOUT_SECONDS", "20")
        try:
            timeout = int(raw_timeout)
        except (TypeError, ValueError) as exc:
            raise ValueError("DCP_RUNNER_TIMEOUT_SECONDS must be an integer") from exc
        return cls(
            gateway_url=env.get("DCP_GATEWAY_URL", ""),
            worker_id=env.get("DCP_RUNNER_WORKER_ID", ""),
            token=env.get("DCP_RUNNER_TOKEN", ""),
            timeout_seconds=timeout,
        )


class GatewayClient:
    """Small standard-library HTTP client; never executes a claimed job."""

    def __init__(self, config: RunnerAgentConfig):
        self.config = config
        self.base_url = config.gateway_url.rstrip("/")
        self._lease_generations: dict[str, int] = {}

    def _request(self, method: str, path: str, payload=None, authenticated=True,
                 max_response_bytes: int = 32768):
        if (isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int)
                or not 1024 <= max_response_bytes <= 65536):
            raise ValueError("max_response_bytes must be between 1 KiB and 64 KiB")
        headers = {"Accept": "application/json"}
        data = None
        if payload is not None:
            data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if authenticated:
            headers["Authorization"] = "Bearer " + self.config.token
        request = Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with build_opener(_NoRedirect).open(
                request, timeout=self.config.timeout_seconds
            ) as response:
                raw = response.read(max_response_bytes + 1)
                if len(raw) > max_response_bytes:
                    raise RunnerGatewayError("Gateway response exceeded the configured size limit")
        except HTTPError as exc:
            raise RunnerGatewayError(
                "Gateway rejected the Runner Agent request", status_code=exc.code
            ) from None
        except URLError:
            raise RunnerGatewayError("Gateway connection failed") from None
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise RunnerGatewayError("Gateway returned an invalid JSON response") from None
        if not isinstance(result, dict):
            raise RunnerGatewayError("Gateway response must be a JSON object")
        return result

    def health(self) -> dict:
        """Read non-secret Gateway health metadata; this endpoint is intentionally public."""
        return self._request("GET", "/healthz", authenticated=False)

    def register(self, host_os: str, capabilities: list[str]) -> dict:
        """Register this credential-bound Runner and its self-reported capabilities."""
        if host_os not in ("linux", "windows", "macos"):
            raise ValueError("host_os must be linux, windows, or macos")
        if not isinstance(capabilities, list) or not capabilities:
            raise ValueError("capabilities must be a non-empty list")
        result = self._request(
            "POST", "/v1/runner/register",
            {"host_os": host_os, "capabilities": capabilities},
        )
        runner = result.get("runner")
        if not isinstance(runner, dict):
            raise RunnerGatewayError("Gateway returned an invalid Runner registration")
        return runner

    def enroll(self, host_os: str, capabilities: list[str]) -> dict:
        """Enroll this credential-bound Runner offline; it cannot claim jobs."""
        if host_os not in ("linux", "windows", "macos"):
            raise ValueError("host_os must be linux, windows, or macos")
        if not isinstance(capabilities, list) or not capabilities:
            raise ValueError("capabilities must be a non-empty list")
        result = self._request(
            "POST", "/v1/runner/enroll",
            {"host_os": host_os, "capabilities": capabilities},
        )
        runner = result.get("runner")
        if not isinstance(runner, dict):
            raise RunnerGatewayError("Gateway returned an invalid Runner enrollment")
        return runner

    def heartbeat_worker(self) -> dict:
        """Refresh Runner liveness without extending any Job lease."""
        result = self._request("POST", "/v1/runner/ping", {})
        runner = result.get("runner")
        if not isinstance(runner, dict):
            raise RunnerGatewayError("Gateway returned an invalid Runner heartbeat")
        return runner

    def claim(self, lease_seconds: int = 30) -> dict | None:
        self._validate_lease(lease_seconds)
        result = self._request(
            "POST", "/v1/runner/claim", {"lease_seconds": lease_seconds},
            max_response_bytes=40 * 1024,
        )
        job = result.get("job")
        if job is not None:
            if not isinstance(job, dict):
                raise RunnerGatewayError("Gateway returned an invalid claimed job")
            generation = job.get("lease_generation")
            if isinstance(generation, bool) or not isinstance(generation, int) or generation < 1:
                raise RunnerGatewayError("Gateway omitted the fenced lease generation")
            self._lease_generations[job["id"]] = generation
        return job

    def _lease_generation(self, job_id: str) -> int:
        generation = self._lease_generations.get(job_id)
        if isinstance(generation, bool) or not isinstance(generation, int) or generation < 1:
            raise RunnerGatewayError("No current fenced lease generation is available for this Job")
        return generation

    def heartbeat(self, job_id: str, lease_seconds: int = 30) -> dict:
        self._validate_job_id(job_id)
        self._validate_lease(lease_seconds)
        return self._request(
            "POST", f"/v1/runner/{job_id}/heartbeat",
            {"lease_seconds": lease_seconds, "lease_generation": self._lease_generation(job_id)},
        )

    def verify_terminal_grant(self, job_id: str, authorization_id: str) -> dict:
        """Ask the authenticated Gateway to verify a grant against this active Job lease."""
        self._validate_job_id(job_id)
        self._validate_job_id(authorization_id)
        result = self._request(
            "POST", f"/v1/runner/{job_id}/terminal-grant",
            {"authorization_id": authorization_id, "lease_generation": self._lease_generation(job_id)},
        )
        grant = result.get("grant")
        if not isinstance(grant, dict) or grant.get("authorized") is not True:
            raise RunnerGatewayError("Gateway did not authorize the Terminal grant")
        if grant.get("job_id") != job_id:
            raise RunnerGatewayError("Gateway grant is bound to a different Job")
        return grant

    def checkpoint(self, job_id: str, sequence: int, checkpoint: dict) -> dict:
        """Persist one monotonic, lease-bound resume checkpoint."""
        self._validate_job_id(job_id)
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            raise ValueError("sequence must be a positive integer")
        if not isinstance(checkpoint, dict):
            raise ValueError("checkpoint must be an object")
        payload = {"sequence": sequence, "checkpoint": checkpoint,
                   "lease_generation": self._lease_generation(job_id)}
        try:
            job = self._request(
                "POST", f"/v1/runner/{job_id}/checkpoint", payload,
                max_response_bytes=40 * 1024,
            )
        except RunnerGatewayError as exc:
            retryable = exc.status_code in (429, 500, 502, 503, 504)
            retryable = retryable or (
                exc.status_code is None and str(exc) == "Gateway connection failed"
            )
            if not retryable:
                raise
            # Same sequence + same canonical digest is idempotent at the Gateway.
            job = self._request(
                "POST", f"/v1/runner/{job_id}/checkpoint", payload,
                max_response_bytes=40 * 1024,
            )
        if job.get("checkpoint_seq") != sequence:
            raise RunnerGatewayError("Gateway returned an invalid checkpoint acknowledgement")
        return job

    def append_log(self, job_id: str, message: str, stream: str = "system") -> dict:
        self._validate_job_id(job_id)
        if stream not in ("stdout", "stderr", "system"):
            raise ValueError("stream must be stdout, stderr, or system")
        if not isinstance(message, str) or not message or len(message.encode("utf-8")) > 8192:
            raise ValueError("message must contain 1..8192 UTF-8 bytes")
        return self._request(
            "POST", f"/v1/runner/{job_id}/logs",
            {"message": message, "stream": stream,
             "lease_generation": self._lease_generation(job_id)},
        )

    def upload_artifact(self, job_id: str, file_path: str, name: str | None = None,
                        max_bytes: int = 100 * 1024 * 1024) -> dict:
        """Upload one bounded regular file over the authenticated Runner channel."""
        self._validate_job_id(job_id)
        from pathlib import Path
        import re
        path = Path(file_path)
        if path.is_symlink() or not path.is_file():
            raise ValueError("artifact path must be a regular file")
        artifact_name = path.name if name is None else name
        if not isinstance(artifact_name, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", artifact_name
        ):
            raise ValueError("invalid artifact filename")
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or not 1 <= max_bytes <= 1024 * 1024 * 1024:
            raise ValueError("max_bytes must be between 1 byte and 1 GiB")
        size = path.stat().st_size
        if not 1 <= size <= max_bytes:
            raise ValueError("artifact size is outside allowed bounds")
        with path.open("rb") as handle:
            data = handle.read(max_bytes + 1)
        if len(data) != size or len(data) > max_bytes:
            raise ValueError("artifact changed or exceeded its size limit")
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/octet-stream",
            "Content-Length": str(size),
            "X-DCP-Artifact-Name": artifact_name,
            "X-DCP-Lease-Generation": str(self._lease_generation(job_id)),
            "Authorization": "Bearer " + self.config.token,
        }
        request = Request(
            self.base_url + f"/v1/runner/{job_id}/artifacts",
            data=data, headers=headers, method="POST",
        )
        try:
            with build_opener(_NoRedirect).open(
                request, timeout=max(60, self.config.timeout_seconds)
            ) as response:
                raw = response.read(32769)
                if len(raw) > 32768:
                    raise RunnerGatewayError("Gateway response exceeded the 32 KiB limit")
        except HTTPError as exc:
            raise RunnerGatewayError(
                "Gateway rejected the artifact upload", status_code=exc.code
            ) from None
        except URLError:
            raise RunnerGatewayError("Gateway artifact upload failed") from None
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise RunnerGatewayError("Gateway returned an invalid artifact response") from None
        if not isinstance(result, dict) or not isinstance(result.get("artifact"), dict):
            raise RunnerGatewayError("Gateway returned an invalid artifact response")
        return result["artifact"]

    def workspace_cleanup_status(self, job_id: str) -> dict:
        """Read the authenticated Gateway's minimal cleanup attestation for this Runner."""
        self._validate_job_id(job_id)
        result = self._request(
            "GET", f"/v1/runner/{job_id}/workspace-cleanup-status"
        )
        if (
            result.get("job_id") != job_id
            or result.get("worker_id") != self.config.worker_id
            or result.get("target") != "terminal_script"
            or not isinstance(result.get("state"), str)
            or not isinstance(result.get("updated_at"), str)
            or not isinstance(result.get("cleanup_safe"), bool)
        ):
            raise RunnerGatewayError("Gateway returned an invalid workspace cleanup status")
        return result

    def finish(
        self, job_id: str, outcome: str, result: dict | None = None,
        error_code: str | None = None,
    ) -> dict:
        self._validate_job_id(job_id)
        if outcome not in ("succeeded", "failed", "cancelled"):
            raise ValueError("invalid terminal outcome")
        if result is not None and not isinstance(result, dict):
            raise ValueError("result must be an object")
        if error_code is not None and (
            not isinstance(error_code, str) or not _ERROR_CODE.fullmatch(error_code)
        ):
            raise ValueError("invalid error_code")
        payload = {"outcome": outcome, "lease_generation": self._lease_generation(job_id)}
        if result is not None:
            payload["result"] = result
        if error_code is not None:
            payload["error_code"] = error_code
        return self._request("POST", f"/v1/runner/{job_id}/finish", payload)

    @staticmethod
    def _validate_lease(lease_seconds: int):
        if (
            isinstance(lease_seconds, bool)
            or not isinstance(lease_seconds, int)
            or not 5 <= lease_seconds <= 300
        ):
            raise ValueError("lease_seconds must be an integer between 5 and 300")

    @staticmethod
    def _validate_job_id(job_id: str):
        if not isinstance(job_id, str) or not re.fullmatch(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",
            job_id,
        ):
            raise ValueError("invalid job UUID")
