"""Static contract checks for the same-origin OIDC ingress template."""
from pathlib import Path
import unittest
import hashlib
import hmac
import time

from tools.cloud_gateway.server import ProxyIdentityVerifier, make_handler


ROOT = Path(__file__).resolve().parents[1]
NGINX = ROOT / "deploy" / "oidc-edge" / "nginx.conf"


class OIDCIngressContractTests(unittest.TestCase):
    def test_nginx_template_keeps_signer_private_and_protects_dashboard_and_api(self):
        config = NGINX.read_text(encoding="utf-8")
        self.assertIn("location = /_dcp_auth", config)
        self.assertIn("internal;", config)
        self.assertIn("127.0.0.1:8790", config)
        self.assertIn("proxy_pass http://dcp_identity_signer/authorize;", config)
        self.assertIn("auth_request /_dcp_auth;", config)
        self.assertIn("location ^~ /oauth2/", config)
        self.assertIn("auth_request off;", config)
        self.assertIn("location ^~ /api/", config)
        self.assertIn("location / {", config)

    def test_every_dcp_identity_header_is_overwritten_from_signer(self):
        config = NGINX.read_text(encoding="utf-8")
        for name, variable in (
            ("X-DCP-Identity-Version", "$dcp_identity_version"),
            ("X-DCP-Issuer", "$dcp_issuer"),
            ("X-DCP-Audience", "$dcp_audience"),
            ("X-DCP-User", "$dcp_user"),
            ("X-DCP-Role", "$dcp_role"),
            ("X-DCP-Session", "$dcp_session"),
            ("X-DCP-Auth-Timestamp", "$dcp_timestamp"),
            ("X-DCP-Auth-Nonce", "$dcp_nonce"),
            ("X-DCP-Auth-Signature", "$dcp_signature"),
        ):
            with self.subTest(header=name):
                self.assertIn(f"proxy_set_header {name} {variable};", config)
        self.assertGreaterEqual(config.count("proxy_pass_request_headers off;"), 2)
        self.assertIn('proxy_set_header Cookie "";', config)
        self.assertIn('proxy_set_header Authorization "";', config)
        self.assertIn('proxy_set_header X-Forwarded-User "";', config)
        self.assertIn('proxy_set_header X-Forwarded-Groups "";', config)
        self.assertIn('proxy_set_header X-Auth-Request-Access-Token "";', config)
        self.assertIn("proxy_set_header X-Forwarded-For $remote_addr;", config)

    def test_same_origin_csrf_and_origin_are_forwarded_to_gateway(self):
        config = NGINX.read_text(encoding="utf-8")
        self.assertIn("proxy_set_header Origin $http_origin;", config)
        self.assertIn("proxy_set_header X-CSRF-Token $http_x_csrf_token;", config)
        self.assertIn("proxy_set_header Idempotency-Key $http_idempotency_key;", config)
        self.assertIn("proxy_set_header X-Forwarded-Proto https;", config)
        self.assertIn("error_page 401 = @api_unauthorized;", config)
        self.assertIn("error_page 401 = @oauth2_start;", config)
        self.assertIn("location @oauth2_start", config)
        self.assertIn("proxy_set_header X-Auth-Request-Redirect https://$host$request_uri;", config)
        self.assertIn('add_header Cache-Control "no-store" always;', config)


class OIDCProxyIdentitySubjectBoundaryTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"
    SECRET = b"proxy-identity-boundary-test-secret-material"

    class Handler:
        command = "GET"
        path = "/api/auth/session"

        def __init__(self, subject):
            timestamp = str(int(time.time()))
            nonce = "n" * 24
            session = "s" * 24
            role = "member"
            canonical = "\n".join((
                "2", OIDCProxyIdentitySubjectBoundaryTests.ISSUER,
                OIDCProxyIdentitySubjectBoundaryTests.AUDIENCE,
                self.command, self.path, subject, role, session, timestamp, nonce,
            )).encode("utf-8")
            signature = hmac.new(
                OIDCProxyIdentitySubjectBoundaryTests.SECRET, canonical, hashlib.sha256
            ).hexdigest()
            self.headers = {
                "X-DCP-Identity-Version": "2",
                "X-DCP-Issuer": OIDCProxyIdentitySubjectBoundaryTests.ISSUER,
                "X-DCP-Audience": OIDCProxyIdentitySubjectBoundaryTests.AUDIENCE,
                "X-DCP-User": subject,
                "X-DCP-Role": role,
                "X-DCP-Session": session,
                "X-DCP-Auth-Timestamp": timestamp,
                "X-DCP-Auth-Nonce": nonce,
                "X-DCP-Auth-Signature": signature,
            }

        def get_all(self, name, default=None):
            value = self.headers.get(name)
            return [value] if value is not None else (default or [])

        def get(self, name, default=""):
            return self.headers.get(name, default)

    def verifier(self):
        return ProxyIdentityVerifier(
            self.SECRET.decode("ascii"),
            identity_mode="oidc",
            expected_issuer=self.ISSUER,
            expected_audience=self.AUDIENCE,
        )

    def test_accepts_255_character_subject(self):
        identity = self.verifier().verify(self.Handler("s" * 255))
        self.assertIsNotNone(identity)
        self.assertEqual(len(identity["subject"]), 255)

    def test_rejects_256_character_subject(self):
        identity = self.verifier().verify(self.Handler("s" * 256))
        self.assertIsNone(identity)


    def test_verifier_requires_live_durable_session_when_store_is_configured(self):
        class LiveStore:
            def get_session(self, session_id, issuer, audience, subject, now):
                return {
                    "issuer": issuer, "audience": audience, "subject": subject,
                    "principal_id": "canonical-principal",
                    "tenant_id": "canonical-tenant",
                    "membership_id": "canonical-membership",
                    "platform_role": "member", "tenant_role": "tenant_admin",
                }
        verifier = ProxyIdentityVerifier(
            self.SECRET.decode("ascii"), identity_mode="oidc",
            expected_issuer=self.ISSUER, expected_audience=self.AUDIENCE,
            session_store=LiveStore(),
        )
        identity = verifier.verify(self.Handler("verified-subject"))
        self.assertEqual(identity["principal_id"], "canonical-principal")
        self.assertEqual(identity["tenant_id"], "canonical-tenant")
        self.assertEqual(identity["membership_id"], "canonical-membership")
        self.assertEqual(identity["tenant_role"], "tenant_admin")

    def test_verifier_denies_revoked_mismatched_or_unavailable_sessions(self):
        class DeniedStore:
            def get_session(self, *args):
                return None
        class BrokenStore:
            def get_session(self, *args):
                raise RuntimeError("identity database unavailable")
        for store in (DeniedStore(), BrokenStore()):
            with self.subTest(store=type(store).__name__):
                verifier = ProxyIdentityVerifier(
                    self.SECRET.decode("ascii"), identity_mode="oidc",
                    expected_issuer=self.ISSUER, expected_audience=self.AUDIENCE,
                    session_store=store,
                )
                self.assertIsNone(verifier.verify(self.Handler("verified-subject")))

    def test_verifier_denies_platform_role_that_differs_from_durable_session(self):
        class RoleMismatchStore:
            def get_session(self, session_id, issuer, audience, subject, now):
                return {
                    "issuer": issuer, "audience": audience, "subject": subject,
                    "principal_id": "canonical-principal",
                    "tenant_id": "canonical-tenant",
                    "membership_id": "canonical-membership",
                    "platform_role": "owner", "tenant_role": "member",
                }
        verifier = ProxyIdentityVerifier(
            self.SECRET.decode("ascii"), identity_mode="oidc",
            expected_issuer=self.ISSUER, expected_audience=self.AUDIENCE,
            session_store=RoleMismatchStore(),
        )
        self.assertIsNone(verifier.verify(self.Handler("verified-subject")))

    def test_oidc_http_handler_cannot_start_without_durable_session_store(self):
        class Service:
            store = object()
        with self.assertRaises(ValueError):
            make_handler(
                Service(), "internal-token", self.SECRET.decode("ascii"),
                identity_mode="oidc", expected_issuer=self.ISSUER,
                expected_audience=self.AUDIENCE,
            )
if __name__ == "__main__":
    unittest.main()
