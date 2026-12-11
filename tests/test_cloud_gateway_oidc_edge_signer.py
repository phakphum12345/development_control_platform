"""Tests for the loopback OIDC proxy assertion signer."""
import hashlib
import hmac
import sqlite3
import tempfile
import unittest
from pathlib import Path
from http.cookies import SimpleCookie
from urllib.error import HTTPError, URLError

from tools.cloud_gateway.oidc_edge_signer import OIDCProxyIdentitySigner
from tools.cloud_gateway.oidc_assertion import OIDCAssertionError
from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.identity_store import open_identity_database
from tools.cloud_gateway.edge_session_migrations import apply_edge_session_migrations
from tools.cloud_gateway.edge_session_store import EdgeSessionStore


ISSUER = "https://identity.example.test/"
AUDIENCE = "dcp-dashboard"
SECRET = "edge-signing-secret-material-at-least-32-bytes-long"
OWNER = "dcp-owner-group-id"
OPERATOR = "dcp-operator-group-id"
COOKIE = "_oauth2_proxy=opaque-authenticated-session"
NOW = 1_800_000_000


class FakeResponse:
    def __init__(self, status=202, headers=None, body=b""):
        self.status = status
        self.headers = headers or {}
        self.body = body
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def read(self, limit):
        return self.body[:limit]


class FakeOpener:
    def __init__(self, response=None, error=None):
        self.response = response or FakeResponse(headers={
            "X-Auth-Request-User": "immutable-oidc-subject-123",
            "X-Auth-Request-Groups": OWNER,
        })
        self.error = error
        self.request = None
        self.timeout = None

    def __call__(self, request, timeout):
        self.request = request
        self.timeout = timeout
        if self.error:
            raise self.error
        return self.response


def signer(opener=None, **overrides):
    temporary = tempfile.TemporaryDirectory()
    database = str(Path(temporary.name) / "identity.sqlite3")
    db = sqlite3.connect(database, isolation_level=None)
    try:
        apply_identity_migrations(db, now=NOW)
        apply_edge_session_migrations(db, now=NOW)
    finally:
        db.close()
    connection_factory = lambda: open_identity_database(database)
    store = EdgeSessionStore(connection_factory, "edge-signer-test", session_ttl=28800)
    values = {
        "auth_url": "http://127.0.0.1:4180/oauth2/auth",
        "issuer": ISSUER,
        "audience": AUDIENCE,
        "owner_groups": (OWNER,),
        "operator_groups": (OPERATOR,),
        "secret": SECRET,
        "opener": opener or FakeOpener(),
        "clock": lambda: NOW,
        "identity_connection_factory": connection_factory,
        "session_store": store,
    }
    values.update(overrides)
    bridge = OIDCProxyIdentitySigner(**values)
    bridge._test_temporary_directory = temporary
    return bridge


