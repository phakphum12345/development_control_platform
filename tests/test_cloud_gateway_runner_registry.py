"""Local Runner registry and capability-aware queue tests."""
import os
import sqlite3
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from tools.cloud_gateway.job_control import JobStore
from tools.cloud_gateway.runner_registry import (
    RunnerRegistry, RunnerRegistryOwnershipMigrationRequired,
    WorkerNotFound, migrate_runner_registry_ownership,
)


class RunnerRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.registry = RunnerRegistry(
            self.root / "runners.sqlite3",
            stale_after_seconds=15,
            preflight_max_age_seconds=60,
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_register_heartbeat_drain_enable_and_target_capabilities(self):
        row = self.registry.register("runner-linux", "linux", ["flutter", "linux", "android", "web"])
        self.assertEqual(row["state"], "online")
        targets = self.registry.allowed_targets("runner-linux")
        self.assertIn("test", targets)
        self.assertIn("build_android", targets)
        self.assertIn("build_web", targets)
        self.assertNotIn("build_macos", targets)

        drained = self.registry.drain("runner-linux")
        self.assertEqual(drained["state"], "draining")
        self.assertEqual(self.registry.allowed_targets("runner-linux"), [])
        self.assertEqual(self.registry.heartbeat("runner-linux")["state"], "draining")
        enabled = self.registry.enable("runner-linux")
        self.assertEqual(enabled["state"], "online")
        self.assertIn("build_android", self.registry.allowed_targets("runner-linux"))

    def test_enrollment_records_host_offline_until_agent_starts(self):
        enrolled = self.registry.register(
            "runner-enrolled", "windows", ["flutter", "windows"], online=False
        )
        self.assertEqual(enrolled["state"], "offline")
        self.assertEqual(self.registry.allowed_targets("runner-enrolled"), [])

        active = self.registry.register(
            "runner-enrolled", "windows", ["flutter", "windows"], online=True
        )
        self.assertEqual(active["state"], "online")
        self.assertIn("build_windows", self.registry.allowed_targets("runner-enrolled"))

    def test_windows_host_without_windows_toolchain_can_only_claim_verified_targets(self):
        self.registry.register(
            "windows-android-only", "windows", ["flutter", "android", "web"]
        )
        targets = self.registry.allowed_targets("windows-android-only")
        self.assertIn("test", targets)
        self.assertIn("build_android", targets)
        self.assertIn("build_web", targets)
        self.assertNotIn("build_windows", targets)
        self.assertIn("build", targets)

        self.registry.register("windows-flutter-only", "windows", ["flutter", "web"])
        flutter_targets = self.registry.allowed_targets("windows-flutter-only")
        self.assertIn("test", flutter_targets)
        self.assertIn("build_web", flutter_targets)
        self.assertNotIn("build", flutter_targets)
        self.assertNotIn("package", flutter_targets)


    def test_node_web_only_runner_can_register_and_receive_web_jobs(self):
        row = self.registry.register("node-web-runner", "linux", ["web"])
        self.assertEqual(row["state"], "online")
        targets = self.registry.allowed_targets("node-web-runner")
        self.assertIn("build_static_web", targets)
        self.assertIn("build_vite", targets)
        self.assertIn("build_next", targets)
        self.assertIn("build_angular", targets)
        self.assertNotIn("test", targets)
        self.assertNotIn("build_android", targets)

    def test_playwright_target_requires_explicit_web_and_browser_capabilities(self):
        self.registry.register("web-no-browser", "linux", ["web"])
        self.assertNotIn("test_static_web", self.registry.allowed_targets("web-no-browser"))
        self.registry.register("web-playwright", "linux", ["web", "playwright"])
        targets = self.registry.allowed_targets("web-playwright")
        self.assertIn("build_static_web", targets)
        self.assertIn("test_static_web", targets)
        self.assertNotIn("test", targets)

    def test_terminal_jobs_require_explicit_terminal_runner_capability(self):
        self.registry.register("runner-no-terminal", "linux", ["flutter", "linux"])
        self.assertNotIn("terminal_script", self.registry.allowed_targets("runner-no-terminal"))
        self.registry.register("runner-terminal", "linux", ["flutter", "linux", "terminal"])
        self.assertIn("terminal_script", self.registry.allowed_targets("runner-terminal"))

    def test_stale_runner_is_reported_offline_and_cannot_claim(self):
        self.registry.register("runner-stale", "linux", ["flutter", "linux"])
        with self.registry.db() as conn:
            conn.execute(
                "UPDATE local_runners SET last_seen='2000-01-01T00:00:00+00:00' WHERE worker_id=?",
                ("runner-stale",),
            )
        self.assertEqual(self.registry.get("runner-stale")["state"], "offline")
        self.assertEqual(self.registry.allowed_targets("runner-stale"), [])

    def test_rejects_invalid_worker_capabilities(self):
        with self.assertRaises(ValueError):
            self.registry.register("../worker", "linux", ["flutter", "linux"])
        with self.assertRaises(ValueError):
            self.registry.register("runner-bad", "linux", ["flutter", "macos"])
        with self.assertRaises(ValueError):
            self.registry.register("runner-bad", "linux", ["flutter", "linux", "unknown"])

    def test_unknown_worker_operations_are_not_silently_accepted(self):
        with self.assertRaises(WorkerNotFound):
            self.registry.heartbeat("unknown-worker")
        with self.assertRaises(WorkerNotFound):
            self.registry.drain("unknown-worker")


    def test_ios_target_requires_explicit_ios_capability_on_macos(self):
        self.registry.register("runner-mac", "macos", ["flutter", "macos"])
        self.assertIn("build_macos", self.registry.allowed_targets("runner-mac"))
        self.assertNotIn("build_ios", self.registry.allowed_targets("runner-mac"))
        self.registry.register("runner-mac", "macos", ["flutter", "macos", "ios"])
        self.assertIn("build_ios", self.registry.allowed_targets("runner-mac"))


    def _preflight_report(self, host_os="linux"):
        return {
            "schema_version": 1,
            "host_os": host_os,
            "tools": {
                "python": {"installed": True, "version": "3.12.0"},
                "git": {"installed": True, "version": "git version 2.0"},
                "flutter": {"installed": True, "version": "Flutter 3.50.1"},
                "android_sdk": {"installed": True, "version": "/home/private-user/Android/Sdk"},
            },
            "detected_capabilities": ["flutter", "web", "android"],
            "missing_required_tools": [],
            "minimum_agent_prerequisites_met": True,
            "execution_enabled": False,
            "gateway_contacted": False,
        }

    def test_authenticated_preflight_report_is_stored_without_host_paths(self):
        self.registry.register("runner-report", "linux", ["flutter", "web"], online=False)
        row = self.registry.record_preflight("runner-report", self._preflight_report())
        self.assertEqual(row["state"], "offline")
        self.assertEqual(row["connection_state"], "disconnected")
        self.assertIsNotNone(row["preflight_reported_at"])
        self.assertTrue(row["preflight_report"]["tools"]["android_sdk"]["installed"])
        self.assertEqual(row["preflight_report"]["tools"]["android_sdk"]["version"], "present")
        self.assertNotIn("/home/private-user", str(row["preflight_report"]))

    def test_preflight_freshness_ttl_is_independent_and_bounded(self):
        defaulted = RunnerRegistry(
            self.root / "default-preflight-ttl.sqlite3",
            stale_after_seconds=15,
        )
        defaulted_row = defaulted.register(
            "runner-default-ttl", "linux", ["flutter", "web"], online=False
        )
        self.assertEqual(defaulted_row["preflight_max_age_seconds"], 86400)

        with self.assertRaisesRegex(ValueError, "preflight_max_age_seconds"):
            RunnerRegistry(
                self.root / "invalid-preflight-ttl.sqlite3",
                stale_after_seconds=15,
                preflight_max_age_seconds=59,
            )

        with self.assertRaisesRegex(ValueError, "preflight_max_age_seconds"):
            RunnerRegistry(
                self.root / "boolean-preflight-ttl.sqlite3",
                stale_after_seconds=15,
                preflight_max_age_seconds=True,
            )

    def test_preflight_freshness_is_separate_from_runner_connection_state(self):
        self.registry.register("runner-preflight-fresh", "linux", ["flutter", "web"], online=False)
        row = self.registry.record_preflight("runner-preflight-fresh", self._preflight_report())
        self.assertEqual(row["preflight_evidence_state"], "fresh")
        self.assertGreaterEqual(row["preflight_age_seconds"], 0)
        self.assertEqual(row["preflight_max_age_seconds"], 60)
        self.assertEqual(row["connection_state"], "disconnected")
        self.assertIn("status_observed_at", row)

        with self.registry.db() as conn:
            conn.execute(
                "UPDATE local_runners SET preflight_reported_at=? WHERE worker_id=?",
                ("2000-01-01T00:00:00+00:00", "runner-preflight-fresh"),
            )
        stale = self.registry.get("runner-preflight-fresh")
        self.assertEqual(stale["preflight_evidence_state"], "stale")
        self.assertGreater(stale["preflight_age_seconds"], stale["preflight_max_age_seconds"])
        self.assertEqual(stale["connection_state"], "disconnected")

        connected = self.registry.register(
            "runner-preflight-fresh", "linux", ["flutter", "web"], online=True
        )
        self.assertEqual(connected["connection_state"], "connected")
        self.assertEqual(connected["preflight_evidence_state"], "stale")

    def test_preflight_freshness_is_unknown_for_missing_malformed_or_future_receipt(self):
        self.registry.register("runner-preflight-unknown", "linux", ["flutter", "web"], online=False)
        missing = self.registry.get("runner-preflight-unknown")
        self.assertEqual(missing["preflight_evidence_state"], "not_reported")
        self.assertIsNone(missing["preflight_age_seconds"])

        self.registry.record_preflight("runner-preflight-unknown", self._preflight_report())
        with self.registry.db() as conn:
            conn.execute(
                "UPDATE local_runners SET preflight_reported_at=? WHERE worker_id=?",
                ("not-a-timestamp", "runner-preflight-unknown"),
            )
        malformed = self.registry.get("runner-preflight-unknown")
        self.assertEqual(malformed["preflight_evidence_state"], "unknown")
        self.assertIsNone(malformed["preflight_age_seconds"])

        with self.registry.db() as conn:
            conn.execute(
                "UPDATE local_runners SET preflight_reported_at=? WHERE worker_id=?",
                ("2999-01-01T00:00:00+00:00", "runner-preflight-unknown"),
            )
        future = self.registry.get("runner-preflight-unknown")
        self.assertEqual(future["preflight_evidence_state"], "unknown")
        self.assertIsNone(future["preflight_age_seconds"])

    def test_preflight_storage_redacts_path_like_versions_from_all_tools(self):
        self.registry.register("runner-private-paths", "linux", ["flutter", "web"], online=False)
        report = self._preflight_report()
        report["tools"]["git"]["version"] = "/home/alice/.local/bin/git"
        report["tools"]["flutter"]["version"] = "C:\\Users\\Alice\\src\\flutter\\bin\\flutter.bat"
        report["tools"]["python"] = {"installed": True, "version": "3.12.2"}
        row = self.registry.record_preflight("runner-private-paths", report)
        stored = row["preflight_report"]["tools"]
        self.assertEqual(stored["git"]["version"], "present")
        self.assertEqual(stored["flutter"]["version"], "present")
        self.assertEqual(stored["python"]["version"], "3.12.2")
        self.assertNotIn("alice", str(row["preflight_report"]).lower())
        self.assertNotIn("C:\\", str(row["preflight_report"]))

    def test_preflight_storage_rejects_path_values_in_missing_tool_list(self):
        self.registry.register("runner-private-missing", "linux", ["flutter", "web"], online=False)
        report = self._preflight_report()
        report["missing_required_tools"] = ["/home/alice/private-tool"]
        with self.assertRaisesRegex(ValueError, "report fields are invalid"):
            self.registry.record_preflight("runner-private-missing", report)

    def test_live_runner_connection_is_separate_from_registry_and_authorization(self):
        self.registry.register("runner-live", "linux", ["flutter", "linux"], online=True)
        row = self.registry.get("runner-live")
        self.assertEqual(row["connection_state"], "connected")
        self.assertIsNone(row["preflight_report"])
        self.assertNotIn("authorization", row)

    def test_preflight_report_requires_existing_worker_and_matching_host_capabilities(self):
        with self.assertRaises(WorkerNotFound):
            self.registry.record_preflight("missing-runner", self._preflight_report())
        self.registry.register("runner-windows", "windows", ["flutter", "windows"], online=False)
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.registry.record_preflight("runner-windows", self._preflight_report("linux"))

    def test_preflight_report_rejects_execution_or_gateway_contact_claims(self):
        self.registry.register("runner-unsafe-report", "linux", ["flutter", "web"], online=False)
        report = self._preflight_report()
        report["execution_enabled"] = True
        with self.assertRaisesRegex(ValueError, "read-only"):
            self.registry.record_preflight("runner-unsafe-report", report)

    def test_preflight_report_rejects_unknown_tool_and_malformed_capabilities(self):
        self.registry.register("runner-bad-report", "linux", ["flutter", "web"], online=False)
        report = self._preflight_report()
        report["tools"]["secret_scanner"] = {"installed": True, "version": "x"}
        with self.assertRaisesRegex(ValueError, "unsupported tool"):
            self.registry.record_preflight("runner-bad-report", report)
        report = self._preflight_report()
        report["detected_capabilities"] = ["flutter", "unknown"]
        with self.assertRaisesRegex(ValueError, "fields are invalid"):
            self.registry.record_preflight("runner-bad-report", report)

    def test_legacy_registry_rows_are_quarantined_until_new_enrollment(self):
        import sqlite3
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy-runners.sqlite3"
            with sqlite3.connect(path) as db:
                db.execute("""CREATE TABLE local_runners (
                    worker_id TEXT PRIMARY KEY, host_os TEXT NOT NULL,
                    capabilities TEXT NOT NULL, state TEXT NOT NULL,
                    registered_at TEXT NOT NULL, last_seen TEXT NOT NULL
                )""")
                db.execute(
                    "INSERT INTO local_runners(worker_id,host_os,capabilities,state,registered_at,last_seen) "
                    "VALUES(?,?,?,?,?,?)",
                    ("runner-legacy", "linux", '["linux","web"]', "online",
                     "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
                )
            with self.assertRaises(RunnerRegistryOwnershipMigrationRequired):
                RunnerRegistry(path)
            self.assertTrue(migrate_runner_registry_ownership(path))
            self.assertFalse(migrate_runner_registry_ownership(path))

            upgraded = RunnerRegistry(path)
            with upgraded.db() as conn:
                columns = {row["name"] for row in conn.execute("PRAGMA table_info(local_runners)")}
                row = conn.execute(
                    "SELECT owner_kind FROM local_runners WHERE worker_id='runner-legacy'"
                ).fetchone()
            self.assertIn("preflight_json", columns)
            self.assertIn("preflight_reported_at", columns)
            self.assertEqual(row["owner_kind"], "quarantined")
            self.assertTrue(Path(str(path) + ".pre-platform-owner.bak").is_file())
            self.assertIsNone(upgraded.get("runner-legacy"))
            self.assertEqual(upgraded.list_workers(), [])
            with self.assertRaises(WorkerNotFound):
                upgraded.heartbeat("runner-legacy")

            # The enrollment endpoint authenticates the Runner credential
            # before calling register(); re-enrollment creates a fresh
            # platform-owned registry row rather than mutating owner scope.
            enrolled = upgraded.register(
                "runner-legacy", "linux", ["linux", "web"], online=False
            )
            self.assertEqual(enrolled["state"], "offline")
            with upgraded.db() as conn:
                owner = conn.execute(
                    "SELECT owner_kind FROM local_runners WHERE worker_id='runner-legacy'"
                ).fetchone()[0]
            self.assertEqual(owner, "platform")

    def test_interrupted_runner_migration_rolls_back_and_retries(self):
        import sqlite3
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "interrupted-runners.sqlite3"
            with sqlite3.connect(path) as db:
                db.execute("""CREATE TABLE local_runners (
                    worker_id TEXT PRIMARY KEY, host_os TEXT NOT NULL,
                    capabilities TEXT NOT NULL, state TEXT NOT NULL,
                    registered_at TEXT NOT NULL, last_seen TEXT NOT NULL
                )""")
                db.execute(
                    "INSERT INTO local_runners(worker_id,host_os,capabilities,state,registered_at,last_seen) "
                    "VALUES(?,?,?,?,?,?)",
                    ("runner-interrupted", "linux", '["linux"]', "online",
                     "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
                )

            with mock.patch(
                "tools.cloud_gateway.runner_registry._ensure_runner_owner_schema",
                side_effect=RuntimeError("simulated Runner migration interruption"),
            ):
                with self.assertRaisesRegex(RuntimeError, "simulated Runner migration interruption"):
                    migrate_runner_registry_ownership(path)

            backup = Path(str(path) + ".pre-platform-owner.bak")
            self.assertTrue(backup.is_file())
            with sqlite3.connect(path) as db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(local_runners)")}
                self.assertNotIn("owner_kind", columns)
                self.assertIsNotNone(
                    db.execute(
                        "SELECT 1 FROM local_runners WHERE worker_id='runner-interrupted'"
                    ).fetchone()
                )

            self.assertTrue(migrate_runner_registry_ownership(path))
            registry = RunnerRegistry(path)
            self.assertIsNone(registry.get("runner-interrupted"))
            with registry.db() as db:
                owner = db.execute(
                    "SELECT owner_kind FROM local_runners WHERE worker_id='runner-interrupted'"
                ).fetchone()[0]
            self.assertEqual(owner, "quarantined")

    def test_platform_owner_scope_is_immutable_and_migration_checksum_is_verified(self):
        import sqlite3
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "scoped-runners.sqlite3"
            registry = RunnerRegistry(path)
            registry.register("runner-platform", "linux", ["flutter", "linux"], online=True)
            with registry.db() as conn:
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "UPDATE local_runners SET owner_kind='quarantined' WHERE worker_id=?",
                        ("runner-platform",),
                    )
                conn.execute(
                    "UPDATE runner_registry_migrations SET checksum='wrong' "
                    "WHERE migration_id='runner-registry-platform-owner-v1'"
                )
            with self.assertRaisesRegex(RuntimeError, "checksum mismatch"):
                RunnerRegistry(path)

    def test_runner_migration_refuses_to_overwrite_a_mismatched_backup(self):
        import sqlite3
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy-runners.sqlite3"
            with sqlite3.connect(path) as db:
                db.execute("""CREATE TABLE local_runners (
                    worker_id TEXT PRIMARY KEY, host_os TEXT NOT NULL,
                    capabilities TEXT NOT NULL, state TEXT NOT NULL,
                    registered_at TEXT NOT NULL, last_seen TEXT NOT NULL
                )""")
            backup = Path(str(path) + ".pre-platform-owner.bak")
            with sqlite3.connect(backup) as db:
                db.execute("CREATE TABLE unrelated(value TEXT)")
                db.execute("INSERT INTO unrelated(value) VALUES('preserve-me')")
            if os.name == "posix":
                os.chmod(backup, 0o600)
            with self.assertRaises(FileExistsError):
                migrate_runner_registry_ownership(path)
            with sqlite3.connect(path) as db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(local_runners)")}
                self.assertNotIn("owner_kind", columns)
            with sqlite3.connect(backup) as db:
                self.assertEqual(
                    db.execute("SELECT value FROM unrelated").fetchone()[0],
                    "preserve-me",
                )


    @unittest.skipUnless(os.name == "posix", "POSIX permission check")
    def test_runner_migration_rejects_permissive_matching_backup(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy-runners.sqlite3"
            with sqlite3.connect(path) as source:
                source.execute("""CREATE TABLE local_runners (
                    worker_id TEXT PRIMARY KEY, host_os TEXT NOT NULL,
                    capabilities TEXT NOT NULL, state TEXT NOT NULL,
                    registered_at TEXT NOT NULL, last_seen TEXT NOT NULL
                )""")
            backup = Path(str(path) + ".pre-platform-owner.bak")
            with sqlite3.connect(path) as source, sqlite3.connect(backup) as target:
                source.backup(target)
            os.chmod(backup, 0o644)

            with self.assertRaisesRegex(PermissionError, "owner-only permissions"):
                migrate_runner_registry_ownership(path)

            self.assertEqual(os.stat(backup).st_mode & 0o777, 0o644)
            with sqlite3.connect(path) as db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(local_runners)")}
            self.assertNotIn("owner_kind", columns)


class CapabilityAwareJobClaimTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.jobs = JobStore(str(Path(self.temp.name) / "jobs.sqlite3"))

    def tearDown(self):
        self.temp.cleanup()

    def test_claim_skips_jobs_not_supported_by_runner(self):
        mac_job, _ = self.jobs.create_platform({
            "repository": "owner/repo", "commit_sha": "a" * 40, "target": "build_macos"
        }, "claim-macos-key-001")
        web_job, _ = self.jobs.create_platform({
            "repository": "owner/repo", "commit_sha": "b" * 40, "target": "build_web"
        }, "claim-web-key-0001")
        claimed = self.jobs.claim("linux-runner", 30, ["test", "build_web", "build_linux"])
        self.assertEqual(claimed["id"], web_job["id"])
        self.assertNotEqual(claimed["id"], mac_job["id"])
        self.assertIsNone(self.jobs.claim("linux-runner-2", 30, ["test", "build_linux"]))


if __name__ == "__main__":
    unittest.main()
