"""Tenant membership is not platform authority for Terminal Template reads."""

import hashlib
import hmac
import json
import secrets
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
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


class SpyTerminalTemplateStore:
    """Detect whether a denied tenant request reaches host-local template data."""

    def __init__(self):
        self.calls = []

    def list_imported(self):
        self.calls.append("list_imported")
        raise AssertionError("tenant must not read host-local imported templates")

    def events(self, template_id):
        self.calls.append(("events", template_id))
        raise AssertionError("tenant must not read host-local template events")


class TerminalTemplateTenantDenialHTTPTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"
    SUBJECT = "tenant-admin@example.test"
    PRINCIPAL_ID = "11111111-1111-4111-8111-111111111111"
    TENANT_ID = "22222222-2222-4222-8222-222222222222"
    MEMBERSHIP_ID = "33333333-3333-4333-8333-333333333333"
    SESSION_ID = "terminal-template-tenant-session"
    TEMPLATE_ID = "custom-tenant-private"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.secret = "terminal-template-tenant-secret-" + ("x" * 32)
        self.audit = RecordingAuditStore()
        self.templates = SpyTerminalTemplateStore()
        session = {
            "session_id": self.SESSION_ID,
            "issuer": self.ISSUER,
            "audience": self.AUDIENCE,
            "subject": self.SUBJECT,
            "principal_id": self.PRINCIPAL_ID,
            "tenant_id": self.TENANT_ID,
            "membership_id": self.MEMBERSHIP_ID,
            # This is a platform member with tenant-admin membership.
            "platform_role": "member",
            "tenant_role": "tenant_admin",
            "expires_at": int(time.time()) + 3600,
        }
        service = GatewayService(
            GatewaySettings(),
            RunnerStore(str(root / "gateway.sqlite3")),
            object(),
        )
        service.edge_session_store = TestEdgeSessionStore(session)
        service.authorization_audit_store = self.audit
        service.terminal_template_store = self.templates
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

    def request(self, path):
        request = Request(
            self.base + path,
            method="GET",
            headers=self.headers("GET", path),
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read())
            finally:
                exc.close()

    def assert_platform_role_denial(
        self, *, resource_kind, resource_id, route_template
    ):
        event = self.audit.events[-1]
        self.assertEqual(event["actor_kind"], "principal")
        self.assertEqual(event["actor_principal_id"], self.PRINCIPAL_ID)
        self.assertEqual(event["issuer"], self.ISSUER)
        self.assertEqual(event["audience"], self.AUDIENCE)
        self.assertEqual(event["tenant_scope"], "tenant")
        self.assertEqual(event["tenant_id"], self.TENANT_ID)
        self.assertEqual(event["resource_kind"], resource_kind)
        self.assertEqual(event["resource_id"], resource_id)
        self.assertEqual(event["action"], "terminal_templates.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "role.insufficient")
        self.assertEqual(event["route_template"], route_template)
        self.assertEqual(event["http_method"], "GET")
        self.assertEqual(event["details"]["capability"], "terminal_templates.read")
        self.assertEqual(event["details"]["membership_role"], "tenant_admin")
        self.assertEqual(event["details"]["http_status"], 403)
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_tenant_admin_cannot_read_terminal_template_catalog_or_events(self):
        cases = (
            (
                "/api/terminal/templates",
                "terminal_template_collection",
                "collection",
                "/api/terminal/templates",
            ),
            (
                "/api/terminal/templates/" + self.TEMPLATE_ID + "/events",
                "terminal_template",
                self.TEMPLATE_ID,
                "/api/terminal/templates/{template_id}/events",
            ),
        )
        for path, resource_kind, resource_id, route_template in cases:
            with self.subTest(path=path):
                before = len(self.audit.events)
                status, body = self.request(path)

                self.assertEqual(status, 403)
                self.assertEqual(body, {"error": "dashboard role required"})
                self.assertEqual(len(self.audit.events), before + 1)
                self.assert_platform_role_denial(
                    resource_kind=resource_kind,
                    resource_id=resource_id,
                    route_template=route_template,
                )
                self.assertEqual(self.templates.calls, [])

    def test_audit_outage_fails_closed_before_terminal_template_store_access(self):
        self.audit.fail_writes = True
        status, body = self.request("/api/terminal/templates")

        self.assertEqual(status, 503)
        self.assertEqual(body, {"error": "authorization audit unavailable"})
        self.assertEqual(self.audit.events, [])
        self.assertEqual(self.templates.calls, [])


if __name__ == "__main__":
    unittest.main()
