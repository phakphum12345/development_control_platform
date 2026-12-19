"""OIDC tenant-owner HTTP acceptance for artifact listing and GET/HEAD/range access."""
import hashlib
import hmac
import json
import secrets
import tempfile
import threading
import time
import unittest
import uuid
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from tools.cloud_gateway.artifacts import ArtifactStore
from tools.cloud_gateway.job_control import JobStore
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


class TenantArtifactDownloadHTTPTests(unittest.TestCase):
    ISSUER = "https://identity.example.test/"
    AUDIENCE = "dcp-dashboard"

    def seed_artifact_fixture(self, job, name, payload):
        """Seed immutable bytes/metadata for download-only HTTP acceptance.

        Tenant Runner uploads are intentionally blocked until a tenant execution
        grant exists. These tests exercise only the read/ownership/download path,
        so their fixture must not claim a tenant-owned Runner lease.
        """
        artifact_id = str(uuid.uuid4())
        storage_key = artifact_id + ".blob"
        job_dir = self.artifacts.root / job["id"]
        job_dir.mkdir(mode=0o700, exist_ok=True)
        (job_dir / storage_key).write_bytes(payload)
        created_at = datetime.now(timezone.utc).isoformat()
        digest = hashlib.sha256(payload).hexdigest()
        with self.artifacts._db() as db:
            db.execute(
                """INSERT INTO artifacts(
                       id,job_id,worker_id,name,storage_key,size,sha256,created_at,
                       owner_kind,tenant_id,principal_id
                   ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (artifact_id, job["id"], "fixture-seed", name, storage_key,
                 len(payload), digest, created_at, "tenant",
                 job["tenant_id"], job["principal_id"]),
            )
        return {
            "id": artifact_id, "job_id": job["id"], "name": name,
            "size": len(payload), "sha256": digest, "created_at": created_at,
        }

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.secret = "tenant-artifact-download-secret-" + ("x" * 32)
        self.tenant_a = "11111111-1111-4111-8111-111111111111"
        self.principal_a = "22222222-2222-4222-8222-222222222222"
        self.tenant_b = "33333333-3333-4333-8333-333333333333"
        self.principal_b = "44444444-4444-4444-8444-444444444444"
        self.subject_a = "tenant-a@example.test"
        self.subject_b = "tenant-b@example.test"
        self.sessions = {}

        self.jobs = JobStore(root / "jobs.sqlite3")
        self.artifacts = ArtifactStore(root / "artifacts")

        self.job_a, _ = self.jobs.create_for_tenant(
            {"repository": "owner/private-a", "commit_sha": "a" * 40, "target": "build_static_web"},
            "tenant-artifact-job-a-0001",
            tenant_id=self.tenant_a,
            principal_id=self.principal_a,
        )
        payload_a = b"tenant-a-private-build-artifact"
        self.artifact_a = self.seed_artifact_fixture(
            self.job_a, "tenant-a-build.zip", payload_a
        )
        self.payload_a = payload_a

        self.job_b, _ = self.jobs.create_for_tenant(
            {"repository": "other/private-b", "commit_sha": "b" * 40, "target": "build_static_web"},
            "tenant-artifact-job-b-0001",
            tenant_id=self.tenant_b,
            principal_id=self.principal_b,
        )
        payload_b = b"tenant-b-secret-artifact"
        self.artifact_b = self.seed_artifact_fixture(
            self.job_b, "tenant-b-build.zip", payload_b
        )

        self.sessions = {
            "session-tenant-a": {
                "issuer": self.ISSUER, "audience": self.AUDIENCE,
                "subject": self.subject_a, "principal_id": self.principal_a,
                "tenant_id": self.tenant_a, "membership_id": "55555555-5555-4555-8555-555555555555",
                "platform_role": "member", "tenant_role": "tenant_admin",
            },
            "session-tenant-b": {
                "issuer": self.ISSUER, "audience": self.AUDIENCE,
                "subject": self.subject_b, "principal_id": self.principal_b,
                "tenant_id": self.tenant_b, "membership_id": "66666666-6666-4666-8666-666666666666",
                "platform_role": "member", "tenant_role": "tenant_admin",
            },
        }
        outer = self

        class TestEdgeSessionStore:
            def get_session(inner_self, session_id, issuer, audience, subject, now):
                row = outer.sessions.get(session_id)
                if row is None or row["issuer"] != issuer or row["audience"] != audience or row["subject"] != subject:
                    return None
                return dict(row)

        self.audit = RecordingAuditStore()
        service = GatewayService(
            GatewaySettings(), RunnerStore(str(root / "gateway.sqlite3")), object()
        )
        service.job_store = self.jobs
        service.artifact_store = self.artifacts
        service.edge_session_store = TestEdgeSessionStore()
        service.authorization_audit_store = self.audit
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

    def headers(self, method, path, tenant="a", extra=None):
        is_a = tenant == "a"
        subject = self.subject_a if is_a else self.subject_b
        session = "session-tenant-a" if is_a else "session-tenant-b"
        timestamp = str(int(time.time()))
        nonce = secrets.token_urlsafe(24)
        canonical = "\n".join((
            "2", self.ISSUER, self.AUDIENCE, method, urlparse(path).path,
            subject, "member", session, timestamp, nonce,
        )).encode("utf-8")
        signature = hmac.new(self.secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
        result = {
            "X-DCP-Identity-Version": "2",
            "X-DCP-Issuer": self.ISSUER,
            "X-DCP-Audience": self.AUDIENCE,
            "X-DCP-User": subject,
            "X-DCP-Role": "member",
            "X-DCP-Session": session,
            "X-DCP-Auth-Timestamp": timestamp,
            "X-DCP-Auth-Nonce": nonce,
            "X-DCP-Auth-Signature": signature,
        }
        if extra:
            result.update(extra)
        return result

    def request(self, method, path, tenant="a", headers=None):
        request = Request(
            self.base + path,
            method=method,
            headers=self.headers(method, path, tenant=tenant, extra=headers),
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, response.headers, response.read()
        except HTTPError as exc:
            try:
                return exc.code, exc.headers, exc.read()
            finally:
                exc.close()

    def test_tenant_owner_downloads_own_artifact_with_audited_parent_ownership(self):
        path = "/api/artifacts/" + self.artifact_a["id"] + "/download"
        status, headers, body = self.request("GET", path, tenant="a")
        self.assertEqual(status, 200)
        self.assertEqual(body, self.payload_a)
        self.assertEqual(headers.get("ETag"), '"' + self.artifact_a["sha256"] + '"')
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "allow")
        self.assertTrue(event["details"]["resource_owner_verified"])

    def test_tenant_owner_lists_own_artifact_metadata_with_audited_parent_ownership(self):
        path = "/api/jobs/" + self.job_a["id"] + "/artifacts"
        status, _, body = self.request("GET", path, tenant="a")
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertEqual(
            [item["id"] for item in payload["artifacts"]],
            [self.artifact_a["id"]],
        )
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "allow")
        self.assertEqual(event["resource_kind"], "job")
        self.assertEqual(event["resource_id"], self.job_a["id"])
        self.assertEqual(event["route_template"], "/api/jobs/{job_id}/artifacts")
        self.assertTrue(event["details"]["resource_owner_verified"])

    def test_foreign_tenant_artifact_list_is_hidden_before_store_read_with_forged_selectors(self):
        path = (
            "/api/jobs/" + self.job_b["id"] + "/artifacts?tenant_id=" + self.tenant_a
        )
        original_list = self.artifacts.list_for_owner
        listed = []
        self.artifacts.list_for_owner = (
            lambda job_id, owner: listed.append(job_id) or original_list(job_id, owner)
        )
        status, _, body = self.request(
            "GET", path, tenant="a",
            headers={
                "X-DCP-Tenant": self.tenant_b,
                "X-DCP-Tenant-ID": self.tenant_b,
                "X-DCP-Principal": self.principal_b,
                "X-DCP-Principal-ID": self.principal_b,
            },
        )
        self.assertEqual(status, 404)
        self.assertIn(b"artifact not found", body)
        self.assertEqual(listed, [])
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "resource.not_found_or_denied")
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_artifact_list_audit_outage_fails_before_store_read(self):
        path = "/api/jobs/" + self.job_a["id"] + "/artifacts"
        original_list = self.artifacts.list_for_owner
        listed = []
        self.artifacts.list_for_owner = (
            lambda job_id, owner: listed.append(job_id) or original_list(job_id, owner)
        )
        self.audit.fail_writes = True
        status, _, _ = self.request("GET", path, tenant="a")
        self.assertEqual(status, 503)
        self.assertEqual(listed, [])

    def test_membership_revoked_after_artifact_parent_lookup_is_denied_before_list(self):
        path = "/api/jobs/" + self.job_a["id"] + "/artifacts"
        original_get_for_owner = self.jobs.get_for_owner
        original_list = self.artifacts.list_for_owner
        listed = []

        def lookup_then_revoke(job_id, owner):
            row = original_get_for_owner(job_id, owner)
            self.sessions.pop("session-tenant-a", None)
            return row

        self.jobs.get_for_owner = lookup_then_revoke
        self.artifacts.list_for_owner = (
            lambda job_id, owner: listed.append(job_id) or original_list(job_id, owner)
        )
        status, _, body = self.request("GET", path, tenant="a")

        self.assertEqual(status, 401)
        self.assertIn(b"authenticated dashboard session required", body)
        self.assertEqual(listed, [])
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "session.revoked_or_membership_changed")
        self.assertFalse(event["details"]["resource_owner_verified"])


    def test_foreign_tenant_artifact_get_is_hidden_before_blob_open_even_with_forged_selectors(self):
        path = "/api/artifacts/" + self.artifact_b["id"] + "/download?tenant_id=" + self.tenant_a
        original_open = self.artifacts.open_for_owner
        opened = []
        self.artifacts.open_for_owner = lambda artifact_id, owner: opened.append(artifact_id) or original_open(artifact_id, owner)
        status, _, body = self.request(
            "GET", path, tenant="a",
            headers={
                "X-DCP-Tenant": self.tenant_b,
                "X-DCP-Tenant-ID": self.tenant_b,
                "X-DCP-Principal": self.principal_b,
                "X-DCP-Principal-ID": self.principal_b,
            },
        )
        self.assertEqual(status, 404)
        self.assertIn(b"artifact not found", body)
        self.assertEqual(opened, [])
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "deny")
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_foreign_tenant_head_and_range_download_are_denied_before_blob_open(self):
        artifact_id = self.artifact_b["id"]
        original_open = self.artifacts.open_for_owner
        opened = []
        self.artifacts.open_for_owner = lambda artifact, owner: opened.append(artifact) or original_open(artifact, owner)
        status, _, _ = self.request(
            "HEAD", "/api/artifacts/" + artifact_id + "/download", tenant="a"
        )
        self.assertEqual(status, 404)
        status, _, _ = self.request(
            "GET", "/api/artifacts/" + artifact_id + "/download",
            tenant="a", headers={"Range": "bytes=0-3"},
        )
        self.assertEqual(status, 404)
        self.assertEqual(opened, [])

    def test_range_request_for_owned_artifact_returns_only_requested_bytes(self):
        path = "/api/artifacts/" + self.artifact_a["id"] + "/download"
        status, headers, body = self.request(
            "GET", path, tenant="a", headers={"Range": "bytes=2-7"}
        )
        self.assertEqual(status, 206)
        self.assertEqual(body, self.payload_a[2:8])
        self.assertEqual(headers.get("Content-Range"), f"bytes 2-7/{len(self.payload_a)}")

    def test_authorization_audit_outage_fails_before_opening_owned_artifact(self):
        path = "/api/artifacts/" + self.artifact_a["id"] + "/download"
        original_open = self.artifacts.open_for_owner
        opened = []
        self.artifacts.open_for_owner = lambda artifact, owner: opened.append(artifact) or original_open(artifact, owner)
        self.audit.fail_writes = True
        status, _, _ = self.request("GET", path, tenant="a")
        self.assertEqual(status, 503)
        self.assertEqual(opened, [])


    def test_membership_revoked_after_parent_lookup_is_denied_before_blob_open(self):
        path = "/api/artifacts/" + self.artifact_a["id"] + "/download"
        original_get_for_owner = self.jobs.get_for_owner
        original_open = self.artifacts.open_for_owner
        opened = []

        def lookup_then_revoke(job_id, owner):
            row = original_get_for_owner(job_id, owner)
            # Deterministically revoke the canonical session after parent ownership
            # is established but before the Gateway's mandatory revalidation point.
            self.sessions.pop("session-tenant-a", None)
            return row

        self.jobs.get_for_owner = lookup_then_revoke
        self.artifacts.open_for_owner = lambda artifact_id, owner: opened.append(artifact_id) or original_open(artifact_id, owner)

        status, _, body = self.request("GET", path, tenant="a")

        self.assertEqual(status, 401)
        self.assertIn(b"authenticated dashboard session required", body)
        self.assertEqual(opened, [])
        event = self.audit.events[-1]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "session.revoked_or_membership_changed")
        self.assertFalse(event["details"]["resource_owner_verified"])


    def test_artifact_download_closes_open_handle_when_client_disconnects(self):
        class TrackingHandle:
            def __init__(self):
                self.closed = False
                self.position = 0

            def seek(self, position):
                self.position = position

            def read(self, size):
                return b"abc"

            def close(self):
                self.closed = True

        class BrokenPipeWriter:
            def write(self, payload):
                raise BrokenPipeError("simulated client disconnect")

        class EmptyHeaders:
            def get_all(self, name, default=None):
                return [] if default is None else default

            def get(self, name, default=None):
                return default

        class FakeHandler:
            command = "GET"
            headers = EmptyHeaders()

            def __init__(self, artifact_store):
                self._artifact_store = artifact_store
                self.wfile = BrokenPipeWriter()
                self.responses = []

            def proxy_identity(self):
                return {"role": "owner"}

            def artifact_store(self):
                return self._artifact_store

            def send_response(self, status):
                self.responses.append(("status", status))

            def send_header(self, name, value):
                self.responses.append((name, value))

            def end_headers(self):
                self.responses.append(("headers-ended", True))

            def send_json(self, status, payload):
                self.responses.append(("json", status, payload))

        handle = TrackingHandle()

        class TrackingArtifactStore:
            def open_for_owner(self, artifact_id, owner):
                return (
                    {"id": artifact_id, "name": "tiny.bin", "size": 3,
                     "sha256": hashlib.sha256(b"abc").hexdigest()},
                    handle,
                )

        service = GatewayService(
            GatewaySettings(), RunnerStore(str(Path(self.temp.name) / "disconnect.sqlite3")),
            object(),
        )
        handler_class = make_handler(
            service,
            token="unused-server-token",
            proxy_secret=self.secret,
            public_origin="https://dcp.example.test",
            # This unit test exercises stream cleanup after authorization has
            # already succeeded; FakeHandler supplies that authorized identity.
            # Do not configure OIDC here, which correctly requires a durable
            # edge-session store and is covered by the HTTP integration fixture.
            identity_mode="local-owner",
        )
        fake = FakeHandler(TrackingArtifactStore())

        handler_class.serve_artifact_download(fake, "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")

        self.assertTrue(handle.closed)
        self.assertIn(("status", 200), fake.responses)


if __name__ == "__main__":
    unittest.main()
