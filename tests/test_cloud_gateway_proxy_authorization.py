"""HTTP authorization tests for owner-only cloud-runner mutations.

All requests target an ephemeral loopback server and use a local HMAC proxy
assertion. No GitHub or cloud provider endpoint is contacted.
"""
import hashlib
import hmac
import io
import json
import secrets
import sqlite3
import tempfile
import threading
import time
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tools.cloud_gateway.policy import GatewaySettings
from tools.cloud_gateway.server import make_handler, validate_server_host
from tools.cloud_gateway.service import GatewayService
from tools.cloud_gateway.store import RunnerStore
from tools.cloud_gateway.job_control import JobConflict, JobOwner, JobStore
from tools.cloud_gateway.authorization_audit_migrations import apply_authorization_audit_migrations
from tools.cloud_gateway.authorization_audit_store import AuthorizationAuditStore
from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.tenant_repository_grant_migrations import apply_tenant_repository_grant_migrations
from tools.cloud_gateway.tenant_repository_grants import TenantRepositoryGrantDenied, TenantRepositoryGrantStore


class NeverCalledProvider:
    def provision(self, payload):
        raise AssertionError("operator request reached provider provisioning")

    def status(self, runner_id):
        raise AssertionError("unexpected provider status request")

    def terminate(self, runner_id):
        raise AssertionError("operator request reached provider termination")


class ProxyMutationAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.secret = "local-test-proxy-secret-" + ("x" * 32)
        self.origin = "https://dcp.example.test"
        store = RunnerStore(str(Path(self.temp.name) / "gateway.sqlite"))
        service = GatewayService(GatewaySettings(), store, NeverCalledProvider())
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(
                service,
                token="unused-server-token",
                proxy_secret=self.secret,
                public_origin=self.origin,
                identity_mode="test-legacy",
            ),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:" + str(self.server.server_port)
        self.subject = "operator@example.test"
        self.session = "session_identifier_123"
        self.csrf = hmac.new(
            self.secret.encode(),
            ("csrf\n" + self.subject + "\n" + self.session).encode(),
            hashlib.sha256,
        ).hexdigest()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def headers(self, method, path, include_csrf=False):
        role = "operator"
        timestamp = str(int(time.time()))
        nonce = secrets.token_urlsafe(24)
        canonical = "\n".join((
            method, path, self.subject, role, self.session, timestamp, nonce
        )).encode()
        signature = hmac.new(
            self.secret.encode(), canonical, hashlib.sha256
        ).hexdigest()
        result = {
            "X-DCP-User": self.subject,
            "X-DCP-Role": role,
            "X-DCP-Session": self.session,
            "X-DCP-Auth-Timestamp": timestamp,
            "X-DCP-Auth-Nonce": nonce,
            "X-DCP-Auth-Signature": signature,
        }
        if include_csrf:
            result["Origin"] = self.origin
            result["X-CSRF-Token"] = self.csrf
        return result

    def test_operator_can_read_session_but_cannot_create_runner(self):
        session_path = "/api/auth/session"
        request = Request(
            self.base + session_path,
            headers=self.headers("GET", session_path),
        )
        with urlopen(request) as response:
            self.assertEqual(response.status, 200)
            self.assertTrue(json.loads(response.read())["authenticated"])

        path = "/api/cloud-runners"
        request = Request(
            self.base + path,
            data=b"{}",
            method="POST",
            headers=self.headers("POST", path, include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request)
        try:
            self.assertEqual(caught.exception.code, 403)
            self.assertEqual(
                json.loads(caught.exception.read())["error"], "owner role required"
            )
        finally:
            caught.exception.close()

    def test_operator_cannot_terminate_runner(self):
        path = "/api/cloud-runners/runner-123"
        request = Request(
            self.base + path,
            method="DELETE",
            headers=self.headers("DELETE", path, include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request)
        try:
            self.assertEqual(caught.exception.code, 403)
            self.assertEqual(
                json.loads(caught.exception.read())["error"], "owner role required"
            )
        finally:
            caught.exception.close()


    def test_unsupported_http_methods_are_not_dispatched(self):
        for method in ("OPTIONS", "PUT", "PATCH"):
            request = Request(
                self.base + "/healthz",
                method=method,
                headers=self.headers(method, "/healthz"),
            )
            with self.subTest(method=method):
                with self.assertRaises(HTTPError) as caught:
                    urlopen(request, timeout=5)
                try:
                    self.assertEqual(caught.exception.code, 501)
                finally:
                    caught.exception.close()


class FakeAuthorizationAuditStore:
    def __init__(self):
        self.events = []
        self.fail_writes = False

    def append_decision(self, **event):
        if self.fail_writes:
            raise RuntimeError("simulated audit outage")
        self.events.append(dict(event))
        return dict(event)


class FakeTenantRepositoryGrantStore:
    """Narrow test double for route tests; integration tests use SQLite."""

    def __init__(self, audit_store):
        self.audit_store = audit_store
        self.allow = True
        self.reservations = {}

    def reserve_submission(self, **values):
        repository_id = values["repository_id"]
        allowed = self.allow
        reservation_id = str(uuid.uuid4())
        event = {
            "actor_kind": "principal",
            "actor_principal_id": values["verified_subject"],
            "issuer": values["verified_issuer"],
            "audience": values["verified_audience"],
            "tenant_scope": "tenant",
            "tenant_id": values["tenant_id"],
            "resource_kind": "job_submission",
            "resource_id": str(repository_id),
            "action": values["action"],
            "decision": "allow" if allowed else "deny",
            "reason_code": "capability.granted" if allowed else "grant.not_found",
            "request_id": secrets.token_hex(16),
            "correlation_id": secrets.token_hex(16),
            "route_template": "/api/jobs",
            "http_method": "POST",
            "policy_version": "dcp-authz-v1",
            "details": {
                "resource_owner_verified": allowed,
                "capability": values["action"],
                "http_status": 202 if allowed else 404,
            },
        }
        self.audit_store.append_decision(**event)
        if not allowed:
            raise TenantRepositoryGrantDenied("not found")
        self.reservations[reservation_id] = "reserved"
        return {
            "reservation_id": reservation_id,
            "grant_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "grant_version": 1,
            "tenant_id": values["tenant_id"],
            "installation_id": values["installation_id"],
            "repository_id": repository_id,
            "action": values["action"],
            "expires_at": int(time.time()) + 900,
            "submission_intent_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "submission_job_id": values["submission_job_id"],
            "submission_intent_expires_at": int(time.time()) + 1800,
        }

    def reconcile_pending_submission_intents(self, *, now, limit=50):
        return []

    def mark_submission_intent_reconciled(self, *, intent_id, now):
        return None

    def finish_submission(
        self, *, reservation_id, now, completed, verified_issuer, verified_subject
    ):
        if self.reservations.get(reservation_id) != "reserved":
            raise TenantRepositoryGrantDenied("reservation is no longer active")
        self.reservations[reservation_id] = "completed" if completed else "released"
        return {"reservation_id": reservation_id, "status": self.reservations[reservation_id]}


class ProxyReadAuthorizationTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.secret = "oidc-member-read-test-secret-" + ("x" * 32)
        self.service = GatewayService(
            GatewaySettings(),
            RunnerStore(str(Path(self.temp.name) / "gateway.sqlite")),
            NeverCalledProvider(),
        )
        service = self.service
        self.principal_id = "11111111-1111-4111-8111-111111111111"
        self.tenant_id = "22222222-2222-4222-8222-222222222222"
        self.other_principal_id = "33333333-3333-4333-8333-333333333333"
        self.other_tenant_id = "44444444-4444-4444-8444-444444444444"
        self.tenant_role = "tenant_admin"
        self.platform_role = "member"
        principal_id, tenant_id = self.principal_id, self.tenant_id
        self.jobs = JobStore(str(Path(self.temp.name) / "jobs.sqlite"))
        self.owned_job, _ = self.jobs.create_for_tenant(
            {"repository": "owner/private", "commit_sha": "a" * 40, "target": "test"},
            "owned-job-key-0001", tenant_id=self.tenant_id, principal_id=self.principal_id,
        )
        self.foreign_job, _ = self.jobs.create_for_tenant(
            {"repository": "other/private", "commit_sha": "b" * 40, "target": "test"},
            "foreign-job-key-001", tenant_id=self.other_tenant_id, principal_id=self.other_principal_id,
        )
        service.job_store = self.jobs
        self.fake_grant_store = FakeTenantRepositoryGrantStore(FakeAuthorizationAuditStore())
        service.tenant_repository_grant_store = self.fake_grant_store
        service.repository_identity_resolver = (
            lambda repository, refresh=True: {
                "installation_id": 12345,
                "repository_id": 67890,
                "repository_full_name": repository,
                "private": True,
            }
        )
        service.repository_commit_resolver = (
            lambda repository, commit_sha: {"commit_sha": commit_sha}
            if repository in ("owner/private", "other/private") and isinstance(commit_sha, str)
            else None
        )
        self_outer = self
        class TestEdgeSessionStore:
            platform_role = "member"
            active = True
            get_calls = 0
            fail_on_second_read = False
            malformed_on_second_read = False
            def get_session(self, session_id, issuer, audience, subject, now):
                self.get_calls += 1
                if self.fail_on_second_read and self.get_calls > 1:
                    raise RuntimeError("simulated canonical session store outage")
                if self.malformed_on_second_read and self.get_calls > 1:
                    return []
                if (not self.active or issuer != self_issuer or audience != self_audience
                        or subject != "verified-member@example.test"):
                    return None
                return {
                    "issuer": issuer, "audience": audience, "subject": subject,
                    "principal_id": principal_id, "tenant_id": tenant_id,
                    "membership_id": "55555555-5555-4555-8555-555555555555",
                    "platform_role": self.platform_role,
                    "tenant_role": self_outer.tenant_role,
                }
        self_issuer, self_audience = self.ISSUER, self.AUDIENCE
        self.edge_sessions = TestEdgeSessionStore()
        service.edge_session_store = self.edge_sessions
        service.authorization_audit_store = self.fake_grant_store.audit_store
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

    def headers(self, method, path, role, include_csrf=False):
        subject = "verified-member@example.test"
        session = secrets.token_urlsafe(24)
        timestamp = str(int(time.time()))
        nonce = secrets.token_urlsafe(24)
        canonical = "\n".join((
            "2", self.ISSUER, self.AUDIENCE, method, path,
            subject, role, session, timestamp, nonce,
        )).encode("utf-8")
        signature = hmac.new(self.secret.encode(), canonical, hashlib.sha256).hexdigest()
        result = {
            "X-DCP-Identity-Version": "2",
            "X-DCP-Issuer": self.ISSUER,
            "X-DCP-Audience": self.AUDIENCE,
            "X-DCP-User": subject,
            "X-DCP-Role": role,
            "X-DCP-Session": session,
            "X-DCP-Auth-Timestamp": timestamp,
            "X-DCP-Auth-Nonce": nonce,
            "X-DCP-Auth-Signature": signature,
        }
        if include_csrf:
            result["Origin"] = "https://dcp.example.test"
            result["X-CSRF-Token"] = hmac.new(
                self.secret.encode(),
                ("csrf\n" + subject + "\n" + session).encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
        return result

    def test_oidc_gate_and_terminal_template_write_denials_are_audited(self):
        cases = (
            ("/api/infrastructure/gates/vm_creation", "infrastructure_gates.update"),
            ("/api/terminal/templates/import", "terminal_templates.import"),
            ("/api/terminal/templates/custom-safe-template/review", "terminal_templates.review"),
        )
        for path, expected_action in cases:
            body = b'{"enabled":false,"confirmation":""}' if "infrastructure/gates" in path else b"{}"
            request = Request(
                self.base + path, data=body, method="POST",
                headers={**self.headers("POST", path, "member", include_csrf=True),
                         "Content-Type": "application/json"},
            )
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 403)
            finally:
                caught.exception.close()
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], expected_action)
            self.assertEqual(event["decision"], "deny")
            self.assertEqual(event["reason_code"], "role.insufficient")


    def test_oidc_infrastructure_gate_toggle_audits_before_store_mutation(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self_outer = self

        class FakeGateStore:
            def set_enabled(inner_self, gate, enabled, actor, confirmation, capability_ready):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure_gates.update")
                self_outer.assertEqual(event["decision"], "allow")
                calls.append((gate, enabled, actor, confirmation, capability_ready))
                return {"enabled": enabled, "updated_by": actor}

        self.service.infrastructure_gate_store = FakeGateStore()
        path = "/api/infrastructure/gates/vm_creation"
        request = Request(
            self.base + path, data=b'{"enabled":false,"confirmation":""}', method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertTrue(json.loads(response.read())["gate"]["updated_by"])
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "infrastructure_gate")
        self.assertEqual(event["resource_id"], "vm_creation")
        self.assertEqual(event["action"], "infrastructure_gates.update")
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(len(calls), 1)


    def test_oidc_infrastructure_gate_toggle_fails_closed_on_audit_outage(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self.service.infrastructure_gate_store = type(
            "FakeGateStore", (), {"set_enabled": lambda inner_self, *args: calls.append(args) or {}}
        )()
        self.service.authorization_audit_store.fail_writes = True
        path = "/api/infrastructure/gates/vm_creation"
        request = Request(
            self.base + path, data=b'{"enabled":false,"confirmation":""}', method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(calls, [])


    def test_oidc_terminal_template_import_audits_before_store_call(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self_outer = self

        class FakeTemplateStore:
            def import_pack(inner_self, pack, actor):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "terminal_templates.import")
                self_outer.assertEqual(event["decision"], "allow")
                calls.append((pack, actor))
                return {"imported": [], "source_sha256": "a" * 64}

        self.service.terminal_template_store = FakeTemplateStore()
        path = "/api/terminal/templates/import"
        request = Request(
            self.base + path, data=b'{"templates":[]}', method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 201)
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "terminal_template_pack")
        self.assertEqual(event["action"], "terminal_templates.import")
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(len(calls), 1)


    def test_oidc_terminal_template_review_audits_before_store_call(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self_outer = self

        class FakeTemplateStore:
            def review(inner_self, template_id, decision, actor, confirmation, source_sha256):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "terminal_templates.review")
                self_outer.assertEqual(event["decision"], "allow")
                calls.append((template_id, decision, actor, confirmation, source_sha256))
                return {"id": template_id, "approval_status": "approved", "execution_enabled": False}

        self.service.terminal_template_store = FakeTemplateStore()
        template_id = "custom-safe-template"
        path = "/api/terminal/templates/" + template_id + "/review"
        body = json.dumps({
            "decision": "approve",
            "confirmation": "APPROVE TEMPLATE " + template_id,
            "source_sha256": "a" * 64,
        }).encode()
        request = Request(
            self.base + path, data=body, method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            payload = json.loads(response.read())
            self.assertFalse(payload["template"]["execution_enabled"])
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_id"], template_id)
        self.assertEqual(event["action"], "terminal_templates.review")
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(len(calls), 1)


    def test_oidc_terminal_template_write_audits_fail_closed_before_store_call(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self.service.terminal_template_store = type(
            "FakeTemplateStore", (),
            {"import_pack": lambda inner_self, *args: calls.append(("import", args)),
             "review": lambda inner_self, *args: calls.append(("review", args))}
        )()
        self.service.authorization_audit_store.fail_writes = True
        template_id = "custom-safe-template"
        cases = (
            ("/api/terminal/templates/import", b'{"templates":[]}'),
            ("/api/terminal/templates/" + template_id + "/review",
             json.dumps({"decision":"approve","confirmation":"APPROVE TEMPLATE " + template_id,
                         "source_sha256":"a"*64}).encode()),
        )
        for path, body in cases:
            request = Request(
                self.base + path, data=body, method="POST",
                headers={**self.headers("POST", path, "owner", include_csrf=True),
                         "Content-Type": "application/json"},
            )
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
        self.assertEqual(calls, [])

    def test_oidc_infrastructure_mutations_audit_before_manager_calls(self):
        self.edge_sessions.platform_role = "owner"
        resource_id = "99999999-9999-4999-8999-999999999999"
        calls = []
        self_outer = self

        class FakeInfrastructureManager:
            def create(inner_self, **kwargs):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.create")
                self_outer.assertEqual(event["decision"], "allow")
                detail = kwargs["audit_detail"]
                self_outer.assertEqual(detail["action"], "infrastructure.create")
                self_outer.assertEqual(detail["capability"], "infrastructure.create")
                self_outer.assertEqual(detail["actor"]["platform_role"], "owner")
                self_outer.assertFalse(detail["resource_owner_verified"])
                calls.append(("create", kwargs))
                return ({
                    "id": resource_id, "provider_id": "fake", "state": "provisioned",
                    "target_os": "linux", "image_id": "image", "template_id": "template",
                }, True)

            def start(inner_self, requested_id, *, audit_detail=None):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.start")
                self_outer.assertEqual(event["decision"], "allow")
                self_outer.assertEqual(audit_detail["action"], "infrastructure.start")
                self_outer.assertEqual(audit_detail["capability"], "infrastructure.start")
                self_outer.assertFalse(audit_detail["resource_owner_verified"])
                calls.append(("start", requested_id))
                return {"id": requested_id, "provider_id": "fake", "state": "running"}

            def stop(inner_self, requested_id, *, audit_detail=None):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.stop")
                self_outer.assertEqual(event["decision"], "allow")
                self_outer.assertEqual(audit_detail["action"], "infrastructure.stop")
                self_outer.assertEqual(audit_detail["capability"], "infrastructure.stop")
                self_outer.assertFalse(audit_detail["resource_owner_verified"])
                calls.append(("stop", requested_id))
                return {"id": requested_id, "provider_id": "fake", "state": "stopped"}

            def restart(inner_self, requested_id, *, audit_detail=None):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.restart")
                self_outer.assertEqual(event["decision"], "allow")
                self_outer.assertEqual(audit_detail["action"], "infrastructure.restart")
                self_outer.assertEqual(audit_detail["capability"], "infrastructure.restart")
                self_outer.assertFalse(audit_detail["resource_owner_verified"])
                calls.append(("restart", requested_id))
                return {"id": requested_id, "provider_id": "fake", "state": "running"}

            def delete(inner_self, requested_id, *, audit_detail=None):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.delete")
                self_outer.assertEqual(event["decision"], "allow")
                self_outer.assertEqual(audit_detail["action"], "infrastructure.delete")
                self_outer.assertEqual(audit_detail["capability"], "infrastructure.delete")
                self_outer.assertFalse(audit_detail["resource_owner_verified"])
                calls.append(("delete", requested_id))
                return {"id": requested_id, "provider_id": "fake", "state": "deleted"}

        self.service.infrastructure_manager = FakeInfrastructureManager()
        create_path = "/api/infrastructure"
        request = Request(
            self.base + create_path, data=b'{"target_os":"linux","image_id":"image","template_id":"template","provider_id":"fake"}',
            method="POST",
            headers={**self.headers("POST", create_path, "owner", include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "infra-test-key-01"},
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 201)
        self.assertEqual(self.service.authorization_audit_store.events[-1]["action"], "infrastructure.create")

        for action in ("start", "stop", "restart"):
            path = "/api/infrastructure/" + resource_id + "/" + action
            request = Request(
                self.base + path, data=b"{}", method="POST",
                headers={**self.headers("POST", path, "owner", include_csrf=True),
                         "Content-Type": "application/json"},
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
            self.assertEqual(self.service.authorization_audit_store.events[-1]["action"], "infrastructure." + action)

        delete_path = "/api/infrastructure/" + resource_id
        request = Request(
            self.base + delete_path, method="DELETE",
            headers=self.headers("DELETE", delete_path, "owner", include_csrf=True),
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
        self.assertEqual(self.service.authorization_audit_store.events[-1]["action"], "infrastructure.delete")
        self.assertEqual([row[0] for row in calls], ["create", "start", "stop", "restart", "delete"])

    def test_oidc_infrastructure_mutations_fail_closed_when_audit_store_is_unavailable(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        class FakeInfrastructureManager:
            def create(inner_self, **kwargs):
                calls.append("create")
                return ({}, True)
            def start(inner_self, resource_id, *, audit_detail=None):
                calls.append("start")
                return {}
            def delete(inner_self, resource_id, *, audit_detail=None):
                calls.append("delete")
                return {}
        self.service.infrastructure_manager = FakeInfrastructureManager()
        self.service.authorization_audit_store.fail_writes = True
        cases = (
            ("/api/infrastructure", "POST", b'{"target_os":"linux","image_id":"image","template_id":"template","provider_id":"fake"}'),
            ("/api/infrastructure/99999999-9999-4999-8999-999999999999/start", "POST", b"{}"),
            ("/api/infrastructure/99999999-9999-4999-8999-999999999999", "DELETE", None),
        )
        for path, method, body in cases:
            headers = self.headers(method, path, "owner", include_csrf=True)
            if body is not None:
                headers["Content-Type"] = "application/json"
            request = Request(self.base + path, data=body, method=method, headers=headers)
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
        self.assertEqual(calls, [])

    def test_oidc_document_workflow_mutations_fail_closed_without_tenant_project_ownership(self):
        self.edge_sessions.platform_role = "owner"
        self.service.document_workflow_store = None
        grant_id = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
        proposal_id = "ffffffff-ffff-4fff-8fff-ffffffffffff"
        cases = (
            ("/api/document-workflow/grants", "document_workflow.grant"),
            ("/api/document-workflow/grants/" + grant_id + "/revoke", "document_workflow.revoke"),
            ("/api/document-workflow/proposals", "document_workflow.propose"),
            ("/api/document-workflow/proposals/" + proposal_id + "/approve", "document_workflow.approve"),
        )
        for path, expected_action in cases:
            request = Request(
                self.base + path, data=b"{}", method="POST",
                headers={**self.headers("POST", path, "owner", include_csrf=True),
                         "Content-Type": "application/json"},
            )
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], expected_action)
            self.assertEqual(event["decision"], "deny")
            self.assertEqual(event["reason_code"], "resource.tenant_owner_unverified")
            self.assertFalse(event["details"]["resource_owner_verified"])

    def test_oidc_terminal_authorization_and_grant_revocation_fail_closed(self):
        self.edge_sessions.platform_role = "owner"
        self.service.terminal_grant_store = None
        self.service.local_project_registry = None
        grant_id = "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa"
        cases = (
            ("/api/terminal/authorize", "terminal_authorization.issue",
             "resource.tenant_owner_unverified", 503),
            ("/api/terminal/grants/" + grant_id + "/revoke", "terminal_grants.revoke",
             "resource.tenant_owner_unverified", 503),
        )
        for path, expected_action, expected_reason, expected_status in cases:
            request = Request(
                self.base + path, data=b"{}", method="POST",
                headers={**self.headers("POST", path, "owner", include_csrf=True),
                         "Content-Type": "application/json"},
            )
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, expected_status)
            finally:
                caught.exception.close()
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], expected_action)
            self.assertEqual(event["decision"], "deny")
            self.assertEqual(event["reason_code"], expected_reason)

    def test_oidc_terminal_job_submission_remains_disabled_before_store_access(self):
        self.edge_sessions.platform_role = "owner"
        self.service.job_store = None
        self.service.terminal_grant_store = None
        self.service.local_project_registry = None
        path = "/api/terminal/jobs"
        request = Request(
            self.base + path, data=b"{}", method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "terminal-safe-key-123"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 409)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "terminal_jobs.submit")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "terminal.os_isolation_unverified")

    def test_oidc_automation_plan_audits_before_verification_and_enqueue(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self_outer = self

        class FakeWorkerTaskStore:
            def enqueue(inner_self, queue, repository, source_sha):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "automation_tasks.plan")
                self_outer.assertEqual(event["decision"], "allow")
                calls.append((queue, repository, source_sha))
                return [{"task_id": "planned-1"}]

        self.service.worker_task_store = FakeWorkerTaskStore()
        path = "/api/automation/tasks/plan"
        body = json.dumps({"source_sha": "a" * 40, "queue": {"tasks": []}}).encode()
        def verify(queue, source_sha, repository):
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], "automation_tasks.plan")
            self.assertEqual(event["decision"], "allow")
            return {"verified": True}
        with patch("tools.cloud_gateway.server.verify_playlist_queue", side_effect=verify) as mocked:
            request = Request(
                self.base + path, data=body, method="POST",
                headers={**self.headers("POST", path, "owner", include_csrf=True),
                         "Content-Type": "application/json"},
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                payload = json.loads(response.read())
                self.assertFalse(payload["execution_enabled"])
                self.assertEqual(payload["accepted"], 1)
            mocked.assert_called_once()
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.service.authorization_audit_store.events[-1]["action"], "automation_tasks.plan")

    def test_oidc_automation_plan_fails_closed_when_audit_store_is_unavailable(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self.service.worker_task_store = type(
            "FakeWorkerTaskStore", (), {"enqueue": lambda inner_self, *args, **kwargs: calls.append(args)}
        )()
        self.service.authorization_audit_store.fail_writes = True
        path = "/api/automation/tasks/plan"
        body = json.dumps({"source_sha": "a" * 40, "queue": {"tasks": []}}).encode()
        with patch("tools.cloud_gateway.server.verify_playlist_queue") as mocked:
            request = Request(
                self.base + path, data=body, method="POST",
                headers={**self.headers("POST", path, "owner", include_csrf=True),
                         "Content-Type": "application/json"},
            )
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
            mocked.assert_not_called()
        self.assertEqual(calls, [])

    def test_oidc_automation_plan_audits_anonymous_and_role_denials(self):
        path = "/api/automation/tasks/plan"
        request = Request(self.base + path, data=b"{}", method="POST")
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "anonymous")
        self.assertEqual(event["action"], "automation_tasks.plan")
        self.assertEqual(event["reason_code"], "session.required")

        request = Request(
            self.base + path, data=b"{}", method="POST",
            headers={**self.headers("POST", path, "member", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 403)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "role.insufficient")

    def test_oidc_terminal_command_preview_audits_before_template_resolution(self):
        self.edge_sessions.platform_role = "owner"
        path = "/api/terminal/commands/preview"
        body = json.dumps({"template_id": "safe-template", "parameters": {}}).encode()
        def validate(payload):
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], "terminal_commands.preview")
            self.assertEqual(event["decision"], "allow")
            return "safe-template", {}
        with patch("tools.cloud_gateway.server.validate_preview_payload", side_effect=validate):
            with patch("tools.cloud_gateway.server.preview_terminal_template",
                       return_value={"execution_enabled": False, "command_preview": ["echo", "safe"]}) as preview:
                request = Request(
                    self.base + path, data=body, method="POST",
                    headers={**self.headers("POST", path, "owner", include_csrf=True),
                             "Content-Type": "application/json"},
                )
                with urlopen(request, timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    payload = json.loads(response.read())
                    self.assertFalse(payload["execution_enabled"])
                preview.assert_called_once_with("safe-template", {})

    def test_oidc_terminal_command_preview_fails_closed_when_audit_store_is_unavailable(self):
        self.edge_sessions.platform_role = "owner"
        self.service.authorization_audit_store.fail_writes = True
        path = "/api/terminal/commands/preview"
        body = json.dumps({"template_id": "safe-template", "parameters": {}}).encode()
        with patch("tools.cloud_gateway.server.validate_preview_payload") as validate:
            with patch("tools.cloud_gateway.server.preview_terminal_template") as preview:
                request = Request(
                    self.base + path, data=body, method="POST",
                    headers={**self.headers("POST", path, "owner", include_csrf=True),
                             "Content-Type": "application/json"},
                )
                with self.assertRaises(HTTPError) as caught:
                    urlopen(request, timeout=5)
                try:
                    self.assertEqual(caught.exception.code, 503)
                finally:
                    caught.exception.close()
                validate.assert_not_called()
                preview.assert_not_called()

    def test_oidc_terminal_command_preview_audits_anonymous_denial(self):
        path = "/api/terminal/commands/preview"
        request = Request(self.base + path, data=b"{}", method="POST")
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "anonymous")
        self.assertEqual(event["action"], "terminal_commands.preview")
        self.assertEqual(event["reason_code"], "session.required")

    def test_oidc_automation_task_reads_audit_before_store_access(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self_outer = self

        class FakeWorkerTaskStore:
            def list_recent(inner_self, limit):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "automation_tasks.read")
                self_outer.assertEqual(event["decision"], "allow")
                calls.append(limit)
                return [{"task_id": "task-1"}]

        self.service.worker_task_store = FakeWorkerTaskStore()
        path = "/api/automation/tasks"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            payload = json.loads(response.read())
            self.assertFalse(payload["execution_enabled"])
            self.assertEqual(payload["tasks"][0]["task_id"], "task-1")
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "automation_task_collection")
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(calls, [200])

    def test_oidc_automation_task_read_fails_closed_on_audit_outage(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self.service.worker_task_store = type(
            "FakeWorkerTaskStore", (), {"list_recent": lambda inner_self, limit: calls.append(limit) or []}
        )()
        self.service.authorization_audit_store.fail_writes = True
        path = "/api/automation/tasks"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(calls, [])

    def test_oidc_recon_reads_audit_before_external_fetch(self):
        self.edge_sessions.platform_role = "owner"
        path = "/api/recon/status"
        def fetch(path_value):
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], "recon.read")
            self.assertEqual(event["decision"], "allow")
            return {"resource": path_value}
        with patch("tools.cloud_gateway.server.fetch_recon_resource", side_effect=fetch) as mocked:
            request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read())["resource"], path)
            mocked.assert_called_once_with(path)
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "recon_resource")
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_oidc_recon_reads_fail_closed_on_audit_outage(self):
        self.edge_sessions.platform_role = "owner"
        self.service.authorization_audit_store.fail_writes = True
        path = "/api/recon/status"
        with patch("tools.cloud_gateway.server.fetch_recon_resource") as mocked:
            request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
            mocked.assert_not_called()

    def test_oidc_github_repository_reads_audit_before_service_call(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        repository = "owner/private"
        self.service.repository_authorizer = lambda requested: requested == repository

        def list_refs(requested, kind):
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], "github_repositories.read")
            self.assertEqual(event["decision"], "allow")
            calls.append((requested, kind))
            return ["main"]

        self.service.list_repository_refs = list_refs
        path = "/api/github/repositories/owner/private/refs"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read())["refs"], ["main"])
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "github_repository_refs")
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(calls, [(repository, "branches")])

    def test_oidc_github_repository_denial_is_audited_before_service_call(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self.service.repository_authorizer = lambda requested: False
        self.service.list_repository_refs = lambda *args: calls.append(args) or []
        path = "/api/github/repositories/foreign/private/refs"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 403)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "github_repositories.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "repository.access_denied")
        self.assertEqual(calls, [])

    def test_oidc_anonymous_runner_gate_and_cloud_runner_reads_are_audited(self):
        cases = (
            ("/api/runners", "runners.read"),
            ("/api/infrastructure/gates", "infrastructure_gates.read"),
            ("/api/cloud-runners/status", "cloud_runners.read"),
        )
        for path, expected_action in cases:
            request = Request(self.base + path)
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 401)
            finally:
                caught.exception.close()
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["actor_kind"], "anonymous")
            self.assertEqual(event["decision"], "deny")
            self.assertEqual(event["reason_code"], "session.required")
            self.assertEqual(event["action"], expected_action)

    def test_oidc_anonymous_platform_read_fails_closed_when_audit_store_is_unavailable(self):
        self.service.authorization_audit_store.fail_writes = True
        cases = (
            ("/api/runners", "runners.read"),
            ("/api/infrastructure/gates", "infrastructure_gates.read"),
            ("/api/cloud-runners/status", "cloud_runners.read"),
        )
        for path, _ in cases:
            request = Request(self.base + path)
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()

    def test_oidc_github_repository_anonymous_read_denial_is_audited(self):
        path = "/api/github/repositories"
        request = Request(self.base + path)
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "anonymous")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "session.required")
        self.assertEqual(event["action"], "github_repositories.read")

    def test_oidc_github_repository_catalog_read_fails_closed_on_audit_outage(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self.service.list_repositories = lambda: calls.append("catalog") or []
        self.service.authorization_audit_store.fail_writes = True
        path = "/api/github/repositories"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(calls, [])

    def test_oidc_infrastructure_reads_audit_before_store_access(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        resource_id = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
        self_outer = self

        class FakeInfrastructureStore:
            def events(inner_self, requested_id):
                calls.append(("events", requested_id))
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.read")
                self_outer.assertEqual(event["decision"], "allow")
                return [{"event": "created"}]

        class FakeInfrastructureManager:
            store = FakeInfrastructureStore()

            def catalog(inner_self):
                calls.append(("catalog",))
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.read")
                self_outer.assertEqual(event["decision"], "allow")
                return {"catalog": []}

            def list_resources(inner_self):
                calls.append(("list_resources",))
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.read")
                self_outer.assertEqual(event["decision"], "allow")
                return [{"id": resource_id, "state": "provisioned"}]

            def inspect(inner_self, requested_id, *, audit_detail=None):
                calls.append(("inspect", requested_id))
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "infrastructure.read")
                self_outer.assertEqual(event["decision"], "allow")
                self_outer.assertEqual(audit_detail["action"], "infrastructure.read_reconcile")
                self_outer.assertEqual(audit_detail["capability"], "infrastructure.read")
                self_outer.assertEqual(audit_detail["actor"]["platform_role"], "owner")
                return {"id": requested_id, "state": "provisioned"}

        self.service.infrastructure_manager = FakeInfrastructureManager()
        cases = (
            ("/api/infrastructure?view=catalog", "/api/infrastructure", "infrastructure_catalog"),
            ("/api/infrastructure", "/api/infrastructure", "infrastructure_collection"),
            ("/api/infrastructure/" + resource_id, "/api/infrastructure/" + resource_id,
             "infrastructure_resource"),
            ("/api/infrastructure/" + resource_id + "/events",
             "/api/infrastructure/" + resource_id + "/events", "infrastructure_resource_events"),
        )
        for url_path, signed_path, expected_kind in cases:
            request = Request(
                self.base + url_path,
                headers=self.headers("GET", signed_path, "owner"),
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                json.loads(response.read())
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["resource_kind"], expected_kind)
            self.assertEqual(event["action"], "infrastructure.read")
            self.assertEqual(event["decision"], "allow")
            self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(len(calls), 4)

    def test_oidc_infrastructure_reads_fail_closed_when_audit_store_is_unavailable(self):
        self.edge_sessions.platform_role = "owner"
        calls = []

        class FakeInfrastructureManager:
            store = None

            def catalog(inner_self):
                calls.append(("catalog",))
                return {}

            def list_resources(inner_self):
                calls.append(("list_resources",))
                return []

            def inspect(inner_self, requested_id):
                calls.append(("inspect", requested_id))
                return {}

        self.service.infrastructure_manager = FakeInfrastructureManager()
        self.service.authorization_audit_store.fail_writes = True
        for path in (
            "/api/infrastructure",
            "/api/infrastructure?view=catalog",
            "/api/infrastructure/dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        ):
            signed_path = path.split("?", 1)[0]
            request = Request(
                self.base + path,
                headers=self.headers("GET", signed_path, "owner"),
            )
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
        self.assertEqual(calls, [])

    def test_oidc_infrastructure_read_denials_are_audited(self):
        path = "/api/infrastructure"
        request = Request(
            self.base + path,
            headers=self.headers("GET", path, "member"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 403)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "infrastructure.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "role.insufficient")

        request = Request(self.base + path)
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "anonymous")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "session.required")

    def test_oidc_terminal_template_reads_audit_before_store_access(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self.service.terminal_template_store = None
        self_outer = self

        class FakeTerminalTemplateStore:
            def list_imported(inner_self):
                events = self_outer.service.authorization_audit_store.events
                calls.append("list_imported")
                self_outer.assertTrue(events)
                self_outer.assertEqual(events[-1]["action"], "terminal_templates.read")
                self_outer.assertEqual(events[-1]["decision"], "allow")
                return []

            def events(inner_self, template_id):
                events = self_outer.service.authorization_audit_store.events
                calls.append(("events", template_id))
                self_outer.assertTrue(events)
                self_outer.assertEqual(events[-1]["action"], "terminal_templates.read")
                self_outer.assertEqual(events[-1]["decision"], "allow")
                return [{"event": "reviewed"}]

        self.service.terminal_template_store = FakeTerminalTemplateStore()
        path = "/api/terminal/templates"
        request = Request(
            self.base + path,
            headers=self.headers("GET", path, "owner"),
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("templates", json.loads(response.read()))
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "terminal_template_collection")
        self.assertFalse(event["details"]["resource_owner_verified"])

        event_path = "/api/terminal/templates/custom-safe-template/events"
        request = Request(
            self.base + event_path,
            headers=self.headers("GET", event_path, "owner"),
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read())["events"], [{"event": "reviewed"}])
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "terminal_template")
        self.assertEqual(event["resource_id"], "custom-safe-template")
        self.assertEqual(event["decision"], "allow")
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(calls, ["list_imported", ("events", "custom-safe-template")])

    def test_oidc_terminal_template_reads_fail_closed_when_audit_store_is_unavailable(self):
        self.edge_sessions.platform_role = "owner"
        calls = []

        class FakeTerminalTemplateStore:
            def list_imported(inner_self):
                calls.append("list_imported")
                return []

            def events(inner_self, template_id):
                calls.append(("events", template_id))
                return []

        self.service.terminal_template_store = FakeTerminalTemplateStore()
        self.service.authorization_audit_store.fail_writes = True
        for path in (
            "/api/terminal/templates",
            "/api/terminal/templates/custom-safe-template/events",
        ):
            request = Request(
                self.base + path,
                headers=self.headers("GET", path, "owner"),
            )
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
        self.assertEqual(calls, [])

    def test_oidc_terminal_template_read_denials_are_audited(self):
        path = "/api/terminal/templates"
        request = Request(
            self.base + path,
            headers=self.headers("GET", path, "member"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 403)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "terminal_templates.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "role.insufficient")

        request = Request(self.base + path)
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "anonymous")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "session.required")

    def test_oidc_document_workflow_reads_fail_closed_without_tenant_owner_binding(self):
        self.edge_sessions.platform_role = "owner"
        calls = []

        class FakeDocumentWorkflow:
            def list_grants(inner_self, project_id=None):
                calls.append(("list_grants", project_id))
                return [{"grant_id": "must-not-be-read"}]

            def inspect_target(inner_self, project_id, relative_path):
                calls.append(("inspect_target", project_id, relative_path))
                return {"path": relative_path}

            def get_proposal(inner_self, proposal_id):
                calls.append(("get_proposal", proposal_id))
                return {"proposal_id": proposal_id}

        self.service.document_workflow_store = FakeDocumentWorkflow()
        project_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        proposal_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        cases = (
            ("/api/document-workflow/grants?project_id=" + project_id,
             "/api/document-workflow/grants", "document_workflow_grant_collection"),
            ("/api/document-workflow/target?project_id=" + project_id + "&path=docs%2FREADME.md",
             "/api/document-workflow/target", "document_workflow_target"),
            ("/api/document-workflow/proposals/" + proposal_id,
             "/api/document-workflow/proposals/" + proposal_id, "document_workflow_proposal"),
        )
        for url_path, signed_path, expected_kind in cases:
            request = Request(
                self.base + url_path,
                headers=self.headers("GET", signed_path, "owner"),
            )
            with self.subTest(path=signed_path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], "document_workflow.read")
            self.assertEqual(event["decision"], "deny")
            self.assertEqual(event["reason_code"], "resource.tenant_owner_unverified")
            self.assertEqual(event["resource_kind"], expected_kind)
            self.assertEqual(event["route_template"], (
                "/api/document-workflow/proposals/{proposal_id}"
                if expected_kind == "document_workflow_proposal" else signed_path
            ))
            self.assertEqual(event["details"]["capability"], "document_workflow.read")
            self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(calls, [])

    def test_oidc_local_project_reads_fail_closed_without_tenant_owner_binding(self):
        self.edge_sessions.platform_role = "owner"
        calls = []

        class FakeLocalProjectRegistry:
            def reload(inner_self):
                calls.append(("reload",))

            def list_projects(inner_self):
                calls.append(("list_projects",))
                return [{"project_id": "must-not-be-read"}]

            def list_roots(inner_self):
                calls.append(("list_roots",))
                return [{"root_id": "must-not-be-read"}]

            def get_project(inner_self, project_id):
                calls.append(("get_project", project_id))
                return {"project_id": project_id}

        self.service.local_project_registry = FakeLocalProjectRegistry()
        project_id = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
        cases = (
            ("/api/local-projects", "local_project_collection"),
            ("/api/local-projects/roots", "local_project_roots"),
            ("/api/local-projects/" + project_id, "local_project"),
        )
        for path, expected_kind in cases:
            request = Request(
                self.base + path,
                headers=self.headers("GET", path, "owner"),
            )
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], "local_projects.read")
            self.assertEqual(event["decision"], "deny")
            self.assertEqual(event["reason_code"], "resource.tenant_owner_unverified")
            self.assertEqual(event["resource_kind"], expected_kind)
            self.assertEqual(event["details"]["capability"], "local_projects.read")
            self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(calls, [])

    def test_oidc_local_project_read_fails_closed_when_audit_store_is_unavailable(self):
        self.edge_sessions.platform_role = "owner"
        calls = []

        class FakeLocalProjectRegistry:
            def reload(inner_self):
                calls.append(("reload",))

        self.service.local_project_registry = FakeLocalProjectRegistry()
        self.service.authorization_audit_store.fail_writes = True
        path = "/api/local-projects"
        request = Request(
            self.base + path,
            headers=self.headers("GET", path, "owner"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(calls, [])

    def test_oidc_document_workflow_read_fails_closed_when_audit_store_is_unavailable(self):
        self.edge_sessions.platform_role = "owner"
        calls = []

        class FakeDocumentWorkflow:
            def list_grants(inner_self, project_id=None):
                calls.append(project_id)
                return []

        self.service.document_workflow_store = FakeDocumentWorkflow()
        self.service.authorization_audit_store.fail_writes = True
        path = "/api/document-workflow/grants"
        request = Request(
            self.base + path,
            headers=self.headers("GET", path, "owner"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(calls, [])

    def test_oidc_document_workflow_read_denial_is_audited_for_non_owner(self):
        path = "/api/document-workflow/grants"
        request = Request(
            self.base + path,
            headers=self.headers("GET", path, "member"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 403)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "document_workflow.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "role.insufficient")
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_oidc_document_workflow_anonymous_read_denial_is_audited(self):
        path = "/api/document-workflow/grants"
        request = Request(self.base + path)
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "anonymous")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "session.required")
        self.assertEqual(event["action"], "document_workflow.read")

    def test_member_cannot_read_cloud_runner_status_inventory_or_details(self):
        for path in (
            "/api/cloud-runners/status",
            "/api/cloud-runners",
            "/api/cloud-runners/runner-123",
        ):
            request = Request(
                self.base + path,
                headers=self.headers("GET", path, "member"),
            )
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 403)
            finally:
                caught.exception.close()
        denied = [
            event for event in self.service.authorization_audit_store.events
            if event["action"] == "cloud_runners.read" and event["decision"] == "deny"
        ]
        self.assertEqual(len(denied), 3)
        self.assertTrue(all(event["details"]["capability"] == "cloud_runners.read" for event in denied))

    def test_oidc_runner_drain_and_enable_audit_before_registry_mutation(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self_outer = self

        class FakeRunnerRegistry:
            def drain(inner_self, worker_id):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "runner_registry.drain")
                self_outer.assertEqual(event["decision"], "allow")
                calls.append(("drain", worker_id))
                return {"worker_id": worker_id, "state": "draining"}

            def enable(inner_self, worker_id):
                event = self_outer.service.authorization_audit_store.events[-1]
                self_outer.assertEqual(event["action"], "runner_registry.enable")
                self_outer.assertEqual(event["decision"], "allow")
                calls.append(("enable", worker_id))
                return {"worker_id": worker_id, "state": "enabled"}

        self.service.runner_registry = FakeRunnerRegistry()
        for operation in ("drain", "enable"):
            path = "/api/runners/worker-123/" + operation
            request = Request(
                self.base + path, data=b"{}", method="POST",
                headers={**self.headers("POST", path, "owner", include_csrf=True),
                         "Content-Type": "application/json"},
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read())["runner"]["worker_id"], "worker-123")
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["resource_kind"], "runner_registry_entry")
            self.assertEqual(event["resource_id"], "worker-123")
            self.assertEqual(event["action"], "runner_registry." + operation)
            self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(calls, [("drain", "worker-123"), ("enable", "worker-123")])


    def test_oidc_runner_registry_write_denial_and_audit_outage_fail_closed(self):
        self.service.runner_registry = type(
            "FakeRunnerRegistry", (),
            {"drain": lambda inner_self, worker_id: self.fail("runner registry mutated without audit")}
        )()
        path = "/api/runners/worker-123/drain"
        self.edge_sessions.platform_role = "member"
        request = Request(
            self.base + path, data=b"{}", method="POST",
            headers={**self.headers("POST", path, "member", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 403)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "runner_registry.drain")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "role.insufficient")

        self.edge_sessions.platform_role = "owner"
        self.service.authorization_audit_store.fail_writes = True
        request = Request(
            self.base + path, data=b"{}", method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()


    def test_oidc_cloud_runner_create_audit_precedes_provider_service_call(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self_outer = self
        class FakeGateStore:
            def status(inner_self, readiness):
                return {"cloud_provisioning": {"effective_enabled": True}}
        self.service.infrastructure_gate_store = FakeGateStore()
        handler = self.server.RequestHandlerClass
        handler.control_status = lambda inner_self: {
            "provisioning_enabled": True,
            "owner_approved": True,
            "providers": {"linux": {"ready": True}},
            "provider_budget_gates": {"linux": "PASS"},
            "circuit_breaker_tripped": False,
        }
        def create(payload, idempotency_key):
            event = self_outer.service.authorization_audit_store.events[-1]
            self_outer.assertEqual(event["action"], "cloud_runners.create")
            self_outer.assertEqual(event["decision"], "allow")
            calls.append((payload, idempotency_key))
            return {"id": "runner-created"}, True
        self.service.create = create
        path = "/api/cloud-runners"
        request = Request(
            self.base + path, data=b'{"target_os":"linux"}', method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "cloud-runner-audit-01"},
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 202)
            self.assertEqual(json.loads(response.read())["id"], "runner-created")
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "cloud_runner_collection")
        self.assertEqual(event["resource_id"], "new")
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(len(calls), 1)


    def test_oidc_cloud_runner_create_gate_denial_and_audit_outage_prevent_provider_call(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self.service.create = lambda *args: calls.append(args) or ({"id": "unexpected"}, True)
        handler = self.server.RequestHandlerClass
        handler.control_status = lambda inner_self: {
            "provisioning_enabled": False,
            "owner_approved": False,
            "providers": {"linux": {"ready": False}},
            "provider_budget_gates": {"linux": "UNKNOWN"},
            "circuit_breaker_tripped": False,
        }
        path = "/api/cloud-runners"
        request = Request(
            self.base + path, data=b'{"target_os":"linux"}', method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "cloud_runners.create")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "provisioning.gate_not_ready")
        self.assertEqual(calls, [])

        self.service.authorization_audit_store.fail_writes = True
        handler.control_status = lambda inner_self: {
            "provisioning_enabled": True,
            "owner_approved": True,
            "providers": {"linux": {"ready": True}},
            "provider_budget_gates": {"linux": "PASS"},
            "circuit_breaker_tripped": False,
        }
        self.service.infrastructure_gate_store = type(
            "GateStore", (), {"status": lambda inner_self, readiness: {"cloud_provisioning": {"effective_enabled": True}}}
        )()
        request = Request(
            self.base + path, data=b'{"target_os":"linux"}', method="POST",
            headers={**self.headers("POST", path, "owner", include_csrf=True),
                     "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(calls, [])


    def test_oidc_cloud_runner_termination_audit_precedes_service_call(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        self_outer = self
        def terminate(runner_id):
            event = self_outer.service.authorization_audit_store.events[-1]
            self_outer.assertEqual(event["action"], "cloud_runners.terminate")
            self_outer.assertEqual(event["decision"], "allow")
            calls.append(runner_id)
            return {"id": runner_id, "terminated": True}
        self.service.terminate = terminate
        path = "/api/cloud-runners/runner-123"
        request = Request(
            self.base + path, method="DELETE",
            headers=self.headers("DELETE", path, "owner", include_csrf=True),
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertTrue(json.loads(response.read())["terminated"])
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "cloud_runner")
        self.assertEqual(event["resource_id"], "runner-123")
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(calls, ["runner-123"])


    def test_oidc_cloud_runner_termination_denials_and_audit_outage_fail_closed(self):
        self.edge_sessions.platform_role = "member"
        calls = []
        self.service.terminate = lambda runner_id: calls.append(runner_id) or {}
        path = "/api/cloud-runners/runner-123"
        request = Request(
            self.base + path, method="DELETE",
            headers=self.headers("DELETE", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 403)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "cloud_runners.terminate")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "role.insufficient")
        self.assertEqual(calls, [])

        self.edge_sessions.platform_role = "owner"
        self.service.authorization_audit_store.fail_writes = True
        request = Request(
            self.base + path, method="DELETE",
            headers=self.headers("DELETE", path, "owner", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(calls, [])

    def test_cloud_runner_inventory_audit_precedes_service_read(self):
        self.edge_sessions.platform_role = "owner"
        calls = []
        def list_recent(limit):
            events = self.service.authorization_audit_store.events
            self.assertTrue(events)
            self.assertEqual(events[-1]["action"], "cloud_runners.read")
            self.assertEqual(events[-1]["decision"], "allow")
            calls.append(limit)
            return [{"id": "runner-owned"}]
        self.service.list_recent = list_recent
        path = "/api/cloud-runners"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read())["runners"][0]["id"], "runner-owned")
        self.assertEqual(calls, [50])
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "cloud_runner_collection")
        self.assertEqual(event["details"]["capability"], "cloud_runners.read")
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_cloud_runner_read_fails_closed_when_audit_store_is_unavailable(self):
        self.edge_sessions.platform_role = "owner"
        self.service.authorization_audit_store.fail_writes = True
        called = []
        self.service.list_recent = lambda limit: called.append(limit) or []
        path = "/api/cloud-runners"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(called, [])


    def test_oidc_platform_read_routes_audit_before_store_access(self):
        self.edge_sessions.platform_role = "owner"
        class FakeRunnerRegistry:
            def list_workers(inner_self):
                events = self.service.authorization_audit_store.events
                self.assertTrue(events)
                self.assertEqual(events[-1]["action"], "runners.read")
                self.assertEqual(events[-1]["decision"], "allow")
                return [{"worker_id": "worker-1"}]
        self.service.runner_registry = FakeRunnerRegistry()
        path = "/api/runners"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read())["runners"][0]["worker_id"], "worker-1")
        runner_event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(runner_event["resource_kind"], "runner_registry")
        self.assertFalse(runner_event["details"]["resource_owner_verified"])

        class FakeGateStore:
            def status(inner_self, readiness):
                events = self.service.authorization_audit_store.events
                self.assertTrue(events)
                self.assertEqual(events[-1]["action"], "infrastructure_gates.read")
                self.assertEqual(events[-1]["decision"], "allow")
                return {"gates": readiness}
        self.service.infrastructure_gate_store = FakeGateStore()
        path = "/api/infrastructure/gates"
        request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("gates", json.loads(response.read()))
        gate_event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(gate_event["resource_kind"], "infrastructure_gates")
        self.assertEqual(gate_event["details"]["capability"], "infrastructure_gates.read")
        self.assertFalse(gate_event["details"]["resource_owner_verified"])

    def test_oidc_platform_read_routes_audit_denials_and_fail_closed(self):
        self.service.runner_registry = type("Registry", (), {
            "list_workers": lambda inner_self: self.fail("unauthorized runner registry read")
        })()
        self.service.infrastructure_gate_store = type("GateStore", (), {
            "status": lambda inner_self, readiness: self.fail("unauthorized gate read")
        })()
        for path, action in (
            ("/api/runners", "runners.read"),
            ("/api/infrastructure/gates", "infrastructure_gates.read"),
        ):
            request = Request(self.base + path, headers=self.headers("GET", path, "member"))
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 403)
            finally:
                caught.exception.close()
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], action)
            self.assertEqual(event["decision"], "deny")

        self.edge_sessions.platform_role = "owner"
        self.service.authorization_audit_store.fail_writes = True
        for path in ("/api/runners", "/api/infrastructure/gates"):
            request = Request(self.base + path, headers=self.headers("GET", path, "owner"))
            with self.subTest(path=path), self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()

    def test_member_job_list_is_tenant_scoped_and_foreign_resources_are_hidden(self):
        request = Request(
            self.base + "/api/jobs",
            headers=self.headers("GET", "/api/jobs", "member"),
        )
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual([row["id"] for row in payload["jobs"]], [self.owned_job["id"]])

        foreign_path = "/api/jobs/" + self.foreign_job["id"]
        request = Request(
            self.base + foreign_path,
            headers=self.headers("GET", foreign_path, "member"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()


    def test_oidc_tenant_admin_cannot_cancel_foreign_tenant_job(self):
        path = "/api/jobs/" + self.foreign_job["id"] + "/cancel"
        request = Request(
            self.base + path, data=b"", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(self.jobs.get(self.foreign_job["id"])["state"], "queued")

    def test_oidc_member_can_cancel_own_tenant_job(self):
        self.tenant_role = "member"
        path = "/api/jobs/" + self.owned_job["id"] + "/cancel"
        request = Request(
            self.base + path, data=b"", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(payload["state"], "cancelled")
        self.assertEqual(self.jobs.get(self.owned_job["id"])["state"], "cancelled")

    def test_oidc_member_cannot_cancel_another_principals_tenant_job(self):
        self.tenant_role = "member"
        same_tenant_other_job, _ = self.jobs.create_for_tenant(
            {"repository": "owner/shared", "commit_sha": "c" * 40, "target": "test"},
            "same-tenant-other-0001", tenant_id=self.tenant_id,
            principal_id=self.other_principal_id,
        )
        path = "/api/jobs/" + same_tenant_other_job["id"] + "/cancel"
        request = Request(
            self.base + path, data=b"", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(self.jobs.get(same_tenant_other_job["id"])["state"], "queued")

    def _mark_job_failed(self, job_id):
        with self.jobs.db() as db:
            db.execute("UPDATE jobs SET state='failed' WHERE id=?", (job_id,))

    def test_oidc_member_can_retry_own_failed_job(self):
        self.tenant_role = "member"
        self._mark_job_failed(self.owned_job["id"])
        path = "/api/jobs/" + self.owned_job["id"] + "/retry"
        request = Request(
            self.base + path, data=b"", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(payload["state"], "queued")
        self.assertEqual(self.jobs.get(self.owned_job["id"])["state"], "queued")

    def test_oidc_member_cannot_retry_foreign_tenant_job(self):
        self.tenant_role = "member"
        self._mark_job_failed(self.foreign_job["id"])
        path = "/api/jobs/" + self.foreign_job["id"] + "/retry"
        request = Request(
            self.base + path, data=b"", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(self.jobs.get(self.foreign_job["id"])["state"], "failed")

    def test_oidc_member_cannot_retry_another_principals_tenant_job(self):
        self.tenant_role = "member"
        other_job, _ = self.jobs.create_for_tenant(
            {"repository": "owner/shared", "commit_sha": "c" * 40, "target": "test"},
            "same-tenant-retry-0001", tenant_id=self.tenant_id,
            principal_id=self.other_principal_id,
        )
        self._mark_job_failed(other_job["id"])
        path = "/api/jobs/" + other_job["id"] + "/retry"
        request = Request(
            self.base + path, data=b"", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(self.jobs.get(other_job["id"])["state"], "failed")

    def test_oidc_tenant_admin_can_retry_tenant_shared_failed_job(self):
        self.tenant_role = "tenant_admin"
        other_job, _ = self.jobs.create_for_tenant(
            {"repository": "owner/shared", "commit_sha": "d" * 40, "target": "test"},
            "tenant-admin-retry-01", tenant_id=self.tenant_id,
            principal_id=self.other_principal_id,
        )
        self._mark_job_failed(other_job["id"])
        path = "/api/jobs/" + other_job["id"] + "/retry"
        request = Request(
            self.base + path, data=b"", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(payload["state"], "queued")
        self.assertEqual(self.jobs.get(other_job["id"])["state"], "queued")

    def test_oidc_viewer_cannot_retry_failed_job(self):
        self.tenant_role = "viewer"
        self._mark_job_failed(self.owned_job["id"])
        path = "/api/jobs/" + self.owned_job["id"] + "/retry"
        request = Request(
            self.base + path, data=b"", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(self.jobs.get(self.owned_job["id"])["state"], "failed")

    def test_oidc_member_can_submit_job_scoped_to_verified_tenant(self):
        self.tenant_role = "member"
        path = "/api/jobs"
        payload = {
            "repository": "owner/private",
            "commit_sha": "c" * 40,
            "target": "test",
        }
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-job-0001"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read())
            self.assertEqual(response.status, 202)
        job = self.jobs.get(result["id"])
        self.assertEqual(job["owner_kind"], "tenant")
        self.assertEqual(job["tenant_id"], self.tenant_id)
        self.assertEqual(job["principal_id"], self.principal_id)
        with self.jobs.db() as db:
            event = db.execute(
                "SELECT detail FROM job_events WHERE job_id=? ORDER BY id DESC LIMIT 1",
                (result["id"],),
            ).fetchone()
        detail = json.loads(event["detail"])
        self.assertEqual(detail["actor_principal_id"], self.principal_id)
        self.assertEqual(detail["tenant_id"], self.tenant_id)
        self.assertEqual(detail["issuer"], self.ISSUER)
        self.assertEqual(detail["audience"], self.AUDIENCE)
        self.assertEqual(detail["action"], "jobs.submit")
        self.assertRegex(detail["correlation_id"], r"^[0-9a-f-]{36}$")

    def test_oidc_job_submission_audits_allow_before_job_store_mutation(self):
        path = "/api/jobs"
        payload = {
            "repository": "owner/private",
            "commit_sha": "a" * 40,
            "target": "test",
        }
        original_create = self.jobs.create
        calls = []

        def audited_create(*args, **kwargs):
            events = self.service.authorization_audit_store.events
            self.assertTrue(events)
            event = events[-1]
            self.assertEqual(event["resource_kind"], "job_submission")
            self.assertEqual(event["action"], "jobs.submit")
            self.assertEqual(event["details"]["capability"], "jobs.submit")
            self.assertEqual(event["decision"], "allow")
            self.assertEqual(event["reason_code"], "capability.granted")
            self.assertEqual(event["route_template"], "/api/jobs")
            self.assertEqual(event["tenant_id"], self.tenant_id)
            self.assertTrue(event["details"]["resource_owner_verified"])
            calls.append(event)
            return original_create(*args, **kwargs)

        self.jobs.create = audited_create
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-audit-allow-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 202)
            result = json.loads(response.read())
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.jobs.get(result["id"])["tenant_id"], self.tenant_id)

    def test_oidc_job_submission_denial_is_audited_before_no_job_write(self):
        self.service.tenant_repository_grant_store.allow = False
        path = "/api/jobs"
        payload = {
            "repository": "other/private",
            "commit_sha": "b" * 40,
            "target": "test",
        }
        original_create = self.jobs.create
        calls = []

        def counted_create(*args, **kwargs):
            calls.append(True)
            return original_create(*args, **kwargs)

        self.jobs.create = counted_create
        before = len(self.jobs.list_recent())
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-audit-deny-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["resource_kind"], "job_submission")
        self.assertEqual(event["action"], "jobs.submit")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "grant.not_found")
        self.assertEqual(event["details"]["http_status"], 404)
        self.assertFalse(event["details"]["resource_owner_verified"])
        self.assertEqual(calls, [])
        self.assertEqual(len(self.jobs.list_recent()), before)

    def test_oidc_job_submission_audit_outage_fails_closed_before_job_write(self):
        path = "/api/jobs"
        payload = {
            "repository": "owner/private",
            "commit_sha": "c" * 40,
            "target": "test",
        }
        original_create = self.jobs.create
        calls = []

        def counted_create(*args, **kwargs):
            calls.append(True)
            return original_create(*args, **kwargs)

        self.jobs.create = counted_create
        self.service.authorization_audit_store.fail_writes = True
        before = len(self.jobs.list_recent())
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-audit-outage-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(calls, [])
        self.assertEqual(len(self.jobs.list_recent()), before)

    def test_oidc_job_submission_replay_is_idempotent_within_tenant(self):
        path = "/api/jobs"
        payload = {
            "repository": "owner/private",
            "commit_sha": "9" * 40,
            "target": "test",
        }
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-replay-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with urlopen(request, timeout=5) as response:
            first = json.loads(response.read())
            self.assertEqual(response.status, 202)
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-replay-01"
        replay = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with urlopen(replay, timeout=5) as response:
            second = json.loads(response.read())
            self.assertEqual(response.status, 200)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len(self.jobs.list_recent()), 3)

    def test_oidc_job_submission_fails_closed_without_tenant_repository_resolver(self):
        del self.service.repository_identity_resolver
        path = "/api/jobs"
        payload = {
            "repository": "owner/private",
            "commit_sha": "8" * 40,
            "target": "test",
        }
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-no-map-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), 2)

    def test_oidc_job_submission_rejects_unresolved_commit(self):
        self.service.repository_commit_resolver = lambda repository, commit_sha: None
        path = "/api/jobs"
        payload = {
            "repository": "owner/private",
            "commit_sha": "7" * 40,
            "target": "test",
        }
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-bad-sha-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), 2)

    def test_oidc_viewer_cannot_submit_job(self):
        self.tenant_role = "viewer"
        path = "/api/jobs"
        payload = {
            "repository": "owner/private",
            "commit_sha": "d" * 40,
            "target": "test",
        }
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-viewer-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), 2)

    def test_oidc_job_submission_requires_tenant_repository_authority(self):
        self.service.tenant_repository_grant_store.allow = False
        path = "/api/jobs"
        payload = {
            "repository": "other/private",
            "commit_sha": "e" * 40,
            "target": "test",
        }
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-denied-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), 2)

    def test_oidc_job_submission_rejects_request_tenant_override(self):
        path = "/api/jobs"
        payload = {
            "repository": "owner/private",
            "commit_sha": "f" * 40,
            "target": "test",
            "tenant_id": self.other_tenant_id,
        }
        headers = self.headers("POST", path, "member", include_csrf=True)
        headers["Idempotency-Key"] = "tenant-submit-forged-01"
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST", headers=headers,
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 400)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), 2)

    def test_oidc_job_mutations_other_than_cancel_fail_closed(self):
        path = "/api/jobs"
        request = Request(
            self.base + path, data=b"{}", method="POST",
            headers=self.headers("POST", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 400)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), 2)

    def test_oidc_preview_reads_are_scoped_to_tenant_owned_parent_job(self):
        runtime_id = "66666666-6666-4666-8666-666666666666"

        class FakePreviews:
            def __init__(self):
                self.list_calls = []
                self.status_calls = []
                self.content_calls = []
                self.audit_before_calls = []

            def _assert_audited(self):
                events = self_outer.service.authorization_audit_store.events
                self.audit_before_calls.append(bool(
                    events and events[-1]["action"] == "previews.read"
                    and events[-1]["decision"] == "allow"
                ))

            def list_for_job(self, job_id):
                self._assert_audited()
                self.list_calls.append(job_id)
                return [{"runtime_id": runtime_id, "job_id": job_id, "state": "running"}]

            def status(self, requested_runtime_id, job_id):
                self._assert_audited()
                self.status_calls.append((requested_runtime_id, job_id))
                return {"runtime_id": requested_runtime_id, "job_id": job_id, "state": "running"}

            def get_content(self, requested_runtime_id, job_id, relative_path):
                self._assert_audited()
                self.content_calls.append((requested_runtime_id, job_id, relative_path))
                return 200, "text/html", b"owned preview"

        self_outer = self
        fake = FakePreviews()
        self.service.preview_manager = fake
        with self.jobs.db() as db:
            db.execute(
                "UPDATE jobs SET state='succeeded', last_worker='worker-owned' WHERE id=?",
                (self.owned_job["id"],),
            )

        owned_list_path = "/api/jobs/" + self.owned_job["id"] + "/previews"
        request = Request(
            self.base + owned_list_path,
            headers=self.headers("GET", owned_list_path, "member"),
        )
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(payload["previews"][0]["job_id"], self.owned_job["id"])

        owned_status_path = owned_list_path + "/" + runtime_id
        request = Request(
            self.base + owned_status_path,
            headers=self.headers("GET", owned_status_path, "member"),
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(json.loads(response.read())["state"], "running")

        owned_content_path = owned_status_path + "/content/index.html"
        request = Request(
            self.base + owned_content_path,
            headers=self.headers("GET", owned_content_path, "member"),
        )
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(payload["content_type"], "text/html")
            self.assertEqual(
                __import__("base64").b64decode(payload["body_base64"]),
                b"owned preview",
            )

        foreign_path = "/api/jobs/" + self.foreign_job["id"] + "/previews"
        request = Request(
            self.base + foreign_path,
            headers=self.headers("GET", foreign_path, "member"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()

        foreign_status_path = foreign_path + "/" + runtime_id
        request = Request(
            self.base + foreign_status_path,
            headers=self.headers("GET", foreign_status_path, "member"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()

        self.assertEqual(fake.list_calls, [self.owned_job["id"]])
        self.assertEqual(fake.status_calls, [(runtime_id, self.owned_job["id"])])
        self.assertEqual(
            fake.content_calls,
            [(runtime_id, self.owned_job["id"], "index.html")],
        )
        self.assertEqual(fake.audit_before_calls, [True, True, True])
        preview_events = [
            event for event in self.service.authorization_audit_store.events
            if event["action"] == "previews.read"
        ]
        self.assertEqual(
            [event["decision"] for event in preview_events],
            ["allow", "allow", "allow", "deny", "deny"],
        )
        self.assertTrue(all(
            event["details"]["capability"] == "previews.read"
            for event in preview_events
        ))
        self.assertTrue(all(
            event["details"]["resource_owner_verified"]
            for event in preview_events[:3]
        ))
        self.assertTrue(all(
            not event["details"]["resource_owner_verified"]
            for event in preview_events[3:]
        ))

    def test_oidc_preview_reads_recheck_membership_after_parent_lookup(self):
        runtime_id = "66666666-6666-4666-8666-666666666666"
        with self.jobs.db() as db:
            db.execute(
                "UPDATE jobs SET state='succeeded', last_worker='worker-owned' WHERE id=?",
                (self.owned_job["id"],),
            )

        class FakePreviews:
            def __init__(inner_self):
                inner_self.calls = []

            def list_for_job(inner_self, job_id):
                inner_self.calls.append(("list", job_id))
                return []

            def status(inner_self, requested_runtime_id, job_id):
                inner_self.calls.append(("status", requested_runtime_id, job_id))
                return {"state": "running"}

            def get_content(inner_self, requested_runtime_id, job_id, relative_path):
                inner_self.calls.append(("content", requested_runtime_id, job_id, relative_path))
                return 200, "text/html", b"preview"

        fake = FakePreviews()
        self.service.preview_manager = fake
        cases = (
            ("previews", "/api/jobs/{job_id}/previews"),
            ("previews/" + runtime_id, "/api/jobs/{job_id}/previews/{runtime_id}"),
            ("previews/" + runtime_id + "/content/index.html",
             "/api/jobs/{job_id}/previews/{runtime_id}"),
        )
        for suffix, route_template in cases:
            with self.subTest(route=suffix):
                self.edge_sessions.active = True
                self.edge_sessions.get_calls = 0
                original_get_for_owner = self.jobs.get_for_owner

                def lookup_then_revoke(job_id, owner):
                    row = original_get_for_owner(job_id, owner)
                    self.edge_sessions.active = False
                    return row

                self.jobs.get_for_owner = lookup_then_revoke
                fake.calls.clear()
                path = "/api/jobs/" + self.owned_job["id"] + "/" + suffix
                request = Request(
                    self.base + path,
                    headers=self.headers("GET", path, "member"),
                )
                try:
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(request, timeout=5)
                    try:
                        self.assertEqual(caught.exception.code, 401)
                    finally:
                        caught.exception.close()
                    self.assertEqual(fake.calls, [])
                    event = self.service.authorization_audit_store.events[-1]
                    self.assertEqual(event["action"], "previews.read")
                    self.assertEqual(event["decision"], "deny")
                    self.assertEqual(
                        event["reason_code"],
                        "session.revoked_or_membership_changed",
                    )
                    self.assertEqual(event["route_template"], route_template)
                    self.assertEqual(event["details"]["http_status"], 401)
                    self.assertFalse(event["details"]["resource_owner_verified"])
                finally:
                    self.jobs.get_for_owner = original_get_for_owner
                    self.edge_sessions.active = True

    def test_oidc_preview_reads_fail_closed_when_revalidation_store_is_unavailable(self):
        runtime_id = "66666666-6666-4666-8666-666666666666"
        with self.jobs.db() as db:
            db.execute(
                "UPDATE jobs SET state='succeeded', last_worker='worker-owned' WHERE id=?",
                (self.owned_job["id"],),
            )

        class FakePreviews:
            def __init__(inner_self):
                inner_self.calls = []

            def list_for_job(inner_self, job_id):
                inner_self.calls.append(("list", job_id))
                return []

            def status(inner_self, requested_runtime_id, job_id):
                inner_self.calls.append(("status", requested_runtime_id, job_id))
                return {"state": "running"}

            def get_content(inner_self, requested_runtime_id, job_id, relative_path):
                inner_self.calls.append(("content", requested_runtime_id, job_id, relative_path))
                return 200, "text/html", b"preview"

        fake = FakePreviews()
        self.service.preview_manager = fake
        cases = (
            ("previews", "/api/jobs/{job_id}/previews"),
            ("previews/" + runtime_id, "/api/jobs/{job_id}/previews/{runtime_id}"),
            ("previews/" + runtime_id + "/content/index.html",
             "/api/jobs/{job_id}/previews/{runtime_id}"),
        )
        for suffix, route_template in cases:
            with self.subTest(route=suffix):
                self.edge_sessions.active = True
                self.edge_sessions.get_calls = 0
                self.edge_sessions.fail_on_second_read = True
                fake.calls.clear()
                path = "/api/jobs/" + self.owned_job["id"] + "/" + suffix
                request = Request(
                    self.base + path,
                    headers=self.headers("GET", path, "member"),
                )
                try:
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(request, timeout=5)
                    try:
                        self.assertEqual(caught.exception.code, 503)
                    finally:
                        caught.exception.close()
                    self.assertEqual(fake.calls, [])
                    event = self.service.authorization_audit_store.events[-1]
                    self.assertEqual(event["action"], "previews.read")
                    self.assertEqual(event["decision"], "deny")
                    self.assertEqual(
                        event["reason_code"],
                        "authorization.session_store_unavailable",
                    )
                    self.assertEqual(event["route_template"], route_template)
                    self.assertEqual(event["details"]["http_status"], 503)
                    self.assertFalse(event["details"]["resource_owner_verified"])
                finally:
                    self.edge_sessions.fail_on_second_read = False
                    self.edge_sessions.active = True

    def test_oidc_preview_stop_is_tenant_scoped_and_audited_before_side_effect(self):
        runtime_id = "77777777-7777-4777-8777-777777777777"
        self_outer = self

        class FakePreviews:
            def __init__(self):
                self.stop_calls = []
                self.audit_before_calls = []

            def stop(self, requested_runtime_id, job_id):
                events = self_outer.service.authorization_audit_store.events
                latest = events[-1] if events else None
                self.audit_before_calls.append(bool(
                    latest
                    and latest["action"] == "previews.stop"
                    and latest["decision"] == "allow"
                    and latest["details"]["resource_owner_verified"] is True
                ))
                self.stop_calls.append((requested_runtime_id, job_id))
                return {
                    "runtime_id": requested_runtime_id,
                    "job_id": job_id,
                    "state": "stopped",
                }

        fake = FakePreviews()
        self.service.preview_manager = fake

        owned_path = (
            "/api/jobs/" + self.owned_job["id"] + "/previews/" + runtime_id
        )
        request = Request(
            self.base + owned_path,
            method="DELETE",
            headers=self.headers("DELETE", owned_path, "member", include_csrf=True),
        )
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read())
            self.assertEqual(response.status, 200)
            self.assertEqual(payload["state"], "stopped")
            self.assertEqual(payload["job_id"], self.owned_job["id"])

        foreign_path = (
            "/api/jobs/" + self.foreign_job["id"] + "/previews/" + runtime_id
        )
        request = Request(
            self.base + foreign_path,
            method="DELETE",
            headers=self.headers("DELETE", foreign_path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
            self.assertEqual(
                json.loads(caught.exception.read())["error"], "preview not found"
            )
        finally:
            caught.exception.close()

        self.assertEqual(fake.stop_calls, [(runtime_id, self.owned_job["id"])])
        self.assertEqual(fake.audit_before_calls, [True])
        preview_events = [
            event for event in self.service.authorization_audit_store.events
            if event["action"] == "previews.stop"
        ]
        self.assertEqual(
            [event["decision"] for event in preview_events],
            ["allow", "deny"],
        )
        self.assertEqual(
            preview_events[0]["details"]["capability"], "previews.stop"
        )
        self.assertTrue(
            preview_events[0]["details"]["resource_owner_verified"]
        )
        self.assertFalse(
            preview_events[1]["details"]["resource_owner_verified"]
        )
        self.assertEqual(
            preview_events[1]["details"]["http_status"], 404
        )

    def test_oidc_preview_stop_fails_closed_when_session_revalidation_is_unavailable(self):
        runtime_id = "88888888-8888-4888-8888-888888888888"
        self.edge_sessions.fail_on_second_read = True
        self_outer = self

        class FakePreviews:
            def __init__(self):
                self.stop_calls = []

            def stop(self, requested_runtime_id, job_id):
                self.stop_calls.append((requested_runtime_id, job_id))
                return {"state": "stopped"}

        fake = FakePreviews()
        self.service.preview_manager = fake
        path = "/api/jobs/" + self.owned_job["id"] + "/previews/" + runtime_id
        request = Request(
            self.base + path,
            method="DELETE",
            headers=self.headers("DELETE", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()

        self.assertEqual(fake.stop_calls, [])
        preview_events = [
            event for event in self.service.authorization_audit_store.events
            if event["action"] == "previews.stop"
        ]
        self.assertEqual(len(preview_events), 1)
        self.assertEqual(preview_events[0]["decision"], "deny")
        self.assertEqual(
            preview_events[0]["reason_code"],
            "authorization.session_store_unavailable",
        )
        self.assertEqual(preview_events[0]["details"]["http_status"], 503)
        self.assertFalse(
            preview_events[0]["details"]["resource_owner_verified"]
        )

    def test_oidc_preview_stop_denies_when_membership_is_revoked_after_ingress(self):
        runtime_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        original_get_session = self.edge_sessions.get_session
        reads = {"count": 0}

        def revoke_after_ingress(session_id, issuer, audience, subject, now):
            reads["count"] += 1
            if reads["count"] == 1:
                return original_get_session(session_id, issuer, audience, subject, now)
            return None

        self.edge_sessions.get_session = revoke_after_ingress
        self_outer = self

        class FakePreviews:
            def __init__(self):
                self.stop_calls = []

            def stop(self, requested_runtime_id, job_id):
                self.stop_calls.append((requested_runtime_id, job_id))
                return {"state": "stopped"}

        fake = FakePreviews()
        self.service.preview_manager = fake
        path = "/api/jobs/" + self.owned_job["id"] + "/previews/" + runtime_id
        request = Request(
            self.base + path,
            method="DELETE",
            headers=self.headers("DELETE", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
        finally:
            caught.exception.close()

        self.assertEqual(reads["count"], 2)
        self.assertEqual(fake.stop_calls, [])
        preview_events = [
            event for event in self.service.authorization_audit_store.events
            if event["action"] == "previews.stop"
        ]
        self.assertEqual(len(preview_events), 1)
        self.assertEqual(preview_events[0]["decision"], "deny")
        self.assertEqual(
            preview_events[0]["reason_code"],
            "session.revoked_or_membership_changed",
        )
        self.assertEqual(preview_events[0]["details"]["http_status"], 401)
        self.assertFalse(
            preview_events[0]["details"]["resource_owner_verified"]
        )

    def test_oidc_preview_stop_denies_members_without_stop_capability(self):
        runtime_id = "99999999-9999-4999-8999-999999999999"
        self.tenant_role = "member"
        self_outer = self

        class FakePreviews:
            def __init__(self):
                self.stop_calls = []

            def stop(self, requested_runtime_id, job_id):
                self.stop_calls.append((requested_runtime_id, job_id))
                return {"state": "stopped"}

        fake = FakePreviews()
        self.service.preview_manager = fake
        path = "/api/jobs/" + self.owned_job["id"] + "/previews/" + runtime_id
        request = Request(
            self.base + path,
            method="DELETE",
            headers=self.headers("DELETE", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()

        self.assertEqual(fake.stop_calls, [])
        preview_events = [
            event for event in self.service.authorization_audit_store.events
            if event["action"] == "previews.stop"
        ]
        self.assertEqual(len(preview_events), 1)
        self.assertEqual(preview_events[0]["decision"], "deny")
        self.assertEqual(
            preview_events[0]["reason_code"],
            "resource.not_found_or_denied",
        )

    def test_oidc_preview_stop_fails_closed_when_authorization_audit_is_unavailable(self):
        runtime_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"

        class FakePreviews:
            def __init__(self):
                self.stop_calls = []

            def stop(self, requested_runtime_id, job_id):
                self.stop_calls.append((requested_runtime_id, job_id))
                return {"state": "stopped"}

        fake = FakePreviews()
        self.service.preview_manager = fake
        self.service.authorization_audit_store = None
        path = "/api/jobs/" + self.owned_job["id"] + "/previews/" + runtime_id
        request = Request(
            self.base + path,
            method="DELETE",
            headers=self.headers("DELETE", path, "member", include_csrf=True),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()

        self.assertEqual(fake.stop_calls, [])

    def test_oidc_job_reads_emit_audit_before_returning_data(self):
        cases = [
            ("/api/jobs", "GET", "job_collection"),
            ("/api/jobs/" + self.owned_job["id"], "GET", "job"),
            ("/api/jobs/" + self.owned_job["id"] + "/logs", "GET", "job"),
        ]
        for path, method, resource_kind in cases:
            before = len(self.service.authorization_audit_store.events)
            request = Request(
                self.base + path,
                headers=self.headers(method, path, "member"),
            )
            with self.subTest(path=path), urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                response.read()
            self.assertEqual(len(self.service.authorization_audit_store.events), before + 1)
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["action"], "jobs.read")
            self.assertEqual(event["decision"], "allow")
            self.assertEqual(event["resource_kind"], resource_kind)
            self.assertEqual(event["details"]["capability"], "jobs.read")
            self.assertTrue(event["details"]["resource_owner_verified"])

    def test_member_job_logs_require_tenant_owned_parent_job(self):
        foreign_path = "/api/jobs/" + self.foreign_job["id"] + "/logs"
        request = Request(
            self.base + foreign_path,
            headers=self.headers("GET", foreign_path, "member"),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()


    def test_member_job_events_require_tenant_owned_parent_job(self):
        path = "/api/jobs/" + self.foreign_job["id"] + "/events"
        before = len(self.service.authorization_audit_store.events)
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
            self.assertEqual(json.loads(caught.exception.read())["error"], "job not found")
        finally:
            caught.exception.close()
        self.assertEqual(len(self.service.authorization_audit_store.events), before + 1)
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "jobs.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "resource.not_found_or_denied")
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_member_can_read_events_for_owned_job_with_audit(self):
        path = "/api/jobs/" + self.owned_job["id"] + "/events"
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            payload = json.loads(response.read())
        self.assertTrue(payload["events"])
        self.assertTrue(all("event" in row for row in payload["events"]))
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["action"], "jobs.read")
        self.assertEqual(event["decision"], "allow")
        self.assertEqual(event["route_template"], "/api/jobs/{job_id}/events")
        self.assertTrue(event["details"]["resource_owner_verified"])

    def test_oidc_job_logs_and_events_recheck_membership_after_parent_lookup(self):
        for suffix, reader_name, route_template in (
            ("logs", "logs_for_owner", "/api/jobs/{job_id}/logs"),
            ("events", "events_for_owner", "/api/jobs/{job_id}/events"),
        ):
            with self.subTest(resource=suffix):
                self.edge_sessions.active = True
                self.edge_sessions.get_calls = 0
                original_get_for_owner = self.jobs.get_for_owner
                original_reader = getattr(self.jobs, reader_name)
                reads = []

                def lookup_then_revoke(job_id, owner):
                    row = original_get_for_owner(job_id, owner)
                    # Revoke after canonical parent ownership succeeds, before
                    # the protected child-record query is allowed to run.
                    self.edge_sessions.active = False
                    return row

                setattr(self.jobs, "get_for_owner", lookup_then_revoke)
                setattr(
                    self.jobs, reader_name,
                    lambda *args: reads.append(args) or original_reader(*args),
                )
                path = "/api/jobs/" + self.owned_job["id"] + "/" + suffix
                request = Request(
                    self.base + path,
                    headers=self.headers("GET", path, "member"),
                )
                try:
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(request, timeout=5)
                    try:
                        self.assertEqual(caught.exception.code, 401)
                        self.assertEqual(
                            json.loads(caught.exception.read())["error"],
                            "authenticated dashboard session required",
                        )
                    finally:
                        caught.exception.close()

                    self.assertEqual(reads, [])
                    event = self.service.authorization_audit_store.events[-1]
                    self.assertEqual(event["action"], "jobs.read")
                    self.assertEqual(event["decision"], "deny")
                    self.assertEqual(
                        event["reason_code"],
                        "session.revoked_or_membership_changed",
                    )
                    self.assertEqual(event["route_template"], route_template)
                    self.assertEqual(event["details"]["http_status"], 401)
                    self.assertFalse(event["details"]["resource_owner_verified"])
                finally:
                    self.jobs.get_for_owner = original_get_for_owner
                    setattr(self.jobs, reader_name, original_reader)
                    self.edge_sessions.active = True

    def test_oidc_job_logs_and_events_fail_closed_when_revalidation_store_is_unavailable(self):
        for suffix, reader_name, route_template in (
            ("logs", "logs_for_owner", "/api/jobs/{job_id}/logs"),
            ("events", "events_for_owner", "/api/jobs/{job_id}/events"),
        ):
            with self.subTest(resource=suffix):
                self.edge_sessions.active = True
                self.edge_sessions.get_calls = 0
                self.edge_sessions.fail_on_second_read = True
                original_reader = getattr(self.jobs, reader_name)
                reads = []
                setattr(
                    self.jobs, reader_name,
                    lambda *args: reads.append(args) or original_reader(*args),
                )
                path = "/api/jobs/" + self.owned_job["id"] + "/" + suffix
                request = Request(
                    self.base + path,
                    headers=self.headers("GET", path, "member"),
                )
                try:
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(request, timeout=5)
                    try:
                        self.assertEqual(caught.exception.code, 503)
                    finally:
                        caught.exception.close()

                    self.assertEqual(reads, [])
                    event = self.service.authorization_audit_store.events[-1]
                    self.assertEqual(event["action"], "jobs.read")
                    self.assertEqual(event["decision"], "deny")
                    self.assertEqual(
                        event["reason_code"],
                        "authorization.session_store_unavailable",
                    )
                    self.assertEqual(event["route_template"], route_template)
                    self.assertEqual(event["details"]["http_status"], 503)
                    self.assertFalse(event["details"]["resource_owner_verified"])
                finally:
                    setattr(self.jobs, reader_name, original_reader)
                    self.edge_sessions.fail_on_second_read = False
                    self.edge_sessions.active = True

    def test_oidc_job_collection_and_detail_reads_revalidate_tenant_role(self):
        cases = ("collection", "detail")
        for case in cases:
            with self.subTest(route=case):
                self.tenant_role = "tenant_admin"
                self.edge_sessions.active = True
                self.edge_sessions.get_calls = 0
                original_get_session = self.edge_sessions.get_session
                original_get_for_owner = self.jobs.get_for_owner
                original_list_for_owner = self.jobs.list_for_owner
                reads = []

                if case == "collection":
                    def get_session_then_downgrade(*args):
                        current = original_get_session(*args)
                        if self.edge_sessions.get_calls == 1:
                            # Identity was verified as tenant_admin; change the
                            # canonical membership before collection enumeration.
                            self.tenant_role = "member"
                        return current

                    self.edge_sessions.get_session = get_session_then_downgrade
                    self.jobs.list_for_owner = (
                        lambda *args: reads.append(args) or original_list_for_owner(*args)
                    )
                    path = "/api/jobs"
                    route_template = "/api/jobs"
                else:
                    def lookup_then_downgrade(job_id, owner):
                        row = original_get_for_owner(job_id, owner)
                        self.tenant_role = "member"
                        return row

                    self.jobs.get_for_owner = lookup_then_downgrade
                    path = "/api/jobs/" + self.owned_job["id"]
                    route_template = "/api/jobs/{job_id}"

                request = Request(
                    self.base + path,
                    headers=self.headers("GET", path, "member"),
                )
                try:
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(request, timeout=5)
                    try:
                        self.assertEqual(caught.exception.code, 401)
                    finally:
                        caught.exception.close()

                    self.assertEqual(reads, [])
                    event = self.service.authorization_audit_store.events[-1]
                    self.assertEqual(event["action"], "jobs.read")
                    self.assertEqual(event["decision"], "deny")
                    self.assertEqual(
                        event["reason_code"],
                        "session.revoked_or_membership_changed",
                    )
                    self.assertEqual(event["route_template"], route_template)
                    self.assertEqual(event["details"]["http_status"], 401)
                    self.assertFalse(event["details"]["resource_owner_verified"])
                finally:
                    self.edge_sessions.get_session = original_get_session
                    self.jobs.get_for_owner = original_get_for_owner
                    self.jobs.list_for_owner = original_list_for_owner
                    self.tenant_role = "tenant_admin"

    def test_oidc_job_collection_and_detail_fail_closed_when_session_store_unavailable(self):
        for case in ("collection", "detail"):
            with self.subTest(route=case):
                self.tenant_role = "tenant_admin"
                self.edge_sessions.active = True
                self.edge_sessions.get_calls = 0
                self.edge_sessions.fail_on_second_read = True
                original_get_for_owner = self.jobs.get_for_owner
                original_list_for_owner = self.jobs.list_for_owner
                reads = []
                lookups = []

                if case == "collection":
                    self.jobs.list_for_owner = (
                        lambda *args: reads.append(args) or original_list_for_owner(*args)
                    )
                    path = "/api/jobs"
                    route_template = "/api/jobs"
                else:
                    def record_parent_lookup(job_id, owner):
                        lookups.append((job_id, owner))
                        return original_get_for_owner(job_id, owner)

                    self.jobs.get_for_owner = record_parent_lookup
                    path = "/api/jobs/" + self.owned_job["id"]
                    route_template = "/api/jobs/{job_id}"

                request = Request(
                    self.base + path,
                    headers=self.headers("GET", path, "member"),
                )
                try:
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(request, timeout=5)
                    try:
                        self.assertEqual(caught.exception.code, 503)
                    finally:
                        caught.exception.close()

                    self.assertEqual(reads, [])
                    if case == "detail":
                        self.assertEqual(len(lookups), 1)
                    event = self.service.authorization_audit_store.events[-1]
                    self.assertEqual(event["action"], "jobs.read")
                    self.assertEqual(event["decision"], "deny")
                    self.assertEqual(
                        event["reason_code"],
                        "authorization.session_store_unavailable",
                    )
                    self.assertEqual(event["route_template"], route_template)
                    self.assertEqual(event["details"]["http_status"], 503)
                    self.assertFalse(event["details"]["resource_owner_verified"])
                finally:
                    self.jobs.get_for_owner = original_get_for_owner
                    self.jobs.list_for_owner = original_list_for_owner
                    self.edge_sessions.fail_on_second_read = False
                    self.tenant_role = "tenant_admin"

    def test_oidc_child_reads_reject_membership_role_change_after_parent_lookup(self):
        runtime_id = "66666666-6666-4666-8666-666666666666"
        with self.jobs.db() as db:
            db.execute(
                "UPDATE jobs SET state='succeeded', last_worker='worker-owned' WHERE id=?",
                (self.owned_job["id"],),
            )

        class FakePreviews:
            def __init__(inner_self):
                inner_self.calls = []

            def list_for_job(inner_self, job_id):
                inner_self.calls.append(("list", job_id))
                return []

            def status(inner_self, requested_runtime_id, job_id):
                inner_self.calls.append(("status", requested_runtime_id, job_id))
                return {"state": "running"}

            def get_content(inner_self, requested_runtime_id, job_id, relative_path):
                inner_self.calls.append(("content", requested_runtime_id, job_id, relative_path))
                return 200, "text/html", b"preview"

        fake = FakePreviews()
        self.service.preview_manager = fake
        cases = (
            ("logs", "/api/jobs/{job_id}/logs", "logs_for_owner", "jobs.read"),
            ("events", "/api/jobs/{job_id}/events", "events_for_owner", "jobs.read"),
            ("previews", "/api/jobs/{job_id}/previews", None, "previews.read"),
            ("previews/" + runtime_id, "/api/jobs/{job_id}/previews/{runtime_id}", None, "previews.read"),
            ("previews/" + runtime_id + "/content/index.html",
             "/api/jobs/{job_id}/previews/{runtime_id}", None, "previews.read"),
        )
        original_get_for_owner = self.jobs.get_for_owner
        for suffix, route_template, reader_name, action in cases:
            with self.subTest(route=suffix):
                self.tenant_role = "tenant_admin"
                self.edge_sessions.active = True
                self.edge_sessions.get_calls = 0
                fake.calls.clear()
                reads = []
                original_reader = getattr(self.jobs, reader_name) if reader_name else None

                def lookup_then_downgrade(job_id, owner):
                    row = original_get_for_owner(job_id, owner)
                    # The browser assertion remains unchanged, but the canonical
                    # tenant membership is downgraded after the owner lookup.
                    self.tenant_role = "member"
                    return row

                self.jobs.get_for_owner = lookup_then_downgrade
                if reader_name:
                    setattr(
                        self.jobs, reader_name,
                        lambda *args: reads.append(args) or original_reader(*args),
                    )
                path = "/api/jobs/" + self.owned_job["id"] + "/" + suffix
                request = Request(
                    self.base + path,
                    headers=self.headers("GET", path, "member"),
                )
                try:
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(request, timeout=5)
                    try:
                        self.assertEqual(caught.exception.code, 401)
                    finally:
                        caught.exception.close()

                    self.assertEqual(reads, [])
                    self.assertEqual(fake.calls, [])
                    event = self.service.authorization_audit_store.events[-1]
                    self.assertEqual(event["action"], action)
                    self.assertEqual(event["decision"], "deny")
                    self.assertEqual(
                        event["reason_code"],
                        "session.revoked_or_membership_changed",
                    )
                    self.assertEqual(event["route_template"], route_template)
                    self.assertEqual(event["details"]["http_status"], 401)
                    self.assertFalse(event["details"]["resource_owner_verified"])
                finally:
                    self.jobs.get_for_owner = original_get_for_owner
                    if reader_name:
                        setattr(self.jobs, reader_name, original_reader)
                    self.tenant_role = "tenant_admin"

    def test_member_job_event_read_fails_closed_when_authorization_audit_is_unavailable(self):
        path = "/api/jobs/" + self.owned_job["id"] + "/events"
        original = self.jobs.events_for_owner
        reads = []
        self.jobs.events_for_owner = lambda *args: reads.append(args) or original(*args)
        self.service.authorization_audit_store.fail_writes = True
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(reads, [])

    def test_oidc_artifact_download_denies_foreign_parent_before_open(self):
        artifact_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        class FakeArtifacts:
            def __init__(self):
                self.open_calls = 0
            def get_for_owner(self, requested_id, owner):
                self.asserted_id = requested_id
                return {"id": requested_id, "job_id": self_outer.foreign_job["id"],
                        "name": "private.zip", "size": 7, "sha256": "b" * 64}, None
            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                return ({"id": requested_id, "job_id": self_outer.foreign_job["id"],
                         "name": "private.zip", "size": 7, "sha256": "b" * 64},
                        io.BytesIO(b"secret"))
        self_outer = self
        fake = FakeArtifacts()
        self.service.artifact_store = fake
        path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(fake.open_calls, 0)


    def test_oidc_artifact_download_rechecks_membership_after_metadata_before_open(self):
        artifact_id = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
        payload = b"membership-revoked-before-open"
        metadata = {
            "id": artifact_id, "job_id": self.owned_job["id"], "name": "owned.zip",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
        }
        self_outer = self

        class RevokingArtifacts:
            def __init__(self):
                self.open_calls = 0
                self.get_calls = 0

            def get_for_owner(self, requested_id, owner):
                self.get_calls += 1
                self_outer.edge_sessions.active = False
                return metadata, None

            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                return metadata, io.BytesIO(payload)

        fake = RevokingArtifacts()
        self.service.artifact_store = fake
        original_state = self.jobs.get(self.owned_job["id"])["state"]
        path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))

        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
            self.assertEqual(
                json.loads(caught.exception.read())["error"],
                "authenticated dashboard session required",
            )
        finally:
            caught.exception.close()

        self.assertEqual(fake.get_calls, 1)
        self.assertEqual(fake.open_calls, 0)
        self.assertEqual(self.jobs.get(self.owned_job["id"])["state"], original_state)
        denied = self.service.authorization_audit_store.events[-1]
        self.assertEqual(denied["actor_kind"], "principal")
        self.assertEqual(denied["actor_principal_id"], self.principal_id)
        self.assertEqual(denied["tenant_id"], self.tenant_id)
        self.assertEqual(denied["resource_kind"], "artifact")
        self.assertEqual(denied["resource_id"], artifact_id)
        self.assertEqual(denied["action"], "artifacts.read")
        self.assertEqual(denied["decision"], "deny")
        self.assertEqual(
            denied["reason_code"],
            "session.revoked_or_membership_changed",
        )
        self.assertEqual(denied["details"]["http_status"], 401)
        self.assertFalse(denied["details"]["resource_owner_verified"])



    def test_oidc_artifact_download_fails_closed_when_revalidation_store_unavailable(self):
        artifact_id = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
        payload = b"must-not-open-without-fresh-membership"
        metadata = {
            "id": artifact_id, "job_id": self.owned_job["id"], "name": "owned.zip",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
        }
        self.edge_sessions.fail_on_second_read = True

        class FakeArtifacts:
            def __init__(self):
                self.open_calls = 0

            def get_for_owner(self, requested_id, owner):
                return metadata, None

            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                return metadata, io.BytesIO(payload)

        fake = FakeArtifacts()
        self.service.artifact_store = fake
        path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))

        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
            self.assertEqual(
                json.loads(caught.exception.read())["error"],
                "authorization unavailable",
            )
        finally:
            caught.exception.close()

        self.assertEqual(self.edge_sessions.get_calls, 2)
        self.assertEqual(fake.open_calls, 0)
        denied = self.service.authorization_audit_store.events[-1]
        self.assertEqual(denied["actor_principal_id"], self.principal_id)
        self.assertEqual(denied["tenant_id"], self.tenant_id)
        self.assertEqual(denied["resource_kind"], "artifact")
        self.assertEqual(denied["resource_id"], artifact_id)
        self.assertEqual(denied["action"], "artifacts.read")
        self.assertEqual(denied["decision"], "deny")
        self.assertEqual(
            denied["reason_code"],
            "authorization.session_store_unavailable",
        )
        self.assertFalse(denied["details"]["resource_owner_verified"])



    def test_oidc_artifact_download_denies_when_membership_role_changes_before_open(self):
        artifact_id = "ffffffff-ffff-4fff-8fff-ffffffffffff"
        payload = b"stale-role-must-not-open"
        metadata = {
            "id": artifact_id, "job_id": self.owned_job["id"], "name": "owned.zip",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
        }
        self_outer = self

        class RoleChangingArtifacts:
            def __init__(self):
                self.open_calls = 0

            def get_for_owner(self, requested_id, owner):
                # The ingress assertion was issued under tenant_admin, then the
                # canonical membership role is downgraded before the open boundary.
                self_outer.tenant_role = "viewer"
                return metadata, None

            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                return metadata, io.BytesIO(payload)

        fake = RoleChangingArtifacts()
        self.service.artifact_store = fake
        original_state = self.jobs.get(self.owned_job["id"])["state"]
        path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))

        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 401)
            self.assertEqual(
                json.loads(caught.exception.read())["error"],
                "authenticated dashboard session required",
            )
        finally:
            caught.exception.close()

        self.assertEqual(fake.open_calls, 0)
        self.assertEqual(self.jobs.get(self.owned_job["id"])["state"], original_state)
        denied = self.service.authorization_audit_store.events[-1]
        self.assertEqual(denied["actor_principal_id"], self.principal_id)
        self.assertEqual(denied["tenant_id"], self.tenant_id)
        self.assertEqual(denied["decision"], "deny")
        self.assertEqual(
            denied["reason_code"],
            "session.revoked_or_membership_changed",
        )
        self.assertFalse(denied["details"]["resource_owner_verified"])



    def test_oidc_artifact_download_fails_closed_when_session_store_result_is_malformed(self):
        artifact_id = "abababab-abab-4bab-8bab-abababababab"
        payload = b"malformed-session-store-result"
        metadata = {
            "id": artifact_id, "job_id": self.owned_job["id"], "name": "owned.zip",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
        }
        self.edge_sessions.malformed_on_second_read = True

        class FakeArtifacts:
            def __init__(self):
                self.open_calls = 0

            def get_for_owner(self, requested_id, owner):
                return metadata, None

            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                return metadata, io.BytesIO(payload)

        fake = FakeArtifacts()
        self.service.artifact_store = fake
        path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))

        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
            self.assertEqual(
                json.loads(caught.exception.read())["error"],
                "authorization unavailable",
            )
        finally:
            caught.exception.close()

        self.assertEqual(self.edge_sessions.get_calls, 2)
        self.assertEqual(fake.open_calls, 0)
        denied = self.service.authorization_audit_store.events[-1]
        self.assertEqual(denied["actor_principal_id"], self.principal_id)
        self.assertEqual(denied["tenant_id"], self.tenant_id)
        self.assertEqual(denied["decision"], "deny")
        self.assertEqual(
            denied["reason_code"],
            "authorization.session_store_unavailable",
        )
        self.assertFalse(denied["details"]["resource_owner_verified"])


    def test_oidc_artifact_download_allows_owned_parent_job(self):
        artifact_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        class FakeArtifacts:
            def __init__(self):
                self.open_calls = 0
            def get_for_owner(self, requested_id, owner):
                return {"id": requested_id, "job_id": self_outer.owned_job["id"],
                        "name": "owned.zip", "size": 6, "sha256": "c" * 64}, None
            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                return ({"id": requested_id, "job_id": self_outer.owned_job["id"],
                         "name": "owned.zip", "size": 6, "sha256": "c" * 64},
                        io.BytesIO(b"owned!"))
        self_outer = self
        fake = FakeArtifacts()
        self.service.artifact_store = fake
        path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.read(), b"owned!")
        self.assertEqual(fake.open_calls, 1)
        self.assertEqual(self.service.authorization_audit_store.events[-1]["decision"], "allow")
        self.assertTrue(self.service.authorization_audit_store.events[-1]["details"]["resource_owner_verified"])

    def test_oidc_artifact_list_is_scoped_to_parent_job(self):
        artifact_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        self_outer = self
        class FakeArtifacts:
            def __init__(self):
                self.list_calls = []
                self.audit_before_list = []
            def list_for_owner(self, job_id, owner):
                self.list_calls.append(job_id)
                events = self_outer.service.authorization_audit_store.events
                self.audit_before_list.append(bool(events and events[-1]["decision"] == "allow"))
                return [{"id": artifact_id, "job_id": job_id, "name": "owned.zip",
                         "size": 6, "sha256": hashlib.sha256(b"owned!").hexdigest()}]
        fake = FakeArtifacts()
        self.service.artifact_store = fake

        path = "/api/jobs/" + self.owned_job["id"] + "/artifacts"
        request = Request(self.base + path, headers=self.headers("GET", path, "member"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read())["artifacts"][0]["id"], artifact_id)
        self.assertEqual(fake.list_calls, [self.owned_job["id"]])
        self.assertEqual(fake.audit_before_list, [True])
        allowed = self.service.authorization_audit_store.events[-1]
        self.assertEqual(allowed["decision"], "allow")
        self.assertEqual(allowed["action"], "artifacts.read")
        self.assertEqual(allowed["actor_kind"], "principal")
        self.assertEqual(allowed["actor_principal_id"], self.principal_id)
        self.assertEqual(allowed["tenant_id"], self.tenant_id)
        self.assertEqual(allowed["issuer"], self.ISSUER)
        self.assertEqual(allowed["audience"], self.AUDIENCE)
        self.assertTrue(allowed["details"]["resource_owner_verified"])

        foreign_path = "/api/jobs/" + self.foreign_job["id"] + "/artifacts"
        request = Request(self.base + foreign_path, headers=self.headers("GET", foreign_path, "member"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(fake.list_calls, [self.owned_job["id"]])
        denied = self.service.authorization_audit_store.events[-1]
        self.assertEqual(denied["decision"], "deny")
        self.assertEqual(denied["reason_code"], "resource.not_found_or_denied")
        self.assertFalse(denied["details"]["resource_owner_verified"])

    def test_oidc_artifact_head_and_single_range_download(self):
        artifact_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        payload = b"owned!"
        metadata = {
            "id": artifact_id, "job_id": self.owned_job["id"], "name": "owned.zip",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
        }
        self_outer = self
        class FakeArtifacts:
            def __init__(self):
                self.open_calls = 0
                self.audit_before_open = []
            def get_for_owner(self, requested_id, owner):
                return metadata, None
            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                events = self_outer.service.authorization_audit_store.events
                self.audit_before_open.append(bool(events and events[-1]["decision"] == "allow"))
                return metadata, io.BytesIO(payload)
        fake = FakeArtifacts()
        self.service.artifact_store = fake

        path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + path, method="HEAD",
                          headers=self.headers("HEAD", path, "member"))
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get("Content-Length"), str(len(payload)))
            self.assertEqual(response.headers.get("Accept-Ranges"), "bytes")
            self.assertEqual(response.read(), b"")

        request = Request(self.base + path, headers={
            **self.headers("GET", path, "member"), "Range": "bytes=1-3",
        })
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 206)
            self.assertEqual(response.headers.get("Content-Range"), "bytes 1-3/6")
            self.assertEqual(response.headers.get("Content-Length"), "3")
            self.assertEqual(response.read(), b"wne")

        request = Request(self.base + path, headers={
            **self.headers("GET", path, "member"), "Range": "bytes=0-1,3-4",
        })
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 416)
            self.assertEqual(caught.exception.headers.get("Content-Range"), "bytes */6")
        finally:
            caught.exception.close()
        self.assertEqual(fake.open_calls, 3)
        self.assertEqual(fake.audit_before_open, [True, True, True])

    def test_oidc_foreign_artifact_head_is_denied_before_open(self):
        artifact_id = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
        payload = b"secret"
        metadata = {
            "id": artifact_id, "job_id": self.foreign_job["id"], "name": "private.zip",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
        }
        class FakeArtifacts:
            def __init__(self):
                self.open_calls = 0
            def get_for_owner(self, requested_id, owner):
                return metadata, None
            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                return metadata, io.BytesIO(payload)
        fake = FakeArtifacts()
        self.service.artifact_store = fake
        path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + path, method="HEAD",
                          headers=self.headers("HEAD", path, "member"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(fake.open_calls, 0)
        self.assertEqual(self.service.authorization_audit_store.events[-1]["decision"], "deny")
        self.assertEqual(self.service.authorization_audit_store.events[-1]["http_method"], "HEAD")
        self.assertFalse(self.service.authorization_audit_store.events[-1]["details"]["resource_owner_verified"])

        # The GET path is equally non-disclosing and must be denied before
        # ArtifactStore.open can return or stream any bytes.
        request = Request(self.base + path,
                          headers=self.headers("GET", path, "member"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(fake.open_calls, 0)

    def test_oidc_artifact_routes_audit_anonymous_denials(self):
        artifact_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        paths = [
            ("/api/artifacts/" + artifact_id + "/download", "GET"),
            ("/api/artifacts/" + artifact_id + "/download", "HEAD"),
            ("/api/jobs/" + self.owned_job["id"] + "/artifacts", "GET"),
        ]
        for path, method in paths:
            request = Request(self.base + path, method=method)
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 401)
            finally:
                caught.exception.close()
            event = self.service.authorization_audit_store.events[-1]
            self.assertEqual(event["actor_kind"], "anonymous")
            self.assertEqual(event["tenant_scope"], "unresolved")
            self.assertIsNone(event["tenant_id"])
            self.assertEqual(event["decision"], "deny")
            self.assertEqual(event["reason_code"], "session.required")
            self.assertEqual(event["http_method"], method)

    def test_oidc_artifact_read_fails_closed_when_audit_write_fails(self):
        self.service.authorization_audit_store.fail_writes = True
        artifact_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        payload = b"owned!"
        metadata = {
            "id": artifact_id, "job_id": self.owned_job["id"], "name": "owned.zip",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
        }
        class FakeArtifacts:
            def __init__(self):
                self.open_calls = 0
                self.list_calls = []
            def get_for_owner(self, requested_id, owner):
                return metadata, None
            def open_for_owner(self, requested_id, owner):
                self.open_calls += 1
                return metadata, io.BytesIO(payload)
            def list_for_owner(self, job_id, owner):
                self.list_calls.append(job_id)
                return []
        fake = FakeArtifacts()
        self.service.artifact_store = fake

        download_path = "/api/artifacts/" + artifact_id + "/download"
        request = Request(self.base + download_path,
                          headers=self.headers("GET", download_path, "member"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(fake.open_calls, 0)

        list_path = "/api/jobs/" + self.owned_job["id"] + "/artifacts"
        request = Request(self.base + list_path,
                          headers=self.headers("GET", list_path, "member"))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
        self.assertEqual(fake.list_calls, [])

    def test_ipv6_bind_hosts_are_rejected_before_server_startup(self):
        for host in ("::1", "2001:db8::1"):
            with self.subTest(host=host), self.assertRaisesRegex(ValueError, "IPv6"):
                validate_server_host(host)
        self.assertEqual(validate_server_host("127.0.0.1"), "127.0.0.1")
        self.assertEqual(validate_server_host("localhost"), "localhost")




class TenantRepositoryGrantHTTPIntegrationTests(unittest.TestCase):
    """Real ephemeral HTTP + disposable SQLite coverage for tenant repository grants."""

    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"
    INSTALLATION_ID = 12345
    REPOSITORIES = {
        "owner/private": 67890,
        "other/private": 67891,
    }

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.secret = "tenant-grants-http-integration-" + ("x" * 32)
        self.principal_id = "11111111-1111-4111-8111-111111111111"
        self.tenant_id = "22222222-2222-4222-8222-222222222222"
        self.membership_id = "33333333-3333-4333-8333-333333333333"
        self.other_tenant_id = "44444444-4444-4444-8444-444444444444"
        self.subject = "verified-member@example.test"
        self.tenant_role = "tenant_admin"
        self.platform_role = "member"

        self.identity_path = str(Path(self.temp.name) / "identity.sqlite")
        self._create_identity_database()
        self.audit_store = AuthorizationAuditStore(self._connect_identity)
        self.grant_store = TenantRepositoryGrantStore(self._connect_identity, self.audit_store)

        gateway_store = RunnerStore(str(Path(self.temp.name) / "gateway.sqlite"))
        self.service = GatewayService(GatewaySettings(), gateway_store, NeverCalledProvider())
        self.jobs = JobStore(str(Path(self.temp.name) / "jobs.sqlite"))
        self.existing_job, _ = self.jobs.create_for_tenant(
            {"repository": "owner/private", "commit_sha": "a" * 40, "target": "test"},
            "grant-http-seed-job-001",
            tenant_id=self.tenant_id,
            principal_id=self.principal_id,
        )
        self.service.job_store = self.jobs
        self.service.authorization_audit_store = self.audit_store
        self.service.tenant_repository_grant_store = self.grant_store
        self.service.repository_identity_resolver = self._resolve_repository_identity
        self.service.repository_commit_resolver = (
            lambda repository, commit_sha: {"commit_sha": commit_sha}
            if repository in self.REPOSITORIES and isinstance(commit_sha, str)
            else None
        )

        outer = self
        class TestEdgeSessionStore:
            def get_session(inner_self, session_id, issuer, audience, subject, now):
                if (
                    issuer != outer.ISSUER or audience != outer.AUDIENCE
                    or subject != outer.subject
                ):
                    return None
                return {
                    "issuer": issuer,
                    "audience": audience,
                    "subject": subject,
                    "principal_id": outer.principal_id,
                    "tenant_id": outer.tenant_id,
                    "membership_id": outer.membership_id,
                    "platform_role": outer.platform_role,
                    "tenant_role": outer.tenant_role,
                }

        self.service.edge_session_store = TestEdgeSessionStore()
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(
                self.service,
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

    def _connect_identity(self):
        db = sqlite3.connect(self.identity_path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=10000")
        return db

    def _create_identity_database(self):
        now = int(time.time())
        db = sqlite3.connect(self.identity_path)
        try:
            apply_identity_migrations(db, now=now)
            db.execute(
                """INSERT INTO identity_principals
                   (principal_id,issuer,subject,status,created_at,updated_at)
                   VALUES(?,?,?,'active',?,?)""",
                (self.principal_id, self.ISSUER, self.subject, now, now),
            )
            db.execute(
                """INSERT INTO identity_tenants
                   (tenant_id,tenant_type,display_name,status,personal_owner_principal_id,created_at)
                   VALUES(?,'personal','Tenant A','active',?,?)""",
                (self.tenant_id, self.principal_id, now),
            )
            db.execute(
                """INSERT INTO identity_memberships
                   (membership_id,tenant_id,principal_id,role,status,created_at)
                   VALUES(?,?,?,'tenant_admin','active',?)""",
                (self.membership_id, self.tenant_id, self.principal_id, now),
            )
            db.commit()
            apply_authorization_audit_migrations(db, now=now + 1)
            apply_tenant_repository_grant_migrations(db, now=now + 2)
        finally:
            db.close()

    def _resolve_repository_identity(self, repository, refresh=True):
        if refresh is not True or repository not in self.REPOSITORIES:
            raise RuntimeError("repository is not installed")
        return {
            "installation_id": self.INSTALLATION_ID,
            "repository_id": self.REPOSITORIES[repository],
            "repository_full_name": repository,
            "private": True,
        }

    def headers(self, method, path, include_csrf=False, role="member"):
        session = secrets.token_urlsafe(24)
        timestamp = str(int(time.time()))
        nonce = secrets.token_urlsafe(24)
        canonical = "\n".join((
            "2", self.ISSUER, self.AUDIENCE, method, path,
            self.subject, role, session, timestamp, nonce,
        )).encode("utf-8")
        signature = hmac.new(self.secret.encode(), canonical, hashlib.sha256).hexdigest()
        result = {
            "X-DCP-Identity-Version": "2",
            "X-DCP-Issuer": self.ISSUER,
            "X-DCP-Audience": self.AUDIENCE,
            "X-DCP-User": self.subject,
            "X-DCP-Role": role,
            "X-DCP-Session": session,
            "X-DCP-Auth-Timestamp": timestamp,
            "X-DCP-Auth-Nonce": nonce,
            "X-DCP-Auth-Signature": signature,
        }
        if include_csrf:
            result["Origin"] = "https://dcp.example.test"
            result["X-CSRF-Token"] = hmac.new(
                self.secret.encode(),
                ("csrf\n" + self.subject + "\n" + session).encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
        return result

    def request_json(self, method, path, payload=None, key=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = self.headers(method, path, include_csrf=method in {"POST", "DELETE"})
        if data is not None:
            headers["Content-Type"] = "application/json"
        if key:
            headers["Idempotency-Key"] = key
        request = Request(self.base + path, data=data, method=method, headers=headers)
        with urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())

    def grant(self, repository="owner/private"):
        return self.grant_store.grant_repository(
            verified_issuer=self.ISSUER,
            verified_subject=self.subject,
            verified_audience=self.AUDIENCE,
            tenant_id=self.tenant_id,
            installation_id=self.INSTALLATION_ID,
            repository_id=self.REPOSITORIES[repository],
            repository_full_name=repository,
            actions=["jobs.submit"],
            platform_repository_verified=True,
            now=int(time.time()),
        )

    def job_payload(self, sha="c" * 40, repository="owner/private"):
        return {"repository": repository, "commit_sha": sha, "target": "test"}

    def test_http_tenant_admin_grant_list_and_revoke_uses_server_resolved_identity(self):
        path = "/api/tenants/" + self.tenant_id + "/repository-grants"
        status, created = self.request_json(
            "POST", path, {"repository": "owner/private", "actions": ["jobs.submit"]}
        )
        self.assertEqual(status, 200)
        grant = created["grant"]
        self.assertEqual(grant["installation_id"], self.INSTALLATION_ID)
        self.assertEqual(grant["repository_id"], self.REPOSITORIES["owner/private"])
        self.assertEqual(grant["repository_full_name"], "owner/private")
        self.assertEqual(grant["actions"], ["jobs.submit"])

        status, listed = self.request_json("GET", path)
        self.assertEqual(status, 200)
        self.assertEqual([row["grant_id"] for row in listed["grants"]], [grant["grant_id"]])

        revoke_path = path + "/" + grant["grant_id"]
        status, revoked = self.request_json("DELETE", revoke_path)
        self.assertEqual(status, 200)
        self.assertEqual(revoked["grant"]["status"], "revoked")
        self.assertEqual(revoked["grant"]["grant_version"], 2)

    def test_http_grant_rejects_forged_tenant_principal_installation_and_repository_ids(self):
        path = "/api/tenants/" + self.tenant_id + "/repository-grants"
        payload = {
            "repository": "owner/private",
            "actions": ["jobs.submit"],
            "tenant_id": self.other_tenant_id,
            "principal_id": "99999999-9999-4999-8999-999999999999",
            "installation_id": 999999,
            "repository_id": 999999,
            "grantor": "forged",
        }
        request = Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True), "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 400)
        finally:
            caught.exception.close()
        self.assertEqual(
            self.grant_store.list_for_tenant(
                verified_issuer=self.ISSUER, verified_subject=self.subject,
                verified_audience=self.AUDIENCE, tenant_id=self.tenant_id,
                now=int(time.time()),
            ),
            [],
        )

    def test_http_grant_is_non_disclosing_across_tenants(self):
        path = "/api/tenants/" + self.other_tenant_id + "/repository-grants"
        request = Request(self.base + path, headers=self.headers("GET", path))
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
            self.assertEqual(json.loads(caught.exception.read())["error"], "not found")
        finally:
            caught.exception.close()

    def test_http_grant_requires_tenant_admin_not_platform_owner_role(self):
        self.tenant_role = "member"
        self.platform_role = "owner"
        db = self._connect_identity()
        try:
            db.execute(
                "UPDATE identity_memberships SET role='member' WHERE membership_id=?",
                (self.membership_id,),
            )
        finally:
            db.close()
        path = "/api/tenants/" + self.tenant_id + "/repository-grants"
        request = Request(
            self.base + path,
            data=json.dumps({"repository": "owner/private", "actions": ["jobs.submit"]}).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True, role="owner"),
                     "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()

    def test_http_grant_fails_closed_when_grant_schema_is_unavailable(self):
        self.service.tenant_repository_grant_store = None
        path = "/api/tenants/" + self.tenant_id + "/repository-grants"
        request = Request(
            self.base + path,
            data=json.dumps({"repository": "owner/private", "actions": ["jobs.submit"]}).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True), "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()

    def test_http_grant_audit_failure_rolls_back_the_grant(self):
        original = self.audit_store.append_decision
        def fail_append(**kwargs):
            raise RuntimeError("simulated audit store outage")
        self.audit_store.append_decision = fail_append
        path = "/api/tenants/" + self.tenant_id + "/repository-grants"
        request = Request(
            self.base + path,
            data=json.dumps({"repository": "owner/private", "actions": ["jobs.submit"]}).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True), "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 503)
        finally:
            caught.exception.close()
            self.audit_store.append_decision = original
        db = self._connect_identity()
        try:
            count = db.execute("SELECT COUNT(*) FROM tenant_repository_grants").fetchone()[0]
        finally:
            db.close()
        self.assertEqual(count, 0)

    def test_post_jobs_requires_explicit_grant_and_has_no_job_side_effect(self):
        before = len(self.jobs.list_recent())
        path = "/api/jobs"
        payload = self.job_payload()
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "grant-submit-denied-01"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), before)

    def test_post_jobs_completes_exact_tenant_grant_reservation(self):
        grant = self.grant()
        path = "/api/jobs"
        payload = self.job_payload()
        request = Request(
            self.base + path, data=json.dumps(payload).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "grant-submit-accept-01"},
        )
        with urlopen(request, timeout=10) as response:
            self.assertEqual(response.status, 202)
            result = json.loads(response.read())
        job = self.jobs.get(result["id"])
        self.assertEqual(job["tenant_id"], self.tenant_id)
        self.assertEqual(job["principal_id"], self.principal_id)
        events = self.jobs.events_for_owner(result["id"], JobOwner.tenant(self.tenant_id, self.principal_id))
        detail = events[-1]["detail"]
        self.assertEqual(detail["action"], "jobs.submit")
        self.assertEqual(detail["grant_id"], grant["grant_id"])
        self.assertEqual(detail["grant_version"], grant["grant_version"])
        db = self._connect_identity()
        try:
            row = db.execute(
                "SELECT status FROM tenant_repository_grant_reservations WHERE grant_id=?",
                (grant["grant_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row["status"], "completed")

    def test_revoke_http_conflicts_while_submission_holds_live_reservation(self):
        grant = self.grant()
        original_create = self.jobs.create
        entered = threading.Event()
        release = threading.Event()

        def blocking_create(*args, **kwargs):
            entered.set()
            if not release.wait(timeout=8):
                raise RuntimeError("test did not release blocked JobStore operation")
            return original_create(*args, **kwargs)

        self.jobs.create = blocking_create
        path = "/api/jobs"
        def submit():
            request = Request(
                self.base + path, data=json.dumps(self.job_payload("d" * 40)).encode(),
                method="POST",
                headers={**self.headers("POST", path, include_csrf=True),
                         "Content-Type": "application/json", "Idempotency-Key": "grant-submit-race-01"},
            )
            with urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())

        with ThreadPoolExecutor(max_workers=2) as pool:
            submit_future = pool.submit(submit)
            self.assertTrue(entered.wait(timeout=5), "submission did not reach the local JobStore")
            revoke_path = "/api/tenants/" + self.tenant_id + "/repository-grants/" + grant["grant_id"]
            request = Request(
                self.base + revoke_path,
                method="DELETE",
                headers=self.headers("DELETE", revoke_path, include_csrf=True),
            )
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 409)
            finally:
                caught.exception.close()
            release.set()
            status, result = submit_future.result(timeout=10)

        self.assertEqual(status, 202)
        self.assertEqual(self.jobs.get(result["id"])["tenant_id"], self.tenant_id)
        revoke_path = "/api/tenants/" + self.tenant_id + "/repository-grants/" + grant["grant_id"]
        status, revoked = self.request_json("DELETE", revoke_path)
        self.assertEqual(status, 200)
        self.assertEqual(revoked["grant"]["status"], "revoked")

    def test_revoked_grant_blocks_later_http_job_submission(self):
        grant = self.grant()
        revoke_path = "/api/tenants/" + self.tenant_id + "/repository-grants/" + grant["grant_id"]
        status, revoked = self.request_json("DELETE", revoke_path)
        self.assertEqual(status, 200)
        before = len(self.jobs.list_recent())
        path = "/api/jobs"
        request = Request(
            self.base + path, data=json.dumps(self.job_payload("e" * 40)).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "grant-submit-revoked-01"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), before)

    def test_membership_revocation_blocks_http_job_submission_before_job_write(self):
        self.grant()
        db = self._connect_identity()
        try:
            db.execute(
                "UPDATE identity_memberships SET status='revoked',revoked_at=? WHERE membership_id=?",
                (int(time.time()), self.membership_id),
            )
        finally:
            db.close()
        before = len(self.jobs.list_recent())
        path = "/api/jobs"
        request = Request(
            self.base + path, data=json.dumps(self.job_payload("f" * 40)).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "grant-submit-revoked-member-01"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), before)



    def test_membership_revocation_after_job_insert_keeps_job_non_runnable_pending(self):
        self.grant()
        original_create = self.jobs.create
        entered = threading.Event()
        release = threading.Event()
        captured = {}

        def blocking_create(*args, **kwargs):
            row, created = original_create(*args, **kwargs)
            captured["row"] = row
            captured["created"] = created
            entered.set()
            if not release.wait(timeout=8):
                raise TimeoutError("test did not release the pending job submission")
            return row, created

        self.jobs.create = blocking_create
        path = "/api/jobs"

        def submit():
            request = Request(
                self.base + path,
                data=json.dumps(self.job_payload("9" * 40)).encode(),
                method="POST",
                headers={
                    **self.headers("POST", path, include_csrf=True),
                    "Content-Type": "application/json",
                    "Idempotency-Key": "grant-submit-membership-race-01",
                },
            )
            try:
                with urlopen(request, timeout=10) as response:
                    return response.status, json.loads(response.read())
            except HTTPError as exc:
                try:
                    return exc.code, json.loads(exc.read())
                finally:
                    exc.close()

        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(submit)
                self.assertTrue(
                    entered.wait(timeout=5),
                    "job insert was not reached before membership revocation",
                )
                db = self._connect_identity()
                try:
                    db.execute(
                        "UPDATE identity_memberships SET status='revoked',revoked_at=? WHERE membership_id=?",
                        (int(time.time()), self.membership_id),
                    )
                finally:
                    db.close()
                release.set()
                status, payload = future.result(timeout=10)
        finally:
            release.set()
            self.jobs.create = original_create

        self.assertEqual(status, 503)
        self.assertTrue(captured.get("created"))
        job_id = captured["row"]["id"]
        job = self.jobs.get_for_owner(
            job_id, JobOwner.tenant(self.tenant_id, self.principal_id)
        )
        self.assertEqual(job["state"], "authorization_pending")

        db = self._connect_identity()
        try:
            reservation = db.execute(
                "SELECT status,finished_at FROM tenant_repository_grant_reservations",
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(reservation["status"], "released")
        self.assertIsNotNone(reservation["finished_at"])

        events = self.audit_store.list_for_tenant(self.tenant_id, limit=10)
        finish = [
            event for event in events
            if event["action"] == "jobs.submit.reservation_finish"
        ]
        self.assertEqual(len(finish), 1)
        self.assertEqual(finish[0]["decision"], "deny")
        self.assertEqual(
            finish[0]["reason_code"],
            "reservation.membership_revoked_or_role_changed",
        )
        self.assertEqual(finish[0]["actor_principal_id"], self.principal_id)

    def test_idempotent_replay_acceptance_is_not_cancelled_by_creator_revocation(self):
        self.grant()
        original_create = self.jobs.create
        entered = threading.Event()
        release = threading.Event()
        captured = {}

        def blocking_creator_create(*args, **kwargs):
            row, created = original_create(*args, **kwargs)
            if created:
                captured["row"] = row
                entered.set()
                if not release.wait(timeout=8):
                    raise TimeoutError("test did not release the first idempotent submission")
            return row, created

        self.jobs.create = blocking_creator_create
        path = "/api/jobs"
        key = "grant-submit-replay-revocation-race-01"

        def submit():
            request = Request(
                self.base + path,
                data=json.dumps(self.job_payload("a" * 40)).encode(),
                method="POST",
                headers={
                    **self.headers("POST", path, include_csrf=True),
                    "Content-Type": "application/json",
                    "Idempotency-Key": key,
                },
            )
            try:
                with urlopen(request, timeout=10) as response:
                    return response.status, json.loads(response.read())
            except HTTPError as exc:
                try:
                    return exc.code, json.loads(exc.read())
                finally:
                    exc.close()

        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                creator = pool.submit(submit)
                self.assertTrue(entered.wait(timeout=5), "creator did not insert the pending job")
                replay_status, replay_payload = submit()
                self.assertEqual(replay_status, 200)
                self.assertEqual(replay_payload["id"], captured["row"]["id"])
                db = self._connect_identity()
                try:
                    db.execute(
                        "UPDATE identity_memberships SET status='revoked',revoked_at=? WHERE membership_id=?",
                        (int(time.time()), self.membership_id),
                    )
                finally:
                    db.close()
                release.set()
                creator_status, _ = creator.result(timeout=10)
        finally:
            release.set()
            self.jobs.create = original_create

        self.assertEqual(creator_status, 503)
        tenant_owner = JobOwner.tenant(self.tenant_id, self.principal_id)
        job = self.jobs.get_for_owner(captured["row"]["id"], tenant_owner)
        self.assertEqual(job["state"], "queued")
        events = self.jobs.events_for_owner(captured["row"]["id"], tenant_owner)
        self.assertEqual(events[0]["event"], "authorization_pending")
        self.assertEqual(events[-2]["event"], "authorization_reservation")
        self.assertEqual(events[-1]["event"], "authorization_accepted")
        creator_reservation = events[0]["detail"]["reservation_id"]
        replay_reservation = events[-2]["detail"]["reservation_id"]
        self.assertNotEqual(creator_reservation, replay_reservation)
        self.assertEqual(events[-1]["detail"]["reservation_id"], replay_reservation)
        self.assertEqual(events[-1]["detail"]["actor_principal_id"], self.principal_id)
        db = self._connect_identity()
        try:
            statuses = [
                row["status"] for row in db.execute(
                    "SELECT status FROM tenant_repository_grant_reservations ORDER BY created_at,reservation_id"
                ).fetchall()
            ]
        finally:
            db.close()
        self.assertCountEqual(statuses, ["completed", "released"])

    def test_http_grant_rejects_public_uninstalled_and_renamed_repository_identity(self):
        path = "/api/tenants/" + self.tenant_id + "/repository-grants"
        cases = (
            ("public", {
                "installation_id": self.INSTALLATION_ID,
                "repository_id": 70001,
                "repository_full_name": "owner/public",
                "private": False,
            }),
            ("renamed", {
                "installation_id": self.INSTALLATION_ID,
                "repository_id": self.REPOSITORIES["owner/private"],
                "repository_full_name": "owner/renamed",
                "private": True,
            }),
        )
        for name, metadata in cases:
            self.service.repository_identity_resolver = lambda repository, refresh=True, item=metadata: item
            request = Request(
                self.base + path,
                data=json.dumps({"repository": "owner/private", "actions": ["jobs.submit"]}).encode(),
                method="POST",
                headers={**self.headers("POST", path, include_csrf=True), "Content-Type": "application/json"},
            )
            with self.subTest(repository_state=name):
                with self.assertRaises(HTTPError) as caught:
                    urlopen(request, timeout=5)
                self.assertEqual(caught.exception.code, 404)
                caught.exception.close()

        self.service.repository_identity_resolver = lambda repository, refresh=True: (_ for _ in ()).throw(
            RuntimeError("repository is no longer installed")
        )
        request = Request(
            self.base + path,
            data=json.dumps({"repository": "owner/private", "actions": ["jobs.submit"]}).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True), "Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()

        self.assertEqual(
            self.grant_store.list_for_tenant(
                verified_issuer=self.ISSUER, verified_subject=self.subject,
                verified_audience=self.AUDIENCE, tenant_id=self.tenant_id,
                now=int(time.time()),
            ),
            [],
        )

    def test_post_jobs_rejects_immutable_commit_mismatch_without_job_write(self):
        self.grant()
        self.service.repository_commit_resolver = lambda repository, commit_sha: {
            "commit_sha": "0" * 40
        }
        before = len(self.jobs.list_recent())
        path = "/api/jobs"
        request = Request(
            self.base + path,
            data=json.dumps(self.job_payload("1" * 40)).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "grant-commit-mismatch-01"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
        finally:
            caught.exception.close()
        self.assertEqual(len(self.jobs.list_recent()), before)

    def test_post_jobs_audit_failure_prevents_reservation_and_job_write(self):
        self.grant()
        original = self.audit_store.append_decision
        self.audit_store.append_decision = lambda **kwargs: (_ for _ in ()).throw(
            RuntimeError("simulated authorization audit outage")
        )
        before = len(self.jobs.list_recent())
        path = "/api/jobs"
        request = Request(
            self.base + path,
            data=json.dumps(self.job_payload("2" * 40)).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "grant-submit-audit-down-01"},
        )
        try:
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
        finally:
            self.audit_store.append_decision = original
        self.assertEqual(len(self.jobs.list_recent()), before)
        db = self._connect_identity()
        try:
            active = db.execute(
                "SELECT COUNT(*) FROM tenant_repository_grant_reservations WHERE status='reserved'"
            ).fetchone()[0]
        finally:
            db.close()
        self.assertEqual(active, 0)

    def test_post_jobs_cancels_new_job_when_submission_reservation_expires(self):
        self.grant()
        original_finish = self.grant_store.finish_submission

        def expire_completion(
            *, reservation_id, now, completed, verified_issuer, verified_subject
        ):
            if completed:
                raise TenantRepositoryGrantDenied("reservation expired before completion")
            return original_finish(
                reservation_id=reservation_id, now=now, completed=completed,
                verified_issuer=verified_issuer, verified_subject=verified_subject,
            )

        self.grant_store.finish_submission = expire_completion
        before = len(self.jobs.list_recent())
        path = "/api/jobs"
        request = Request(
            self.base + path,
            data=json.dumps(self.job_payload("3" * 40)).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "grant-submit-expired-01"},
        )
        try:
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 503)
            finally:
                caught.exception.close()
        finally:
            self.grant_store.finish_submission = original_finish

        self.assertEqual(len(self.jobs.list_recent()), before + 1)
        latest = self.jobs.list_recent()[0]
        # A failed reservation must leave the row inert. It is deliberately
        # not cancelled here because a concurrent same-key replay may already
        # have accepted the shared row.
        self.assertEqual(latest["state"], "authorization_pending")
        tenant_owner = JobOwner.tenant(self.tenant_id, self.principal_id)
        self.assertEqual(self.jobs.get_for_owner(latest["id"], tenant_owner)["state"], "authorization_pending")

    def test_grant_reservation_and_revocation_survive_store_reconstruction(self):
        grant = self.grant()
        # Simulate a Gateway process restart by reconstructing both stores from
        # the same canonical identity database before the next request.
        self.audit_store = AuthorizationAuditStore(self._connect_identity)
        self.grant_store = TenantRepositoryGrantStore(self._connect_identity, self.audit_store)
        self.service.authorization_audit_store = self.audit_store
        self.service.tenant_repository_grant_store = self.grant_store

        status, result = self.request_json(
            "POST", "/api/jobs", self.job_payload("4" * 40), key="grant-submit-restart-01"
        )
        self.assertEqual(status, 202)
        self.assertEqual(self.jobs.get(result["id"])["tenant_id"], self.tenant_id)

        self.audit_store = AuthorizationAuditStore(self._connect_identity)
        self.grant_store = TenantRepositoryGrantStore(self._connect_identity, self.audit_store)
        self.service.authorization_audit_store = self.audit_store
        self.service.tenant_repository_grant_store = self.grant_store
        revoke_path = "/api/tenants/" + self.tenant_id + "/repository-grants/" + grant["grant_id"]
        status, revoked = self.request_json("DELETE", revoke_path)
        self.assertEqual(status, 200)
        self.assertEqual(revoked["grant"]["status"], "revoked")
        self.assertEqual(revoked["grant"]["grant_version"], grant["grant_version"] + 1)



    def test_post_jobs_releases_and_audits_reservation_when_job_store_rejects_submission(self):
        grant = self.grant()
        original_create = self.jobs.create
        self.jobs.create = lambda *args, **kwargs: (_ for _ in ()).throw(
            JobConflict("simulated idempotency conflict")
        )
        before = len(self.jobs.list_recent())
        path = "/api/jobs"
        request = Request(
            self.base + path,
            data=json.dumps(self.job_payload("5" * 40)).encode(),
            method="POST",
            headers={**self.headers("POST", path, include_csrf=True),
                     "Content-Type": "application/json", "Idempotency-Key": "grant-submit-release-01"},
        )
        try:
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 409)
            finally:
                caught.exception.close()
        finally:
            self.jobs.create = original_create

        db = self._connect_identity()
        try:
            row = db.execute(
                "SELECT status,finished_at,reserved_by_principal_id FROM tenant_repository_grant_reservations "
                "WHERE grant_id=? ORDER BY created_at DESC LIMIT 1",
                (grant["grant_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row["status"], "released")
        self.assertIsNotNone(row["finished_at"])
        self.assertEqual(row["reserved_by_principal_id"], self.principal_id)
        event = self.audit_store.list_for_tenant(self.tenant_id, limit=1)[0]
        self.assertEqual(event["action"], "jobs.submit.reservation_finish")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "reservation.released")
        self.assertEqual(len(self.jobs.list_recent()), before)



    def test_tenant_b_cannot_submit_using_tenant_a_repository_grant(self):
        grant = self.grant("owner/private")
        tenant_b = self.other_tenant_id
        membership_b = "55555555-5555-4555-8555-555555555555"
        db = self._connect_identity()
        try:
            db.execute(
                """INSERT INTO identity_tenants
                   (tenant_id,tenant_type,display_name,status,personal_owner_principal_id,created_at)
                   VALUES(?,'organization','Tenant B','active',NULL,?)""",
                (tenant_b, int(time.time())),
            )
            db.execute(
                """INSERT INTO identity_memberships
                   (membership_id,tenant_id,principal_id,role,status,created_at)
                   VALUES(?,?,?,'tenant_admin','active',?)""",
                (membership_b, tenant_b, self.principal_id, int(time.time())),
            )
        finally:
            db.close()

        tenant_a = self.tenant_id
        self.tenant_id = tenant_b
        self.membership_id = membership_b
        try:
            before = len(self.jobs.list_recent())
            path = "/api/jobs"
            request = Request(
                self.base + path,
                data=json.dumps(self.job_payload("6" * 40, "owner/private")).encode(),
                method="POST",
                headers={**self.headers("POST", path, include_csrf=True),
                         "Content-Type": "application/json", "Idempotency-Key": "grant-tenant-b-denied-01"},
            )
            with self.assertRaises(HTTPError) as caught:
                urlopen(request, timeout=5)
            try:
                self.assertEqual(caught.exception.code, 404)
            finally:
                caught.exception.close()
            self.assertEqual(len(self.jobs.list_recent()), before)
        finally:
            self.tenant_id = tenant_a
            self.membership_id = "33333333-3333-4333-8333-333333333333"

        self.assertEqual(grant["tenant_id"], tenant_a)


if __name__ == "__main__":
    unittest.main()
