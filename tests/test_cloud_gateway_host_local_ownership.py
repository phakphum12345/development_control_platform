"""OIDC tenant routes must fail closed before exposing host-local project data."""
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
from pathlib import Path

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
    def __init__(self, row):
        self.row = dict(row)

    def get_session(self, session_id, issuer, audience, subject, now):
        if (
            session_id != "host-local-owner-session"
            or issuer != self.row["issuer"]
            or audience != self.row["audience"]
            or subject != self.row["subject"]
        ):
            return None
        return dict(self.row)


class SpyDocumentWorkflowStore:
    def __init__(self):
        self.calls = []

    def list_grants(self, project_id):
        self.calls.append(("list_grants", project_id))
        return []

    def inspect_target(self, project_id, relative_path):
        self.calls.append(("inspect_target", project_id, relative_path))
        return {}

    def get_proposal(self, proposal_id):
        self.calls.append(("get_proposal", proposal_id))
        return {}


class SpyLocalProjectRegistry:
    def __init__(self):
        self.calls = []

    def reload(self):
        self.calls.append(("reload",))

    def list_projects(self):
        self.calls.append(("list_projects",))
        return []

    def list_roots(self):
        self.calls.append(("list_roots",))
        return []

    def get_project(self, project_id):
        self.calls.append(("get_project", project_id))
        return {}


class OIDCHostLocalOwnershipFailClosedTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"
    TENANT_ID = "11111111-1111-4111-8111-111111111111"
    PRINCIPAL_ID = "22222222-2222-4222-8222-222222222222"
    PROJECT_ID = "33333333-3333-4333-8333-333333333333"
    PROPOSAL_ID = "44444444-4444-4444-8444-444444444444"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.secret = "host-local-ownership-secret-" + ("x" * 32)
        self.subject = "tenant-owner@example.test"
        self.session_id = "host-local-owner-session"
        self.audit = RecordingAuditStore()
        self.workflow = SpyDocumentWorkflowStore()
        self.registry = SpyLocalProjectRegistry()
        durable_session = {
            "issuer": self.ISSUER,
            "audience": self.AUDIENCE,
            "subject": self.subject,
            "principal_id": self.PRINCIPAL_ID,
            "tenant_id": self.TENANT_ID,
            "membership_id": "55555555-5555-4555-8555-555555555555",
            "platform_role": "owner",
            "tenant_role": "tenant_admin",
        }
        service = GatewayService(
            GatewaySettings(), RunnerStore(str(root / "gateway.sqlite3")), object()
        )
        service.edge_session_store = TestEdgeSessionStore(durable_session)
        service.authorization_audit_store = self.audit
        service.document_workflow_store = self.workflow
        service.local_project_registry = self.registry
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

    def headers(self, method, path, extra=None):
        role = "owner"
        timestamp = str(int(time.time()))
        nonce = secrets.token_urlsafe(24)
        canonical = "\n".join((
            "2", self.ISSUER, self.AUDIENCE, method, urlparse(path).path,
            self.subject, role, self.session_id, timestamp, nonce,
        )).encode("utf-8")
        signature = hmac.new(
            self.secret.encode("utf-8"), canonical, hashlib.sha256
        ).hexdigest()
        result = {
            "X-DCP-Identity-Version": "2",
            "X-DCP-Issuer": self.ISSUER,
            "X-DCP-Audience": self.AUDIENCE,
            "X-DCP-User": self.subject,
            "X-DCP-Role": role,
            "X-DCP-Session": self.session_id,
            "X-DCP-Auth-Timestamp": timestamp,
            "X-DCP-Auth-Nonce": nonce,
            "X-DCP-Auth-Signature": signature,
        }
        if extra:
            result.update(extra)
        return result

    def request(self, path, extra_headers=None):
        request = Request(
            self.base + path,
            method="GET",
            headers=self.headers("GET", path, extra=extra_headers),
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read())
            finally:
                exc.close()

    def assert_unverified_owner_denial(self, path, expected_route, extra_headers=None):
        status, body = self.request(path, extra_headers)
        self.assertEqual(status, 503)
        self.assertIn("tenant ownership is not verified", body["error"])
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "resource.tenant_owner_unverified")
        self.assertEqual(event["route_template"], expected_route)
        self.assertEqual(event["actor_principal_id"], self.PRINCIPAL_ID)
        self.assertEqual(event["tenant_id"], self.TENANT_ID)
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(event["details"]["membership_role"], "tenant_admin")

    def test_document_workflow_reads_fail_closed_before_global_store_access(self):
        paths = (
            ("/api/document-workflow/grants?project_id=" + self.PROJECT_ID,
             "/api/document-workflow/grants"),
            ("/api/document-workflow/target?project_id=" + self.PROJECT_ID + "&path=docs%2FREADME.md",
             "/api/document-workflow/target"),
            ("/api/document-workflow/proposals/" + self.PROPOSAL_ID,
             "/api/document-workflow/proposals/{proposal_id}"),
        )
        forged = {
            "X-DCP-Tenant": "99999999-9999-4999-8999-999999999999",
            "X-DCP-Tenant-ID": "99999999-9999-4999-8999-999999999999",
            "X-DCP-Principal-ID": "88888888-8888-4888-8888-888888888888",
            "X-DCP-Tenant-Role": "owner",
        }
        for path, route in paths:
            with self.subTest(path=path):
                self.assert_unverified_owner_denial(path, route, forged)
        self.assertEqual(self.workflow.calls, [])

    def test_local_project_reads_fail_closed_before_registry_reload_or_path_access(self):
        paths = (
            ("/api/local-projects", "/api/local-projects"),
            ("/api/local-projects/roots", "/api/local-projects/roots"),
            ("/api/local-projects/" + self.PROJECT_ID, "/api/local-projects/{project_id}"),
        )
        for path, route in paths:
            with self.subTest(path=path):
                self.assert_unverified_owner_denial(path, route)
        self.assertEqual(self.registry.calls, [])

    def test_authorization_audit_outage_stops_both_host_local_read_families(self):
        self.audit.fail_writes = True
        for path in (
            "/api/document-workflow/grants?project_id=" + self.PROJECT_ID,
            "/api/local-projects",
        ):
            with self.subTest(path=path):
                status, body = self.request(path)
                self.assertEqual(status, 503)
                self.assertEqual(body["error"], "authorization audit unavailable")
        self.assertEqual(self.workflow.calls, [])
        self.assertEqual(self.registry.calls, [])


if __name__ == "__main__":
    unittest.main()
