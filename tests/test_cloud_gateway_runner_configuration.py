"""Gateway Runner registry environment configuration tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.cloud_gateway.server import _runner_registry_from_environment


class RunnerRegistryEnvironmentConfigurationTests(unittest.TestCase):
    def test_defaults_preflight_ttl_independently_from_heartbeat_ttl(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {}, clear=True):
            registry = _runner_registry_from_environment(str(Path(tmp) / "gateway.sqlite3"))
        self.assertEqual(registry.stale_after_seconds, 60)
        self.assertEqual(registry.preflight_max_age_seconds, 86400)

    def test_gateway_environment_overrides_preflight_and_heartbeat_ttls_separately(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {
            "DCP_GATEWAY_RUNNER_STALE_SECONDS": "120",
            "DCP_GATEWAY_RUNNER_PREFLIGHT_MAX_AGE_SECONDS": "7200",
        }, clear=True):
            registry = _runner_registry_from_environment(str(Path(tmp) / "gateway.sqlite3"))
        self.assertEqual(registry.stale_after_seconds, 120)
        self.assertEqual(registry.preflight_max_age_seconds, 7200)

    def test_gateway_environment_uses_custom_runner_database_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            custom = str(Path(tmp) / "custom-runners.sqlite3")
            with patch.dict("os.environ", {"DCP_GATEWAY_RUNNERS_DATABASE": custom}, clear=True):
                registry = _runner_registry_from_environment(str(Path(tmp) / "gateway.sqlite3"))
        self.assertEqual(registry.path, custom)

    def test_invalid_preflight_ttl_fails_gateway_configuration(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {
            "DCP_GATEWAY_RUNNER_PREFLIGHT_MAX_AGE_SECONDS": "59",
        }, clear=True):
            with self.assertRaisesRegex(ValueError, "preflight_max_age_seconds"):
                _runner_registry_from_environment(str(Path(tmp) / "gateway.sqlite3"))


if __name__ == "__main__":
    unittest.main()