class OIDCProxyIdentitySignerTests(unittest.TestCase):
    def test_signs_verified_owner_and_sets_secure_stable_edge_session_cookie(self):
        upstream = FakeOpener()
        bridge = signer(upstream)
        headers = bridge.authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        self.assertEqual(headers["X-DCP-Role"], "owner")
        self.assertEqual(headers["X-DCP-Identity-Version"], "2")
        self.assertEqual(headers["X-DCP-Issuer"], ISSUER)
        self.assertEqual(headers["X-DCP-Audience"], AUDIENCE)
        self.assertEqual(headers["X-DCP-User"], "immutable-oidc-subject-123")
        self.assertEqual(len(headers["X-DCP-Auth-Signature"]), 64)
        self.assertEqual(upstream.request.full_url, "http://127.0.0.1:4180/oauth2/auth")
        self.assertEqual(upstream.request.get_header("Cookie"), COOKIE)
        self.assertEqual(upstream.timeout, 3.0)

        canonical = "\n".join((
            "2", ISSUER, AUDIENCE, "GET", "/api/auth/session",
            headers["X-DCP-User"], "owner", headers["X-DCP-Session"],
            headers["X-DCP-Auth-Timestamp"], headers["X-DCP-Auth-Nonce"],
        )).encode("utf-8")
        expected = hmac.new(SECRET.encode(), canonical, hashlib.sha256).hexdigest()
        self.assertTrue(hmac.compare_digest(expected, headers["X-DCP-Auth-Signature"]))

        parsed = SimpleCookie()
        parsed.load(headers["Set-Cookie"])
        morsel = parsed["__Host-dcp_edge_session"]
        self.assertTrue(morsel["secure"])
        self.assertTrue(morsel["httponly"])
        self.assertEqual(morsel["samesite"], "Strict")
        self.assertEqual(morsel["path"], "/")
        durable = bridge.session_store.get_session(
            headers["X-DCP-Session"], ISSUER, AUDIENCE,
            "immutable-oidc-subject-123", NOW,
        )
        self.assertEqual(durable["platform_role"], "owner")
        # Platform Owner does not implicitly elevate tenant membership.
        self.assertEqual(durable["tenant_role"], "tenant_admin")

    def test_revoked_durable_session_is_not_reused(self):
        bridge = signer()
        first = bridge.authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        self.assertTrue(bridge.session_store.revoke_session(
            first["X-DCP-Session"], issuer=ISSUER, audience=AUDIENCE, now=NOW + 1,
        ))
        parsed = SimpleCookie()
        parsed.load(first["Set-Cookie"])
        cookie_value = parsed["__Host-dcp_edge_session"].value
        second = bridge.authorize(
            "GET", "/api/auth/session",
            COOKIE + "; __Host-dcp_edge_session=" + cookie_value,
            now_epoch=NOW + 2,
        )
        self.assertNotEqual(second["X-DCP-Session"], first["X-DCP-Session"])
        self.assertIn("Set-Cookie", second)

    def test_expired_durable_session_is_not_reused(self):
        bridge = signer()
        first = bridge.authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        parsed = SimpleCookie()
        parsed.load(first["Set-Cookie"])
        cookie_value = parsed["__Host-dcp_edge_session"].value
        second = bridge.authorize(
            "GET", "/api/auth/session",
            COOKIE + "; __Host-dcp_edge_session=" + cookie_value,
            now_epoch=NOW + 28800,
        )
        self.assertNotEqual(second["X-DCP-Session"], first["X-DCP-Session"])

    def test_existing_cookie_fails_closed_when_durable_store_is_unavailable(self):
        bridge = signer()
        first = bridge.authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        parsed = SimpleCookie()
        parsed.load(first["Set-Cookie"])
        cookie_value = parsed["__Host-dcp_edge_session"].value
        def unavailable(*args, **kwargs):
            raise RuntimeError("identity store unavailable")
        bridge.session_store.get_session = unavailable
        with self.assertRaises(OIDCAssertionError):
            bridge.authorize(
                "GET", "/api/auth/session",
                COOKIE + "; __Host-dcp_edge_session=" + cookie_value,
                now_epoch=NOW + 1,
            )

    def test_verified_platform_role_change_revokes_old_session(self):
        bridge = signer()
        first = bridge.authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        parsed = SimpleCookie()
        parsed.load(first["Set-Cookie"])
        cookie_value = parsed["__Host-dcp_edge_session"].value
        bridge.opener = FakeOpener(FakeResponse(headers={
            "X-Auth-Request-User": "immutable-oidc-subject-123",
            "X-Auth-Request-Groups": OPERATOR,
        }))
        second = bridge.authorize(
            "GET", "/api/auth/session",
            COOKIE + "; __Host-dcp_edge_session=" + cookie_value,
            now_epoch=NOW + 1,
        )
        self.assertNotEqual(second["X-DCP-Session"], first["X-DCP-Session"])
        self.assertEqual(second["X-DCP-Role"], "operator")
        self.assertIsNone(bridge.session_store.get_session(
            first["X-DCP-Session"], ISSUER, AUDIENCE,
            "immutable-oidc-subject-123", NOW + 1,
        ))


    def test_collects_repeated_group_headers_from_oidc_proxy(self):
        class MultiHeaders(dict):
            def get_all(self, name, default=None):
                if name.lower() == "x-auth-request-groups":
                    return [OPERATOR, "other-verified-group"]
                value = self.get(name)
                return [value] if value is not None else (default or [])
        upstream = FakeOpener(FakeResponse(headers=MultiHeaders({
            "X-Auth-Request-User": "immutable-oidc-subject-123",
        })))
        headers = signer(upstream).authorize(
            "GET", "/api/auth/session", COOKIE, now_epoch=NOW
        )
        self.assertEqual(headers["X-DCP-Role"], "operator")

    def test_reuses_edge_session_cookie_without_reissuing_it(self):
        bridge = signer()
        first = bridge.authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        cookie = SimpleCookie()
        cookie.load(first["Set-Cookie"])
        value = cookie["__Host-dcp_edge_session"].value
        next_headers = bridge.authorize(
            "POST", "/api/cloud-runners",
            COOKIE + "; __Host-dcp_edge_session=" + value,
            now_epoch=NOW + 1,
        )
        self.assertEqual(next_headers["X-DCP-Session"], first["X-DCP-Session"])
        self.assertNotIn("Set-Cookie", next_headers)
        self.assertEqual(next_headers["X-DCP-Role"], "owner")

    def test_edge_session_is_bound_to_oidc_subject(self):
        bridge = signer()
        first = bridge.authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        cookie = SimpleCookie()
        cookie.load(first["Set-Cookie"])
        value = cookie["__Host-dcp_edge_session"].value
        other = FakeOpener(FakeResponse(headers={
            "X-Auth-Request-User": "different-subject",
            "X-Auth-Request-Groups": OWNER,
        }))
        second = signer(other).authorize(
            "GET", "/api/auth/session",
            COOKIE + "; __Host-dcp_edge_session=" + value,
            now_epoch=NOW + 1,
        )
        self.assertNotEqual(second["X-DCP-Session"], first["X-DCP-Session"])
        self.assertIn("Set-Cookie", second)

    def test_unprivileged_verified_groups_become_member_and_missing_groups_fail_closed(self):
        ordinary = FakeOpener(FakeResponse(headers={
            "X-Auth-Request-User": "subject-1",
            "X-Auth-Request-Groups": "unprivileged-group",
        }))
        member_headers = signer(ordinary).authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        self.assertEqual(member_headers["X-DCP-Role"], "member")
        self.assertEqual(member_headers["X-DCP-Identity-Version"], "2")

        missing_groups = FakeOpener(FakeResponse(headers={
            "X-Auth-Request-User": "subject-1",
        }))
        self.assertIsNone(signer(missing_groups).authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW))
        no_cookie = FakeOpener()
        self.assertIsNone(signer(no_cookie).authorize("GET", "/api/auth/session", "", now_epoch=NOW))
        self.assertIsNone(no_cookie.request)

    def test_subject_limit_matches_canonical_identity_schema(self):
        accepted = FakeOpener(FakeResponse(headers={
            "X-Auth-Request-User": "s" * 255,
            "X-Auth-Request-Groups": OWNER,
        }))
        headers = signer(accepted).authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)
        self.assertIsNotNone(headers)
        self.assertEqual(len(headers["X-DCP-User"]), 255)

        rejected = FakeOpener(FakeResponse(headers={
            "X-Auth-Request-User": "s" * 256,
            "X-Auth-Request-Groups": OWNER,
        }))
        with self.assertRaises(OIDCAssertionError):
            signer(rejected).authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW)

    def test_conflicting_privileged_group_membership_is_denied(self):
        conflict = FakeOpener(FakeResponse(headers={
            "X-Auth-Request-User": "subject-1",
            "X-Auth-Request-Groups": OPERATOR + "," + OWNER,
        }))
        self.assertIsNone(signer(conflict).authorize("GET", "/api/auth/session", COOKIE, now_epoch=NOW))

    def test_proxy_401_and_403_are_denied(self):
        for code in (401, 403):
            with self.subTest(code=code):
                error = HTTPError("http://127.0.0.1:4180/oauth2/auth", code, "denied", {}, None)
                self.assertIsNone(signer(FakeOpener(error=error)).authorize(
                    "GET", "/api/auth/session", COOKIE, now_epoch=NOW
                ))

    def test_proxy_transport_failure_fails_closed(self):
        with self.assertRaises(OIDCAssertionError):
            signer(FakeOpener(error=URLError("offline"))).authorize(
                "GET", "/api/auth/session", COOKIE, now_epoch=NOW
            )

    def test_rejects_non_loopback_auth_endpoint_and_overlapping_groups(self):
        with self.assertRaises(ValueError):
            signer(auth_url="http://example.test/oauth2/auth")
        with self.assertRaises(ValueError):
            signer(issuer="http://identity.example.test/")
        with self.assertRaises(ValueError):
            signer(issuer="https://identity.example.test:invalid/")
        with self.assertRaises(ValueError):
            signer(issuer="https://identity.example.test:65536/")
        with self.assertRaises(ValueError):
            signer(issuer="https://identity .example.test/")
        for issuer in (
            "https://identity.example.test/path\n",
            "https://identity.example.test/path\t",
            "https://identity-é.example/",
        ):
            with self.subTest(issuer=repr(issuer)), self.assertRaises(ValueError):
                signer(issuer=issuer)
        with self.assertRaises(ValueError):
            signer(audience="bad audience")
        for audience in ("audience\n", "audience\t", "audience\x00", "audience-é"):
            with self.subTest(audience=repr(audience)), self.assertRaises(ValueError):
                signer(audience=audience)
        with self.assertRaises(ValueError):
            signer(owner_groups=(OWNER,), operator_groups=(OWNER,))

    def test_rejects_query_string_and_unsupported_method(self):
        bridge = signer()
        for method, path in (("TRACE", "/api/auth/session"), ("GET", "/api/auth/session?x=1")):
            with self.subTest(method=method, path=path), self.assertRaises(OIDCAssertionError):
                bridge.authorize(method, path, COOKIE, now_epoch=NOW)

    def test_environment_factory_requires_issuer_audience_identity_store_and_role_groups(self):
        temporary = tempfile.TemporaryDirectory()
        database = str(Path(temporary.name) / "identity.sqlite3")
        db = sqlite3.connect(database, isolation_level=None)
        try:
            apply_identity_migrations(db, now=NOW)
            apply_edge_session_migrations(db, now=NOW)
        finally:
            db.close()
        env = {
            "DCP_OIDC_ISSUER": ISSUER,
            "DCP_OIDC_AUDIENCE": AUDIENCE,
            "DCP_OIDC_OWNER_GROUPS": OWNER,
            "DCP_OIDC_OPERATOR_GROUPS": OPERATOR,
            "DCP_TRUSTED_PROXY_HMAC_SECRET": SECRET,
            "DCP_IDENTITY_DATABASE": database,
            "DCP_ENVIRONMENT_ID": "signer-environment-test",
        }
        configured = OIDCProxyIdentitySigner.from_environment(
            env, opener=FakeOpener(), clock=lambda: NOW,
        )
        configured._test_temporary_directory = temporary
        self.assertEqual(configured.issuer, ISSUER)
        self.assertEqual(configured.session_store.environment_id, "signer-environment-test")
        with self.assertRaises(ValueError):
            OIDCProxyIdentitySigner.from_environment({})


if __name__ == "__main__":
    unittest.main()
