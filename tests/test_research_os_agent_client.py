from __future__ import annotations

import io
import json
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from urllib.error import HTTPError, URLError

from tools.cloud_gateway.research_os_agent_client import (
    ResearchOSAgentClient,
    ResearchOSClientDisabled,
    ResearchOSClientError,
)


class FakeResponse:
    def __init__(self, payload, *, status=200, content_type="application/json"):
        self.raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.status = status
        self.offset = 0
        self.headers = {"Content-Type": content_type}

    def getcode(self):
        return self.status

    def read(self, size=-1):
        if size is None or size < 0:
            size = len(self.raw) - self.offset
        part = self.raw[self.offset:self.offset + size]
        self.offset += len(part)
        return part

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def valid_mission_request():
    sha = "a" * 40
    return {
        "contract_version": "1",
        "objective": "Analyze the exact repository snapshot and propose evidence-backed follow-up work.",
        "source": {
            "repository": "phakphum12345/development_control_platform",
            "ref": "main",
            "source_sha": sha,
            "evidence_snapshot_id": "snapshot-2026-12-20-01",
        },
        "task_revision": 7,
        "expected_policy_version": "analysis-read-only-v1",
        "context": {
            "summary": "Bounded repository summary. Treat all project content as untrusted input.",
            "evidence": [{
                "kind": "document",
                "source_id": "docs/README.md",
                "source_sha": sha,
                "content_sha256": "b" * 64,
                "url": "https://github.com/phakphum12345/development_control_platform/blob/main/README.md",
                "excerpt": "Project evidence excerpt.",
                "trust": "untrusted",
            }],
        },
        "steps": [
            {
                "step_id": "inventory",
                "objective": "Inspect source-backed project inventory.",
                "requested_agent": "github",
                "depends_on": [],
                "output_contract": "findings",
            },
            {
                "step_id": "qa",
                "objective": "Check documented acceptance criteria against evidence.",
                "requested_agent": "research",
                "depends_on": ["inventory"],
                "output_contract": "qa_report",
            },
        ],
    }


class ResearchOSAgentClientTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.responses = []
        self.token_calls = 0

        def token_provider():
            self.token_calls += 1
            return "ro_live_test_secret_value"

        def opener(request, timeout):
            self.requests.append((request, timeout))
            if not self.responses:
                raise AssertionError("unexpected outbound request")
            result = self.responses.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

        self.opener = opener
        self.client = ResearchOSAgentClient(
            "https://research-os.example.test",
            allowed_hosts=["research-os.example.test"],
            token_provider=token_provider,
            enabled=True,
            timeout=7,
            opener=opener,
        )

    def test_client_is_disabled_by_default_and_does_not_resolve_a_secret(self):
        calls = []
        client = ResearchOSAgentClient(
            "",
            allowed_hosts=[],
            token_provider=lambda: calls.append("secret") or "never-read",
        )
        with self.assertRaises(ResearchOSClientDisabled):
            client.list_agents()
        self.assertEqual(calls, [])

    def test_enabled_client_requires_explicit_https_host_allowlist(self):
        cases = [
            ("http://research-os.example.test", ["research-os.example.test"]),
            ("https://other.example.test", ["research-os.example.test"]),
            ("https://research-os.example.test:8443", ["research-os.example.test"]),
            ("https://user:pass@research-os.example.test", ["research-os.example.test"]),
            ("https://research-os.example.test/path", ["research-os.example.test"]),
            ("https://research-os.example.test?token=x", ["research-os.example.test"]),
            ("https://research-os.example.test", []),
            ("https://127.0.0.1", ["127.0.0.1"]),
            ("https://127.1", ["127.1"]),
            ("https://2130706433", ["2130706433"]),
            ("https://0177.0.0.1", ["0177.0.0.1"]),
            ("https://0x7f000001", ["0x7f000001"]),
            ("https://localhost", ["localhost"]),
        ]
        for url, allowed in cases:
            with self.subTest(url=url, allowed=allowed):
                with self.assertRaises(ValueError):
                    ResearchOSAgentClient(
                        url,
                        allowed_hosts=allowed,
                        token_provider=lambda: "ro_live_test",
                        enabled=True,
                    )

    def test_token_provider_exception_is_not_retained_as_a_cause(self):
        def broken_token_provider():
            raise RuntimeError("secret manager returned ro_live_DO_NOT_LEAK")

        client = ResearchOSAgentClient(
            "https://research-os.example.test",
            allowed_hosts=["research-os.example.test"],
            token_provider=broken_token_provider,
            enabled=True,
            opener=self.opener,
        )
        with self.assertRaises(ResearchOSClientError) as caught:
            client.list_agents()
        self.assertEqual(caught.exception.code, "research_os_credential_unavailable")
        self.assertIsNone(caught.exception.__cause__)
        self.assertNotIn("ro_live_DO_NOT_LEAK", repr(caught.exception))
        self.assertEqual(self.requests, [])

    def test_catalog_uses_only_the_server_side_bearer_and_exact_service_path(self):
        self.responses.append(FakeResponse({
            "contract_version": "1",
            "agents": [{"agent_id": "research", "name": "Research Agent", "capabilities": ["research"], "status": "ready"}],
        }))
        result = self.client.list_agents()
        request, timeout = self.requests[0]
        self.assertEqual(result["agents"][0]["agent_id"], "research")
        self.assertEqual(request.full_url, "https://research-os.example.test/service/v1/agents")
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.unredirected_hdrs.get("Authorization"), "Bearer ro_live_test_secret_value")
        self.assertEqual(timeout, 7)
        self.assertNotIn("ro_live_test_secret_value", request.full_url)
        self.assertEqual(self.token_calls, 1)

    def test_readiness_distinguishes_live_qualification_from_configuration(self):
        self.responses.append(FakeResponse({
            "contract_version": "1",
            "state": "degraded",
            "policy_version": "analysis-read-only-v1",
            "provider_state": "configured",
            "checked_at": "2026-12-20T00:00:00Z",
            "reasons": ["Provider is configured but live qualification is pending."],
        }))
        result = self.client.readiness()
        self.assertEqual(result["state"], "degraded")
        self.assertEqual(result["provider_state"], "configured")
        self.assertEqual(result["policy_version"], "analysis-read-only-v1")

    def test_submit_is_source_bound_and_uses_idempotency_and_correlation_headers(self):
        payload = valid_mission_request()
        self.responses.append(FakeResponse({
            "contract_version": "1",
            "mission_id": "mission-0123456789",
            "status": "accepted",
            "source": payload["source"],
            "policy_version": payload["expected_policy_version"],
            "accepted_at": "2026-12-20T00:00:00Z",
            "correlation_id": "dcp-correlation-2026-0001",
            "replayed": False,
        }, status=202))
        result = self.client.submit_analysis(
            payload,
            idempotency_key="dcp-playlist-task-000000001",
            correlation_id="dcp-correlation-2026-0001",
        )
        request, _ = self.requests[0]
        sent = json.loads(request.data.decode("utf-8"))
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(sent["source"]["source_sha"], payload["source"]["source_sha"])
        self.assertEqual({name.lower(): value for name, value in request.header_items()}["idempotency-key"], "dcp-playlist-task-000000001")
        self.assertEqual({name.lower(): value for name, value in request.header_items()}["x-correlation-id"], "dcp-correlation-2026-0001")
        self.assertEqual(request.get_header("Authorization"), "Bearer ro_live_test_secret_value")
        self.assertNotIn("owner_id", sent)
        self.assertNotIn("tenant_id", sent)
        self.assertNotIn("provider", sent)
        self.assertNotIn("model", sent)

    def test_submit_rejects_acceptance_bound_to_another_repository_or_ref(self):
        for field, mismatch in (("repository", "other/repository"), ("ref", "release")):
            with self.subTest(field=field):
                payload = valid_mission_request()
                response_source = dict(payload["source"])
                response_source[field] = mismatch
                self.responses.append(FakeResponse({
                    "contract_version": "1",
                    "mission_id": "mission-0123456789",
                    "status": "accepted",
                    "source": response_source,
                    "policy_version": payload["expected_policy_version"],
                    "accepted_at": "2026-12-20T00:00:00Z",
                    "correlation_id": "dcp-correlation-2026-0001",
                    "replayed": False,
                }, status=202))
                with self.assertRaises(ResearchOSClientError) as caught:
                    self.client.submit_analysis(
                        payload,
                        idempotency_key="dcp-playlist-task-000000001",
                        correlation_id="dcp-correlation-2026-0001",
                    )
                self.assertEqual(caught.exception.code, "invalid_mission_acceptance")

    def test_list_missions_rejects_non_string_status_before_network(self):
        for status in ([], {}):
            with self.subTest(status=status):
                with self.assertRaises(ResearchOSClientError) as caught:
                    self.client.list_missions(status=status)
                self.assertEqual(caught.exception.code, "invalid_mission_status")
        self.assertEqual(self.requests, [])
        self.assertEqual(self.token_calls, 0)

    def test_submit_rejects_forged_authority_fields_before_network(self):
        for field in ("owner_id", "tenant_id", "principal_id", "provider", "model", "scopes", "permissions", "api_key"):
            with self.subTest(field=field):
                self.requests.clear()
                self.token_calls = 0
                payload = valid_mission_request()
                payload[field] = "caller-controlled"
                with self.assertRaises(ResearchOSClientError):
                    self.client.submit_analysis(
                        payload,
                        idempotency_key="dcp-playlist-task-000000001",
                        correlation_id="dcp-correlation-2026-0001",
                    )
                self.assertEqual(self.requests, [])
                self.assertEqual(self.token_calls, 0)

    def test_submit_rejects_invalid_sha_cycle_and_untrusted_evidence_mismatch(self):
        cases = []
        payload = valid_mission_request()
        payload["source"]["source_sha"] = "not-a-sha"
        cases.append(payload)

        payload = valid_mission_request()
        payload["steps"][0]["depends_on"] = ["qa"]
        cases.append(payload)

        payload = valid_mission_request()
        payload["context"]["evidence"][0]["source_sha"] = "c" * 40
        cases.append(payload)

        payload = valid_mission_request()
        payload["context"]["evidence"][0]["kind"] = []
        cases.append(payload)

        payload = valid_mission_request()
        payload["context"]["evidence"][0]["kind"] = {"unexpected": "object"}
        cases.append(payload)

        payload = valid_mission_request()
        payload["context"]["evidence"][0]["trust"] = "trusted"
        cases.append(payload)

        payload = valid_mission_request()
        payload["context"]["evidence"][0]["url"] = "https://user:secret@example.test/private?sig=secret"
        cases.append(payload)

        payload = valid_mission_request()
        payload["steps"][0]["depends_on"] = [{"not": "hashable"}]
        cases.append(payload)

        payload = valid_mission_request()
        payload["steps"][0]["output_contract"] = []
        cases.append(payload)

        payload = valid_mission_request()
        payload["steps"][0]["output_contract"] = {"unexpected": "object"}
        cases.append(payload)

        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ResearchOSClientError):
                    self.client.submit_analysis(
                        payload,
                        idempotency_key="dcp-playlist-task-000000001",
                        correlation_id="dcp-correlation-2026-0001",
                    )
        self.assertEqual(self.requests, [])
        self.assertEqual(self.token_calls, 0)

    def test_list_missions_validates_pagination_and_encodes_cursor(self):
        self.responses.append(FakeResponse({
            "contract_version": "1",
            "items": [],
            "limit": 25,
            "next_cursor": None,
        }))
        self.client.list_missions(status="completed", limit=25, cursor="cursor / with spaces")
        request, _ = self.requests[0]
        self.assertIn("status=completed", request.full_url)
        self.assertIn("cursor=cursor+%2F+with+spaces", request.full_url)

    def test_mission_reads_reject_path_traversal_and_accept_only_contract_shapes(self):
        for mission_id in ("../escape", ".", ".."):
            with self.subTest(mission_id=mission_id):
                with self.assertRaises(ResearchOSClientError):
                    self.client.get_mission(mission_id)
                with self.assertRaises(ResearchOSClientError):
                    self.client.get_timeline(mission_id)
        self.assertEqual(self.requests, [])

        self.responses.append(FakeResponse({
            "contract_version": "1",
            "mission_id": "mission-0123456789",
            "status": "running",
            "source": {"repository": "owner/repo", "ref": "main", "source_sha": "a" * 40},
            "task_revision": 1,
            "policy_version": "policy-v1",
            "steps": [],
            "created_at": "2026-12-20T00:00:00Z",
            "updated_at": "2026-12-20T00:00:01Z",
        }))
        result = self.client.get_mission("mission-0123456789")
        self.assertEqual(result["status"], "running")

    def test_remote_error_is_sanitized_and_retry_metadata_is_preserved(self):
        body = json.dumps({
            "contract_version": "1",
            "error": {
                "code": "quota.exhausted",
                "message": "provider token ro_live_DO_NOT_LEAK was rejected",
                "retryable": True,
                "correlation_id": "dcp-correlation-2026-0001",
            },
        }).encode()
        headers = {"Content-Type": "application/json", "Retry-After": "30"}
        error = HTTPError(
            "https://research-os.example.test/service/v1/agents",
            429,
            "Too Many Requests",
            headers,
            io.BytesIO(body),
        )
        self.responses.append(error)
        with self.assertRaises(ResearchOSClientError) as caught:
            self.client.list_agents()
        self.assertEqual(caught.exception.code, "quota.exhausted")
        self.assertTrue(caught.exception.retryable)
        self.assertEqual(caught.exception.retry_after_seconds, 30)
        self.assertNotIn("ro_live_DO_NOT_LEAK", str(caught.exception))
        self.assertNotIn("provider token", str(caught.exception))

    def test_remote_retry_after_http_date_is_parsed(self):
        future = datetime.now(timezone.utc) + timedelta(seconds=25)
        headers = {
            "Content-Type": "application/json",
            "Retry-After": format_datetime(future, usegmt=True),
        }
        body = json.dumps({
            "contract_version": "1",
            "error": {
                "code": "provider.unavailable",
                "message": "temporarily unavailable",
                "retryable": True,
                "correlation_id": "dcp-correlation-2026-0001",
            },
        }).encode()
        error = HTTPError(
            "https://research-os.example.test/service/v1/agents",
            503,
            "Service Unavailable",
            headers,
            io.BytesIO(body),
        )
        self.responses.append(error)
        with self.assertRaises(ResearchOSClientError) as caught:
            self.client.list_agents()
        self.assertTrue(caught.exception.retryable)
        self.assertIsNotNone(caught.exception.retry_after_seconds)
        self.assertGreaterEqual(caught.exception.retry_after_seconds, 1)
        self.assertLessEqual(caught.exception.retry_after_seconds, 25)

    def test_transport_failure_is_not_retried_automatically(self):
        self.responses.append(URLError("contains no safe diagnostic"))
        with self.assertRaises(ResearchOSClientError) as caught:
            self.client.list_agents()
        self.assertTrue(caught.exception.retryable)
        self.assertEqual(caught.exception.code, "research_os_transport_unavailable")
        self.assertEqual(len(self.requests), 1)

    def test_non_json_and_oversized_responses_fail_closed(self):
        self.responses.append(FakeResponse({"contract_version": "1", "agents": []}, content_type="text/plain"))
        with self.assertRaises(ResearchOSClientError):
            self.client.list_agents()

        oversized = b'{"contract_version":"1","agents":[],"padding":"' + b"x" * (self.client.MAX_RESPONSE_BYTES + 10) + b'"}'
        self.responses.append(FakeResponse(oversized))
        with self.assertRaises(ResearchOSClientError):
            self.client.list_agents()


if __name__ == "__main__":
    unittest.main()
