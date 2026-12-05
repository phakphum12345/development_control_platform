"""Guard the Windows Local Auth Proxy E2E fixture against ReFS-backed RUNNER_TEMP."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github" / "workflows" / "local-first-emulator.yml").read_text(encoding="utf-8")


class LocalAuthProxyWorkflowFixtureTests(unittest.TestCase):
    def test_owner_credential_fixture_uses_the_ntfs_localappdata_state_root(self):
        self.assertIn(
            "$env:DCP_LOCAL_AUTH_CREDENTIAL_FILE = Join-Path (Join-Path $env:LOCALAPPDATA 'DCP') 'owner-auth.json'",
            WORKFLOW,
        )
        self.assertNotIn(
            "$env:DCP_LOCAL_AUTH_CREDENTIAL_FILE = Join-Path $env:RUNNER_TEMP",
            WORKFLOW,
        )


if __name__ == "__main__":
    unittest.main()
