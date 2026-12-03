from __future__ import annotations

import re
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PREPARATION_SCRIPT = (
    REPOSITORY_ROOT
    / "scripts"
    / "Prepare-DCP-Windows-PSEC-TrustedRuntime.ps1"
)


class WindowsPsecTrustedRuntimePreparationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PREPARATION_SCRIPT.read_text(encoding="utf-8")

    def test_preparation_requires_at_least_five_gib_free_on_program_files_volume(self):
        self.assertRegex(
            self.source,
            r"(?m)^\s*\$minimumFreeBytes\s*=\s*\[long\]5GB\s*$",
        )
        self.assertIn("at least 5120 MiB is required", self.source)
        self.assertNotRegex(
            self.source,
            r"(?m)^\s*\$minimumFreeBytes\s*=\s*\[long\]1GB\s*$",
        )

    def test_free_space_gate_precedes_creation_of_trusted_runtime_root(self):
        guard = self.source.index(
            "if ($programFilesDrive.AvailableFreeSpace -lt $minimumFreeBytes)"
        )
        create_runtime_root = self.source.index(
            "New-Item -ItemType Directory -Path $dcpRoot"
        )
        self.assertLess(guard, create_runtime_root)


if __name__ == "__main__":
    unittest.main()
