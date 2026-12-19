"""OIDC tenant sessions cannot mutate host-local Document Workflow state without project ownership binding."""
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
            session_id != "document-write-tenant-session"
            or issuer != self.session["issuer"]
            or audience != self.session["audience"]
            or subject != self.session["subject"]
            or now >= self.session["expires_at"]
        ):
            return None
        return dict(self.session)


class SpyDocumentWorkflowStore:
    def __init__(self):
        self.calls = []

    def grant_scope(self, *args, **kwargs):
        self.calls.append(("grant_scope", args, kwargs))
        raise AssertionError("host-local Document Workflow store must not be called")

    def revoke_grant(self, *args, **kwargs):
        self.calls.append(("revoke_grant", args, kwargs))
        raise AssertionError("host-local Document Workflow store must not be called")

    def propose(self, *args, **kwargs):
        self.calls.append(("propose", args, kwargs))
        raise AssertionError("host-local Document Workflow store must not be called")

    def approve(self, *args, **kwargs):
        self.calls.append(("approve", args, kwargs))
        raise AssertionError("host-local Document Workflow store must not be called")


class TenantDocumentWorkflowWriteDenialHTTPTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"
    SUBJECT = "tenant-admin@example.test"
    PRINCIPAL_ID = "11111111-1111-4111-8111-111111111111"
    TENANT_ID = "22222222-2222-4222-8222-222222222222"
    MEMBERSHIP_ID = "33333333-3333-4333-8333-333333333333"
    SESSION_ID = "document-write-tenant-session"
    GRANT_ID = "44444444-4444-4444-8444-444444444444"
    PROPOSAL_ID = "55555555-5555-4555-8555-555555555555"
    PROJECT_ID = "66666666-6666-4666-8666-666666666666"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.secret = "tenant-document-workflow-write-secret-" + ("x" * 32)
        self.origin = "https://dcp.example.test"
        self.audit = RecordingAuditStore()
        self.workflow = SpyDocumentWorkflowStore()
        session = {
            "issuer": self.ISSUER,
            "audience": self.AUDIENCE,
            "subject": self.SUBJECT,
            "principal_id": self.PRINCIPAL_ID,
            "tenant_id": self.TENANT_ID,
            "membership_id": self.MEMBERSHIP_ID,
            "platform_role": "owner",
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
        service.document_workflow_store = self.workflow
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
            "2", self.ISSUER, self.AUDIENCE, method, urlparse(path).path,
            self.SUBJECT, "owner", self.SESSION_ID, timestamp, nonce,
        )).encode("utf-8")
        signature = hmac.new(
            self.secret.encode("utf-8"), canonical, hashlib.sha256
        ).hexdigest()
        result = {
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
        if method != "GET":
            result["Origin"] = self.origin
            result["X-CSRF-Token"] = hmac.new(
                self.secret.encode("utf-8"),
                ("csrf\n" + self.SUBJECT + "\n" + self.SESSION_ID).encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
        return result

    def request(self, method, path, payload):
        body = json.dumps(payload).encode("utf-8")
        headers = self.headers(method, path)
        headers["Content-Type"] = "application/json"
        request = Request(
            self.base + path,
            data=body,
            method=method,
            headers=headers,
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read())
            finally:
                exc.close()

    def assert_tenant_ownership_denial(self, action, route_template):
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "resource.tenant_owner_unverified")
        self.assertEqual(event["actor_principal_id"], self.PRINCIPAL_ID)
        self.assertEqual(event["tenant_id"], self.TENANT_ID)
        self.assertEqual(event["action"], action)
        self.assertEqual(event["route_template"], route_template)
        self.assertEqual(event["details"]["membership_role"], "tenant_admin")
        self.assertEqual(event["details"]["http_status"], 503)
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_grant_revoke_propose_and_approve_fail_closed_before_host_local_store(self):
        cases = (
            (
                "/api/document-workflow/grants",
                {"project_id": self.PROJECT_ID, "allowed_paths": ["docs"], "confirmation": "GRANT DOCUMENT WRITE SCOPE"},
                "document_workflow.grant",
                "/api/document-workflow/grants",
            ),
            (
                "/api/document-workflow/grants/" + self.GRANT_ID + "/revoke",
                {"confirmation": "REVOKE DOCUMENT WRITE SCOPE"},
                "document_workflow.revoke",
                "/api/document-workflow/grants/{grant_id}/revoke",
            ),
            (
                "/api/document-workflow/proposals",
                {"project_id": self.PROJECT_ID, "relative_path": "docs/README.md", "content": "# Proposal\n", "expected_sha256": None},
                "document_workflow.propose",
                "/api/document-workflow/proposals",
            ),
            (
                "/api/document-workflow/proposals/" + self.PROPOSAL_ID + "/approve",
                {"content_sha256": "a" * 64, "confirmation": "WRITE DOCUMENT"},
                "document_workflow.approve",
                "/api/document-workflow/proposals/{proposal_id}/approve",
            ),
        )
        for path, payload, action, route in cases:
            with self.subTest(path=path):
                status, body = self.request("POST", path, payload)
                self.assertEqual(status, 503)
                self.assertEqual(
                    body["error"],
                    "Document Workflow tenant ownership is not verified",
                )
                self.assert_tenant_ownership_denial(action, route)

        self.assertEqual(self.workflow.calls, [])

    def test_audit_outage_stops_document_workflow_mutations_before_store_access(self):
        self.audit.fail_writes = True
        cases = (
            ("/api/document-workflow/grants", {
                "project_id": self.PROJECT_ID, "allowed_paths": ["docs"], "confirmation": "GRANT DOCUMENT WRITE SCOPE"
            }),
            ("/api/document-workflow/grants/" + self.GRANT_ID + "/revoke", {
                "confirmation": "REVOKE DOCUMENT WRITE SCOPE"
            }),
            ("/api/document-workflow/proposals", {
                "project_id": self.PROJECT_ID, "relative_path": "docs/README.md", "content": "# Proposal\n", "expected_sha256": None
            }),
            ("/api/document-workflow/proposals/" + self.PROPOSAL_ID + "/approve", {
                "content_sha256": "a" * 64, "confirmation": "WRITE DOCUMENT"
            }),
        )
        for path, payload in cases:
            with self.subTest(path=path):
                status, body = self.request("POST", path, payload)
                self.assertEqual(status, 503)
                self.assertEqual(body["error"], "authorization audit unavailable")
        self.assertEqual(self.workflow.calls, [])


if __name__ == "__main__":
    unittest.main()
