"""OIDC tenant owners cannot read an unowned host-local Local Project registry."""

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
from tools.local_runner_agent.local_project import LocalProjectRegistry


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


class RecordingLocalProjectRegistry:
    """Record every access while delegating to a populated disposable registry."""

    def __init__(self, registry):
        self.registry = registry
        self.calls = []

    def reload(self):
        self.calls.append("reload")
        return self.registry.reload()

    def list_projects(self):
        self.calls.append("list_projects")
        return self.registry.list_projects()

    def list_roots(self):
        self.calls.append("list_roots")
        return self.registry.list_roots()

    def get_project(self, project_id):
        self.calls.append("get_project")
        return self.registry.get_project(project_id)


class LocalProjectTenantOwnershipDenialHTTPTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"
    SUBJECT = "tenant-admin@example.test"
    PRINCIPAL_ID = "11111111-1111-4111-8111-111111111111"
    TENANT_ID = "22222222-2222-4222-8222-222222222222"
    MEMBERSHIP_ID = "33333333-3333-4333-8333-333333333333"
    SESSION_ID = "local-project-tenant-session"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        approved = base / "approved"
        project_path = approved / "private-demo"
        project_path.mkdir(parents=True)
        (project_path / "index.html").write_text(
            "<h1>Tenant private project</h1>\n", encoding="utf-8"
        )

        registry = LocalProjectRegistry(base / "local-projects.json")
        root = registry.enroll_root(approved)
        self.project = registry.register_project(root["root_id"], project_path)
        self.registry = RecordingLocalProjectRegistry(registry)

        self.secret = "local-project-tenant-ownership-secret-" + ("x" * 32)
        self.origin = "https://dcp.example.test"
        self.audit = RecordingAuditStore()
        session = {
            "session_id": self.SESSION_ID,
            "issuer": self.ISSUER,
            "audience": self.AUDIENCE,
            "subject": self.SUBJECT,
            "principal_id": self.PRINCIPAL_ID,
            "tenant_id": self.TENANT_ID,
            "membership_id": self.MEMBERSHIP_ID,
            # The platform role is deliberately Owner. It must not substitute
            # for the missing canonical tenant owner binding on this host store.
            "platform_role": "owner",
            "tenant_role": "tenant_admin",
            "expires_at": int(time.time()) + 3600,
        }
        service = GatewayService(
            GatewaySettings(),
            RunnerStore(str(base / "gateway.sqlite3")),
            object(),
        )
        service.local_project_registry = self.registry
        service.edge_session_store = TestEdgeSessionStore(session)
        service.authorization_audit_store = self.audit

        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(
                service,
                token="unused-server-token",
                proxy_secret=self.secret,
                public_origin=self.origin,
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
            "owner",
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
            "X-DCP-Role": "owner",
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

    def assert_tenant_ownership_denial(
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
        self.assertEqual(event["action"], "local_projects.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "resource.tenant_owner_unverified")
        self.assertEqual(event["route_template"], route_template)
        self.assertEqual(event["http_method"], "GET")
        self.assertEqual(event["details"]["capability"], "local_projects.read")
        self.assertEqual(event["details"]["membership_role"], "tenant_admin")
        self.assertEqual(event["details"]["http_status"], 503)
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_oidc_platform_owner_is_denied_before_local_registry_access(self):
        cases = (
            (
                "/api/local-projects",
                "local_project_collection",
                "collection",
                "/api/local-projects",
            ),
            (
                "/api/local-projects/roots",
                "local_project_roots",
                "roots",
                "/api/local-projects/roots",
            ),
            (
                "/api/local-projects/" + self.project["project_id"],
                "local_project",
                self.project["project_id"],
                "/api/local-projects/{project_id}",
            ),
        )
        for path, resource_kind, resource_id, route_template in cases:
            with self.subTest(path=path):
                audit_count_before = len(self.audit.events)
                status, body = self.request(path)

                self.assertEqual(status, 503)
                self.assertEqual(
                    body,
                    {"error": "Local Project tenant ownership is not verified"},
                )
                self.assertEqual(len(self.audit.events), audit_count_before + 1)
                self.assert_tenant_ownership_denial(
                    resource_kind=resource_kind,
                    resource_id=resource_id,
                    route_template=route_template,
                )
                # The populated host-local registry must not be opened or read
                # until a canonical tenant-owner binding is implemented.
                self.assertEqual(self.registry.calls, [])
                self.assertNotIn("private-demo", json.dumps(body))
                self.assertNotIn(str(Path(self.temp.name)), json.dumps(body))

    def test_authorization_audit_outage_fails_closed_before_registry_access(self):
        self.audit.fail_writes = True
        status, body = self.request("/api/local-projects")

        self.assertEqual(status, 503)
        self.assertEqual(body, {"error": "authorization audit unavailable"})
        self.assertEqual(self.audit.events, [])
        self.assertEqual(self.registry.calls, [])


if __name__ == "__main__":
    unittest.main()
