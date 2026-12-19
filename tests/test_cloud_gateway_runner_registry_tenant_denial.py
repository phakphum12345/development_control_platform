"""Tenant membership is not platform authority to enumerate Runners."""

import hashlib
import hmac
import json
import secrets
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from tools.cloud_gateway.policy import GatewaySettings
from tools.cloud_gateway.server import make_handler
from tools.cloud_gateway.service import GatewayService
from tools.cloud_gateway.store import RunnerStore


class RecordingAuditStore:
    def __init__(self):
        self.events = []
        self.fail_writes = False

    def append_decision(self, **event):
        if self.fail_writes:
            raise RuntimeError("simulated authorization audit outage")
        self.events.append(dict(event))
        return dict(event)


class TestEdgeSessionStore:
    def __init__(self, session):
        self.session = dict(session)

    def get_session(self, session_id, issuer, audience, subject, now):
        if (
            session_id != self.session["session_id"]
            or issuer != self.session["issuer"]
            or audience != self.session["audience"]
            or subject != self.session["subject"]
            or now >= self.session["expires_at"]
        ):
            return None
        return dict(self.session)


class SpyRunnerRegistry:
    def __init__(self):
        self.calls = 0

    def list_workers(self):
        self.calls += 1
        raise AssertionError("tenant must not enumerate the platform Runner registry")


class RunnerRegistryTenantReadDenialHTTPTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"
    SUBJECT = "tenant-admin@example.test"
    PRINCIPAL_ID = "11111111-1111-4111-8111-111111111111"
    TENANT_ID = "22222222-2222-4222-8222-222222222222"
    MEMBERSHIP_ID = "33333333-3333-4333-8333-333333333333"
    SESSION_ID = "runner-registry-tenant-session"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = self.temp.name
        self.secret = "runner-registry-tenant-denial-secret-" + ("x" * 32)
        self.audit = RecordingAuditStore()
        self.registry = SpyRunnerRegistry()
        session = {
            "session_id": self.SESSION_ID,
            "issuer": self.ISSUER,
            "audience": self.AUDIENCE,
            "subject": self.SUBJECT,
            "principal_id": self.PRINCIPAL_ID,
            "tenant_id": self.TENANT_ID,
            "membership_id": self.MEMBERSHIP_ID,
            "platform_role": "member",
            "tenant_role": "tenant_admin",
            "expires_at": int(time.time()) + 3600,
        }
        service = GatewayService(
            GatewaySettings(),
            RunnerStore(str(root) + "/gateway.sqlite3"),
            object(),
        )
        service.edge_session_store = TestEdgeSessionStore(session)
        service.authorization_audit_store = self.audit
        service.runner_registry = self.registry
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(
                service,
                token="unused-server-token",
                proxy_secret=self.secret,
                public_origin="https://dcp.example.test",
                identity_mode="oidc",
                expected_issuer=self.ISSUER,
                expected_audience=self.AUDIENCE,
            ),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:" + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def headers(self, method, path):
        timestamp = str(int(time.time()))
        nonce = secrets.token_urlsafe(24)
        canonical = "\n".join((
            "2",
            self.ISSUER,
            self.AUDIENCE,
            method,
            urlparse(path).path,
            self.SUBJECT,
            "member",
            self.SESSION_ID,
            timestamp,
            nonce,
        )).encode("utf-8")
        signature = hmac.new(
            self.secret.encode("utf-8"), canonical, hashlib.sha256
        ).hexdigest()
        return {
            "X-DCP-Identity-Version": "2",
            "X-DCP-Issuer": self.ISSUER,
            "X-DCP-Audience": self.AUDIENCE,
            "X-DCP-User": self.SUBJECT,
            "X-DCP-Role": "member",
            "X-DCP-Session": self.SESSION_ID,
            "X-DCP-Auth-Timestamp": timestamp,
            "X-DCP-Auth-Nonce": nonce,
            "X-DCP-Auth-Signature": signature,
        }

    def request(self):
        request = Request(
            self.base + "/api/runners",
            method="GET",
            headers=self.headers("GET", "/api/runners"),
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read())
            finally:
                exc.close()

    def test_tenant_admin_is_denied_before_runner_registry_read(self):
        status, body = self.request()

        self.assertEqual(status, 403)
        self.assertEqual(body, {"error": "dashboard role required"})
        self.assertEqual(self.registry.calls, [])
        self.assertEqual(len(self.audit.events), 1)
        event = self.audit.events[0]
        self.assertEqual(event["actor_kind"], "principal")
        self.assertEqual(event["actor_principal_id"], self.PRINCIPAL_ID)
        self.assertEqual(event["issuer"], self.ISSUER)
        self.assertEqual(event["audience"], self.AUDIENCE)
        self.assertEqual(event["tenant_scope"], "tenant")
        self.assertEqual(event["tenant_id"], self.TENANT_ID)
        self.assertEqual(event["resource_kind"], "runner_registry")
        self.assertIsNone(event["resource_id"])
        self.assertEqual(event["action"], "runners.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "capability.denied")
        self.assertEqual(event["route_template"], "/api/runners")
        self.assertEqual(event["http_method"], "GET")
        self.assertEqual(event["details"]["capability"], "runners.read")
        self.assertEqual(event["details"]["membership_role"], "tenant_admin")
        self.assertEqual(event["details"]["http_status"], 403)
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_audit_outage_fails_closed_before_runner_registry_read(self):
        self.audit.fail_writes = True

        status, body = self.request()

        self.assertEqual(status, 503)
        self.assertEqual(body, {"error": "authorization audit unavailable"})
        self.assertEqual(self.audit.events, [])
        self.assertEqual(self.registry.calls, [])


if __name__ == "__main__":
    unittest.main()
