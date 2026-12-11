"""Integration coverage for lifecycle heartbeats during blocking Runner I/O."""

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path

from http.server import ThreadingHTTPServer

from tools.cloud_gateway.artifacts import ArtifactStore
from tools.cloud_gateway.job_control import JobStore
from tools.cloud_gateway.runner_registry import RunnerRegistry
from tools.cloud_gateway.server import make_handler
from tools.cloud_gateway.terminal_grants import TerminalGrantStore
from tools.local_runner_agent.client import GatewayClient, RunnerAgentConfig
from tools.local_runner_agent.execution import FlutterBuildExecutor
from tools.local_runner_agent.pipeline import RunnerPipeline
from tools.local_runner_agent.workspace import WorkspaceManager


TOKEN = "runner-heartbeat-io-integration-token-long-enough"


class _Service:
    def __init__(self, jobs, artifacts, registry):
        self.job_store = jobs
        self.artifact_store = artifacts
        self.runner_registry = registry
        self.terminal_grant_store = None


class _FixtureCheckout:
    def __init__(self, manager, delay_seconds=0):
        self.manager = manager
        self.delay_seconds = delay_seconds

    def checkout(self, job_id, worker_id, repository, commit_sha):
        if self.delay_seconds:
            time.sleep(self.delay_seconds)
        source = self.manager.get(job_id, worker_id) / "source"
        source.mkdir()
        (source / "pubspec.yaml").write_text("name: heartbeat_fixture\n", encoding="utf-8")
        (source / "lib").mkdir()
        (source / "lib" / "main.dart").write_text("void main() {}\n", encoding="utf-8")
        return source


class _CountingClient:
    def __init__(self, client, fail_after_first_heartbeat=False):
        self._client = client
        self._lock = threading.Lock()
        self.job_heartbeats = 0
        self.worker_heartbeats = 0
        self.fail_after_first_heartbeat = fail_after_first_heartbeat

    def __getattr__(self, name):
        return getattr(self._client, name)

    def heartbeat(self, job_id, lease_seconds):
        with self._lock:
            self.job_heartbeats += 1
            count = self.job_heartbeats
        if self.fail_after_first_heartbeat and count > 1:
            raise OSError("simulated heartbeat transport failure")
        return self._client.heartbeat(job_id, lease_seconds)

    def heartbeat_worker(self):
        with self._lock:
            self.worker_heartbeats += 1
        return self._client.heartbeat_worker()

    def counts(self):
        with self._lock:
            return self.job_heartbeats, self.worker_heartbeats


class RunnerHeartbeatLongIOIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.jobs = JobStore(str(self.root / "jobs.sqlite3"))
        self.artifacts = ArtifactStore(self.root / "artifacts")
        self.registry = RunnerRegistry(self.root / "runners.sqlite3")
        service = _Service(self.jobs, self.artifacts, self.registry)
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            make_handler(service, "internal-gateway-token", runner_tokens={"runner-heartbeat-io": TOKEN}),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.client = GatewayClient(RunnerAgentConfig(
            gateway_url=f"http://127.0.0.1:{self.server.server_port}",
            worker_id="runner-heartbeat-io",
            token=TOKEN,
        ))
        self.manager = WorkspaceManager(self.root / "workspaces")

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def _create_job(self, target, key):
        job, created = self.jobs.create_platform({
            "repository": "owner/heartbeat-fixture",
            "commit_sha": "a" * 40,
            "target": target,
        }, key)
        self.assertTrue(created)
        return job

    def _fake_flutter(self, script):
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        executable = bin_dir / "flutter"
        executable.write_text(script, encoding="utf-8")
        executable.chmod(0o700)
        return str(bin_dir) + os.pathsep + os.environ.get("PATH", "")

    @unittest.skipIf(os.name == "nt", "POSIX fixture executable used for deterministic process tests")
    def test_job_and_runner_leases_renew_during_checkout_and_artifact_upload(self):
        job = self._create_job("build_android", "heartbeat-long-io-checkout-upload-001")
        counted = _CountingClient(self.client)
        old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = self._fake_flutter(
            "#!/bin/sh\n"
            "mkdir -p build/app/outputs/flutter-apk\n"
            "printf 'heartbeat-fixture-apk' > build/app/outputs/flutter-apk/app-release.apk\n"
            "exit 0\n"
        )

        class SlowUploadClient(_CountingClient):
            def upload_artifact(self, *args, **kwargs):
                time.sleep(5.5)
                return self._client.upload_artifact(*args, **kwargs)

        client = SlowUploadClient(counted)
        try:
            pipeline = RunnerPipeline(
                client,
                self.manager,
                _FixtureCheckout(self.manager, delay_seconds=5.5),
                FlutterBuildExecutor(self.manager, enabled=True, timeout_seconds=15),
                heartbeat_interval_seconds=5,
                trusted_repositories={"owner/heartbeat-fixture"},
                capabilities={"flutter", "linux", "android"},
            )
            result = pipeline.run_once()
        finally:
            os.environ["PATH"] = old_path

        self.assertEqual(result["outcome"], "succeeded", result)
        job_heartbeats, worker_heartbeats = counted.counts()
        self.assertGreaterEqual(job_heartbeats, 3, "expected immediate, checkout-period, upload-period/final heartbeats")
        self.assertGreaterEqual(worker_heartbeats, 3, "Runner liveness must renew alongside the Job lease")
        artifact = result["result"]["artifact"]
        metadata, handle = self.artifacts.open(artifact["id"])
        with handle:
            self.assertEqual(handle.read(), b"heartbeat-fixture-apk")
        self.assertEqual(metadata["sha256"], artifact["sha256"])
        self.assertEqual(self.jobs.get(job["id"])["state"], "succeeded")

    def test_heartbeat_loss_during_checkout_fails_closed_without_starting_build(self):
        job = self._create_job("build_android", "heartbeat-loss-during-checkout-001")
        counted = _CountingClient(self.client, fail_after_first_heartbeat=True)

        class NeverRunExecutor:
            log = None

            def run(self, *args, **kwargs):
                raise AssertionError("build must not start after heartbeat ownership is lost")

        host_os = "windows" if os.name == "nt" else "linux"
        pipeline = RunnerPipeline(
            counted,
            self.manager,
            _FixtureCheckout(self.manager, delay_seconds=5.5),
            NeverRunExecutor(),
            heartbeat_interval_seconds=5,
            trusted_repositories={"owner/heartbeat-fixture"},
            worker_os=host_os,
            capabilities={"flutter", host_os, "android"},
        )
        result = pipeline.run_once()

        self.assertEqual(result["outcome"], "unconfirmed", result)
        self.assertEqual(result["error"], "JOB_FINISH_NOT_CONFIRMED")
        job_heartbeats, _ = counted.counts()
        self.assertGreaterEqual(job_heartbeats, 2, "the periodic heartbeat must fail while checkout is blocked")
        self.assertEqual(self.jobs.get(job["id"])["state"], "running")


if __name__ == "__main__":
    unittest.main()
