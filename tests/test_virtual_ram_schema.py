"""JSON Schema conformance tests for the Virtual RAM config contract."""
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads(
    (ROOT / "schemas" / "virtual-ram-config.schema.json").read_text(encoding="utf-8")
)


class VirtualRAMSchemaTests(unittest.TestCase):
    def test_schema_is_valid_and_accepts_inert_custom_config(self):
        Draft202012Validator.check_schema(SCHEMA)
        candidate = {
            "schema_version": 1,
            "config_id": "123e4567-e89b-42d3-a456-426614174000",
            "revision": 1,
            "preset": "custom",
            "deployment_surfaces": ["dcp_control_panel", "research_os_integration"],
            "interfaces": ["graphical_ui", "command_line", "rest_api", "automatic_control"],
            "modes": ["manual", "automatic", "scheduled", "adaptive"],
            "capabilities": ["physical_ram_monitor", "linux_zram", "windows_pagefile"],
            "governance": {
                "preview_before_apply": True,
                "backup_configuration": True,
                "rollback": True,
                "audit_log_view": True,
                "permission_management_ui": True,
            },
        }
        Draft202012Validator(SCHEMA).validate(candidate)

    def test_governance_preferences_cannot_be_mistaken_for_enforcement_switches(self):
        governance = SCHEMA["properties"]["governance"]
        self.assertIn("audit_log_view", governance["required"])
        self.assertIn("permission_management_ui", governance["required"])
        self.assertIn("mandatory audit recording", governance["description"])
        self.assertIn("cannot disable DCP authorization", SCHEMA["description"])

    def test_schema_rejects_unknown_authority_and_executor_fields(self):
        candidate = {
            "schema_version": 1,
            "config_id": "123e4567-e89b-42d3-a456-426614174000",
            "revision": 1,
            "preset": "custom",
            "deployment_surfaces": [],
            "interfaces": [],
            "modes": [],
            "capabilities": [],
            "governance": {
                "preview_before_apply": True,
                "backup_configuration": True,
                "rollback": True,
                "audit_log_view": True,
                "permission_management_ui": True,
                "run_as_root": True,
            },
            "tenant_id": "untrusted",
            "command": "change-host-memory",
        }
        self.assertGreater(len(list(Draft202012Validator(SCHEMA).iter_errors(candidate))), 0)

    def test_schema_rejects_uuid_with_trailing_newline(self):
        candidate = {
            "schema_version": 1,
            "config_id": "123e4567-e89b-42d3-a456-426614174000\\n",
            "revision": 1,
            "preset": "custom",
            "deployment_surfaces": [],
            "interfaces": [],
            "modes": [],
            "capabilities": [],
            "governance": {
                "preview_before_apply": True,
                "backup_configuration": True,
                "rollback": True,
                "audit_log_view": True,
                "permission_management_ui": True,
            },
        }
        self.assertGreater(len(list(Draft202012Validator(SCHEMA).iter_errors(candidate))), 0)

    def test_schema_rejects_noncanonical_uuid_even_without_format_checker(self):
        candidate = {
            "schema_version": 1,
            "config_id": "NOT-A-UUID",
            "revision": 1,
            "preset": "custom",
            "deployment_surfaces": [],
            "interfaces": [],
            "modes": [],
            "capabilities": [],
            "governance": {
                "preview_before_apply": True,
                "backup_configuration": True,
                "rollback": True,
                "audit_log_view": True,
                "permission_management_ui": True,
            },
        }
        self.assertGreater(len(list(Draft202012Validator(SCHEMA).iter_errors(candidate))), 0)


if __name__ == "__main__":
    unittest.main()
