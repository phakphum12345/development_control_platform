"""HTTP denial-before-side-effect tests for tenant-owned Runner artifact upload."""

import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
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


class TrackingArtifactStore(ArtifactStore):
    def __init__(self, root):
        super().__init__(root)
        self.store_calls = 0

    def store(self, *args, **kwargs):
        self.store_calls += 1
        return super().store(*args, **kwargs)


class TenantRunnerArtifactUploadHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.tenant_id = "11111111-1111-4111-8111-111111111111"
        self.principal_id = "22222222-2222-4222-8222-222222222222"
        self.jobs = JobStore(root / "jobs.sqlite3")
        self.artifacts = TrackingArtifactStore(root / "artifacts")
        self.job, _ = self.jobs.create_for_tenant(
            {
                "repository": "owner/private-tenant-repo",
                "commit_sha": "a" * 40,
                "target": "build_static_web",
            },
            "tenant-runner-upload-denial-0001",
            tenant_id=self.tenant_id,
            principal_id=self.principal_id,
        )
        self.runner_id = "tenant-upload-runner"
        self.runner_token = "tenant-runner-upload-token-" + ("x" * 40)
        service = GatewayService(
            GatewaySettings(),
            RunnerStore(str(root / "gateway.sqlite3")),
            object(),
        )
        self.audit = RecordingAuditStore()
        service.job_store = self.jobs
        service.artifact_store = self.artifacts
        service.authorization_audit_store = self.audit
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(
                service,
                token="unused-server-token",
                proxy_secret="tenant-runner-upload-proxy-secret-" + ("y" * 32),
                public_origin="https://dcp.example.test",
                runner_tokens={self.runner_id: self.runner_token},
                identity_mode="local-owner",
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

    def test_runner_credential_and_forged_lease_generation_cannot_upload_to_tenant_job(self):
        payload = b"tenant-private-artifact"
        request = Request(
            self.base + "/v1/runner/" + self.job["id"] + "/artifacts",
            data=payload,
            method="POST",
            headers={
                "Authorization": "Bearer " + self.runner_token,
                "Content-Type": "application/octet-stream",
                "Content-Length": str(len(payload)),
                "X-DCP-Lease-Generation": "1",
                "X-DCP-Artifact-Name": "tenant-private.zip",
            },
        )

        try:
            with urlopen(request, timeout=5) as response:
                status, body = response.status, response.read()
        except HTTPError as exc:
            try:
                status, body = exc.code, exc.read()
            finally:
                exc.close()

        self.assertEqual(status, 409)
        self.assertIn(
            b"Runner does not own the current fenced Job lease",
            body,
        )
        self.assertEqual(self.artifacts.store_calls, 0)
        self.assertEqual(len(self.audit.events), 1)
        event = self.audit.events[0]
        self.assertEqual(event["actor_kind"], "worker")
        self.assertEqual(event["actor_id"], self.runner_id)
        self.assertEqual(event["tenant_scope"], "tenant")
        self.assertEqual(event["tenant_id"], self.tenant_id)
        self.assertEqual(event["resource_kind"], "job")
        self.assertEqual(event["resource_id"], self.job["id"])
        self.assertEqual(event["action"], "runner.artifact_upload")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "tenant.execution_grant_required")
        self.assertEqual(event["route_template"], "/v1/runner/{job_id}/artifacts")
        self.assertEqual(event["http_method"], "POST")
        self.assertEqual(event["details"]["http_status"], 409)
        self.assertFalse(event["details"]["resource_owner_verified"])
        with self.artifacts._db() as db:
            count = db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0]
        self.assertEqual(count, 0)
        self.assertFalse((self.artifacts.root / self.job["id"]).exists())

    def test_audit_outage_fails_closed_before_artifact_store_access(self):
        self.audit.fail_writes = True
        payload = b"tenant-private-artifact"
        request = Request(
            self.base + "/v1/runner/" + self.job["id"] + "/artifacts",
            data=payload,
            method="POST",
            headers={
                "Authorization": "Bearer " + self.runner_token,
                "Content-Type": "application/octet-stream",
                "Content-Length": str(len(payload)),
                "X-DCP-Lease-Generation": "1",
                "X-DCP-Artifact-Name": "tenant-private.zip",
            },
        )
        try:
            with urlopen(request, timeout=5) as response:
                status, body = response.status, response.read()
        except HTTPError as exc:
            try:
                status, body = exc.code, exc.read()
            finally:
                exc.close()

        self.assertEqual(status, 503)
        self.assertEqual(body, b'{"error":"authorization audit unavailable"}')
        self.assertEqual(self.audit.events, [])
        self.assertEqual(self.artifacts.store_calls, 0)
        with self.artifacts._db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0], 0)
        self.assertFalse((self.artifacts.root / self.job["id"]).exists())


if __name__ == "__main__":
    unittest.main()
