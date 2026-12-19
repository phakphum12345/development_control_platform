"""OIDC platform-scope tests for the GitHub App repository catalog routes."""

import json
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tools.cloud_gateway.oidc_assertion import sign_verified_oidc_assertion
from tools.cloud_gateway.policy import GatewaySettings
from tools.cloud_gateway.server import DisabledProvider, make_handler
from tools.cloud_gateway.service import GatewayService
from tools.cloud_gateway.store import RunnerStore


ISSUER = "https://identity.example.test/"
AUDIENCE = "dcp-web"
ORIGIN = "https://dcp.example.test"
SECRET = "repository-scope-test-secret-with-at-least-32-bytes"


class FakeAuthorizationAuditStore:
    def __init__(self):
        self.events = []
        self.fail_writes = False

    def append_decision(self, **event):
        if self.fail_writes:
            raise RuntimeError("simulated authorization audit outage")
        self.events.append(dict(event))
        return {"sequence": len(self.events)}


class EdgeSessionStore:
    def __init__(self):
        self.platform_role = "member"
        self.get_calls = 0
        self.revoke_on_call = None

    def get_session(self, session_id, issuer, audience, subject, now):
        self.get_calls += 1
        if (
            issuer != ISSUER
            or audience != AUDIENCE
            or subject != "repository-user"
            or session_id != "repository-session-123456789"
            or self.get_calls == self.revoke_on_call
        ):
            return None
        return {
            "issuer": issuer,
            "audience": audience,
            "subject": subject,
            "principal_id": "11111111-1111-4111-8111-111111111111",
            "tenant_id": "22222222-2222-4222-8222-222222222222",
            "membership_id": "33333333-3333-4333-8333-333333333333",
            "platform_role": self.platform_role,
            "tenant_role": "tenant_admin",
        }


class GitHubRepositoryPlatformScopeHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.calls = []
        self.session_store = EdgeSessionStore()
        self.audit = FakeAuthorizationAuditStore()

        def catalog():
            self.calls.append("catalog")
            return [{"full_name": "org/private-app", "private": True}]

        def authorize(repository):
            self.calls.append(("authorize", repository))
            return repository == "org/private-app"

        def refs(repository, kind):
            self.calls.append(("refs", repository, kind))
            return [{"name": "main", "commit_sha": "a" * 40}]

        def commit(repository, sha):
            self.calls.append(("commit", repository, sha))
            return {"commit_sha": sha}

        def project(repository, sha):
            self.calls.append(("project", repository, sha))
            return {"repository": repository, "commit_sha": sha}

        settings = GatewaySettings(allowed_repositories=("org/private-app",))
        self.service = GatewayService(
            settings,
            RunnerStore(str(Path(self.temp.name) / "gateway.sqlite")),
            DisabledProvider(),
            repository_catalog=catalog,
            repository_authorizer=authorize,
            repository_ref_catalog=refs,
            repository_commit_resolver=commit,
            repository_project_inspector=project,
        )
        self.service.edge_session_store = self.session_store
        self.service.authorization_audit_store = self.audit
        handler = make_handler(
            self.service,
            token="test-internal-gateway-token",
            proxy_secret=SECRET,
            public_origin=ORIGIN,
            identity_mode="oidc",
            expected_issuer=ISSUER,
            expected_audience=AUDIENCE,
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def signed_headers(self, method, path, *, platform_role):
        groups = (
            ["dcp-owners"] if platform_role == "owner"
            else ["dcp-operators"] if platform_role == "operator"
            else []
        )
        self.session_store.platform_role = platform_role
        claims = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": "repository-user",
            "groups": groups,
            "iat": int(time.time()),
            "exp": int(time.time()) + 300,
        }
        signed_path = path.split("?", 1)[0]
        headers = sign_verified_oidc_assertion(
            method,
            signed_path,
            claims,
            "repository-session-123456789",
            SECRET,
            ISSUER,
            AUDIENCE,
            ["dcp-owners"],
            ["dcp-operators"],
        )
        headers["Origin"] = ORIGIN
        headers["Accept"] = "application/json"
        return headers

    def request(self, method, path, *, platform_role):
        request = Request(
            self.base + path,
            method=method,
            headers=self.signed_headers(method, path, platform_role=platform_role),
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def assert_tenant_member_denied(self, event, *, collection):
        self.assertEqual(event["actor_kind"], "principal")
        self.assertEqual(
            event["actor_principal_id"],
            "11111111-1111-4111-8111-111111111111",
        )
        self.assertEqual(event["tenant_scope"], "tenant")
        self.assertEqual(event["tenant_id"], "22222222-2222-4222-8222-222222222222")
        self.assertEqual(event["action"], "github_repositories.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "capability.denied")
        self.assertEqual(event["route_template"], (
            "/api/github/repositories" if collection
            else "/api/github/repositories/{resource}"
        ))
        self.assertEqual(event["http_method"], "GET")
        self.assertEqual(event["details"]["membership_role"], "tenant_admin")
        self.assertEqual(event["details"]["http_status"], 403)
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_tenant_admin_cannot_list_or_inspect_installation_repositories(self):
        sha = "a" * 40
        paths = (
            ("/api/github/repositories", True),
            ("/api/github/repositories/org/private-app/refs?kind=branches", False),
            (f"/api/github/repositories/org/private-app/commits/{sha}", False),
            (f"/api/github/repositories/org/private-app/projects/{sha}", False),
        )
        for path, collection in paths:
            with self.subTest(path=path):
                before = len(self.audit.events)
                status, body = self.request("GET", path, platform_role="member")
                self.assertEqual(status, 403)
                self.assertEqual(body["error"], "platform role required")
                self.assertEqual(len(self.audit.events), before + 1)
                self.assert_tenant_member_denied(self.audit.events[-1], collection=collection)
        self.assertEqual(self.calls, [])

    def test_membership_revoked_after_ingress_denies_before_every_repository_read(self):
        sha = "a" * 40
        cases = (
            (
                "/api/github/repositories",
                "github_repository_catalog",
                "collection",
                "/api/github/repositories",
            ),
            (
                "/api/github/repositories/org/private-app/refs?kind=branches",
                "github_repository_refs",
                "org/private-app",
                "/api/github/repositories/{owner}/{repo}/refs",
            ),
            (
                f"/api/github/repositories/org/private-app/commits/{sha}",
                "github_repository_commit",
                "org/private-app@" + sha,
                "/api/github/repositories/{owner}/{repo}/commits/{commit_sha}",
            ),
            (
                f"/api/github/repositories/org/private-app/projects/{sha}",
                "github_repository_project",
                "org/private-app@" + sha,
                "/api/github/repositories/{owner}/{repo}/projects/{commit_sha}",
            ),
        )
        for path, resource_kind, resource_id, route in cases:
            with self.subTest(path=path):
                self.session_store.platform_role = "owner"
                self.session_store.get_calls = 0
                self.session_store.revoke_on_call = 2
                before = len(self.audit.events)
                status, body = self.request(
                    "GET", path, platform_role="owner",
                )
                self.assertEqual(status, 401)
                self.assertEqual(body["error"], "authenticated dashboard session required")
                self.assertEqual(self.calls, [])
                self.assertEqual(len(self.audit.events), before + 1)
                event = self.audit.events[-1]
                self.assertEqual(event["decision"], "deny")
                self.assertEqual(
                    event["reason_code"], "session.revoked_or_membership_changed"
                )
                self.assertEqual(event["resource_kind"], resource_kind)
                self.assertEqual(event["resource_id"], resource_id)
                self.assertEqual(event["route_template"], route)
                self.assertEqual(event["action"], "github_repositories.read")
                self.assertEqual(event["http_method"], "GET")
                self.assertEqual(event["details"]["http_status"], 401)
                self.assertFalse(event["details"]["resource_owner_verified"])

    def test_audit_outage_fails_closed_before_repository_catalog_or_source_calls(self):
        self.audit.fail_writes = True
        sha = "b" * 40
        paths = (
            "/api/github/repositories",
            "/api/github/repositories/org/private-app/refs?kind=branches",
            f"/api/github/repositories/org/private-app/commits/{sha}",
            f"/api/github/repositories/org/private-app/projects/{sha}",
        )
        for path in paths:
            with self.subTest(path=path):
                status, body = self.request("GET", path, platform_role="member")
                self.assertEqual(status, 503)
                self.assertEqual(body["error"], "authorization audit unavailable")
                self.assertEqual(self.calls, [])
        self.assertEqual(self.audit.events, [])

    def test_platform_owner_can_read_the_allowlisted_repository_catalog(self):
        before = len(self.audit.events)
        status, body = self.request(
            "GET", "/api/github/repositories", platform_role="owner",
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["repositories"], [
            {"full_name": "org/private-app", "private": True}
        ])
        self.assertEqual(self.calls, ["catalog"])
        self.assertEqual(len(self.audit.events), before + 1)
        event = self.audit.events[-1]
        self.assertEqual(event["actor_principal_id"], "11111111-1111-4111-8111-111111111111")
        self.assertEqual(event["tenant_id"], "22222222-2222-4222-8222-222222222222")
        self.assertEqual(event["action"], "github_repositories.read")
        self.assertEqual(event["decision"], "allow")
        self.assertEqual(event["reason_code"], "capability.granted")


if __name__ == "__main__":
    unittest.main()
