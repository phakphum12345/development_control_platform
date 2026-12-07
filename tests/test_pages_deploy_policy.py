import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "deploy-pages.yml"


class PagesDeploymentApprovalTests(unittest.TestCase):
    def test_pages_deployment_requires_explicit_manual_confirmation(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", source)
        self.assertIn("confirm_deployment:", source)
        self.assertIn("required: true", source)
        self.assertIn("default: false", source)
        self.assertIn("if: ${{ inputs.confirm_deployment == true }}", source)
        self.assertNotIn("\n  push:\n", source)


if __name__ == "__main__":
    unittest.main()
