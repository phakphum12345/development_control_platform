"""OIDC tenant identities cannot cross the platform infrastructure control-plane boundary."""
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

from tools.cloud_gateway.infrastructure import (
    FakeInfrastructureProvider,
    InfrastructureManager,
    InfrastructureStore,
)
from tools.cloud_gateway.infrastructure_gates import InfrastructureGateStore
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
            session_id != "tenant-infra-session-123"
            or issuer != self.session["issuer"]
            or audience != self.session["audience"]
            or subject != self.session["subject"]
            or now >= self.session["expires_at"]
        ):
            return None
        return dict(self.session)


class TenantInfrastructureDenialHTTPTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"
    SUBJECT = "tenant-admin@example.test"
    PRINCIPAL_ID = "11111111-1111-4111-8111-111111111111"
    TENANT_ID = "22222222-2222-4222-8222-222222222222"
    MEMBERSHIP_ID = "33333333-3333-4333-8333-333333333333"
    SESSION_ID = "tenant-infra-session-123"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.secret = "tenant-infrastructure-boundary-secret-" + ("x" * 32)
        self.origin = "https://dcp.example.test"

        self.infrastructure_store = InfrastructureStore(root / "infra.sqlite")
        self.provider = FakeInfrastructureProvider()
        self.manager = InfrastructureManager(
            self.infrastructure_store, {"fake": self.provider}
        )
        self.audit = RecordingAuditStore()

        session = {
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
            RunnerStore(str(root / "gateway.sqlite3")),
            object(),
        )
        service.infrastructure_manager = self.manager
        service.infrastructure_gate_store = InfrastructureGateStore(root / "gates.sqlite")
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

        # Seed one disposable fake resource through the manager. All requests
        # under test must be rejected before any later manager/provider call.
        self.resource, _ = self.manager.create(
            target_os="linux",
            image_id="dcp-linux-ubuntu-24.04",
            template_id="flutter-linux-small",
            idempotency_key="tenant-infra-seed-0001",
            provider_id="fake",
            audit_detail={"fixture": "seed"},
        )
        self.resource_id = self.resource["id"]
        self.provider_resource_id = self.infrastructure_store.get(
            self.resource_id
        )["provider_resource_id"]
        self.provider_calls_before = list(self.provider.calls)
        self.row_before = self.infrastructure_store.get(self.resource_id)
        self.events_before = self.infrastructure_store.events(self.resource_id)

        self.manager_calls = []
        for method_name in ("catalog", "list_resources", "inspect", "create", "start", "stop", "restart", "delete"):
            original = getattr(self.manager, method_name)

            def tracked(*args, _name=method_name, _original=original, **kwargs):
                self.manager_calls.append(_name)
                return _original(*args, **kwargs)

            setattr(self.manager, method_name, tracked)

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
        result = {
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
        if method != "GET":
            result["Origin"] = self.origin
            result["X-CSRF-Token"] = hmac.new(
                self.secret.encode("utf-8"),
                ("csrf\n" + self.SUBJECT + "\n" + self.SESSION_ID).encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
        return result

    def request(self, method, path, payload=None):
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = self.headers(method, path)
        if body is not None:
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

    def assert_denial_audit(
        self, action, route_template, *,
        reason_code="role.insufficient", resource_kind="infrastructure",
    ):
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], reason_code)
        self.assertEqual(event["resource_kind"], resource_kind)
        self.assertEqual(event["actor_principal_id"], self.PRINCIPAL_ID)
        self.assertEqual(event["tenant_id"], self.TENANT_ID)
        self.assertEqual(event["action"], action)
        self.assertEqual(event["route_template"], route_template)
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_tenant_admin_cannot_read_platform_infrastructure_inventory_or_details(self):
        cases = (
            ("/api/infrastructure", "infrastructure.read", "/api/infrastructure",
             "infrastructure_collection", "role.insufficient"),
            ("/api/infrastructure?view=catalog", "infrastructure.read", "/api/infrastructure",
             "infrastructure_catalog", "role.insufficient"),
            ("/api/infrastructure/" + self.resource_id,
             "infrastructure.read", "/api/infrastructure/{resource_id}",
             "infrastructure_resource", "role.insufficient"),
            ("/api/infrastructure/" + self.resource_id + "/events",
             "infrastructure.read", "/api/infrastructure/{resource_id}/events",
             "infrastructure_resource_events", "role.insufficient"),
            ("/api/infrastructure/gates", "infrastructure_gates.read", "/api/infrastructure/gates",
             "infrastructure_gates", "capability.denied"),
        )
        for path, action, route, resource_kind, reason_code in cases:
            with self.subTest(path=path):
                audit_count_before = len(self.audit.events)
                status, body = self.request("GET", path)
                self.assertEqual(status, 403)
                self.assertEqual(body["error"], "dashboard role required")
                self.assertEqual(len(self.audit.events), audit_count_before + 1)
                self.assert_denial_audit(
                    action, route, reason_code=reason_code, resource_kind=resource_kind,
                )

        self.assertEqual(self.manager_calls, [])
        self.assertEqual(self.infrastructure_store.get(self.resource_id), self.row_before)
        self.assertEqual(self.infrastructure_store.events(self.resource_id), self.events_before)
        self.assertEqual(self.provider.calls, self.provider_calls_before)

    def test_tenant_admin_cannot_create_or_start_platform_infrastructure(self):
        create_payload = {
            "target_os": "linux",
            "image_id": "dcp-linux-ubuntu-24.04",
            "template_id": "flutter-linux-small",
            "provider_id": "fake",
        }
        cases = (
            ("/api/infrastructure", create_payload, "infrastructure.create",
             "/api/infrastructure", "infrastructure_resource"),
            ("/api/infrastructure/" + self.resource_id + "/start",
             {}, "infrastructure.start", "/api/infrastructure/{resource_id}/start",
             "infrastructure_resource"),
        )
        for path, payload, action, route, resource_kind in cases:
            with self.subTest(path=path):
                audit_count_before = len(self.audit.events)
                status, body = self.request("POST", path, payload)
                self.assertEqual(status, 403)
                self.assertEqual(body["error"], "dashboard role required")
                self.assertEqual(len(self.audit.events), audit_count_before + 1)
                self.assert_denial_audit(action, route, resource_kind=resource_kind)

        self.assertEqual(self.manager_calls, [])
        self.assertEqual(self.infrastructure_store.get(self.resource_id), self.row_before)
        self.assertEqual(self.infrastructure_store.events(self.resource_id), self.events_before)
        self.assertEqual(self.provider.calls, self.provider_calls_before)
        self.assertEqual(len(self.infrastructure_store.list_resources()), 1)

    def test_tenant_admin_cannot_delete_platform_infrastructure(self):
        path = "/api/infrastructure/" + self.resource_id
        audit_count_before = len(self.audit.events)
        status, body = self.request("DELETE", path)
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "owner role required")
        self.assertEqual(len(self.audit.events), audit_count_before + 1)
        self.assert_denial_audit(
            "infrastructure.delete",
            "/api/infrastructure/{resource_id}",
            resource_kind="infrastructure_resource",
        )
        self.assertEqual(self.manager_calls, [])
        self.assertEqual(self.infrastructure_store.get(self.resource_id), self.row_before)
        self.assertEqual(self.infrastructure_store.events(self.resource_id), self.events_before)
        self.assertEqual(self.provider.calls, self.provider_calls_before)

    def test_audit_outage_fails_closed_before_every_covered_read_and_mutation(self):
        self.audit.fail_writes = True
        create_payload = {
            "target_os": "linux",
            "image_id": "dcp-linux-ubuntu-24.04",
            "template_id": "flutter-linux-small",
            "provider_id": "fake",
        }
        cases = (
            ("GET", "/api/infrastructure", None),
            ("GET", "/api/infrastructure?view=catalog", None),
            ("GET", "/api/infrastructure/" + self.resource_id, None),
            ("GET", "/api/infrastructure/" + self.resource_id + "/events", None),
            ("GET", "/api/infrastructure/gates", None),
            ("POST", "/api/infrastructure", create_payload),
            ("POST", "/api/infrastructure/" + self.resource_id + "/start", {}),
            ("DELETE", "/api/infrastructure/" + self.resource_id, None),
        )
        for method, path, payload in cases:
            with self.subTest(method=method, path=path):
                status, body = self.request(method, path, payload)
                self.assertEqual(status, 503)
                self.assertEqual(body["error"], "authorization audit unavailable")
                self.assertEqual(self.manager_calls, [])
                self.assertEqual(self.infrastructure_store.get(self.resource_id), self.row_before)
                self.assertEqual(self.infrastructure_store.events(self.resource_id), self.events_before)
                self.assertEqual(self.provider.calls, self.provider_calls_before)
                self.assertEqual(len(self.infrastructure_store.list_resources()), 1)

        self.assertEqual(self.audit.events, [])
        self.assertEqual(self.manager_calls, [])
        self.assertEqual(self.infrastructure_store.get(self.resource_id), self.row_before)
        self.assertEqual(self.infrastructure_store.events(self.resource_id), self.events_before)
        self.assertEqual(self.provider.calls, self.provider_calls_before)


if __name__ == "__main__":
    unittest.main()
