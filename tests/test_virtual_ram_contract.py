"""Tests for the inert Virtual RAM configuration contract."""
import copy
import unittest

from tools.virtual_ram.contract import (
    VirtualRAMConfig, VirtualRAMConfigError, canonical_config_json, config_digest, parse_config, validate_config,
)

VALID = {
    "schema_version": 1,
    "config_id": "123e4567-e89b-42d3-a456-426614174000",
    "revision": 1,
    "preset": "custom",
    "deployment_surfaces": ["dcp_control_panel", "research_os_integration"],
    "interfaces": ["graphical_ui", "command_line", "rest_api", "automatic_control"],
    "modes": ["manual", "automatic", "scheduled", "adaptive"],
    "capabilities": [
        "physical_ram_monitor", "linux_zram", "linux_ssd_swap",
        "windows_pagefile", "memory_cache", "memory_pressure_analysis",
        "emergency_stop", "multi_device_management",
    ],
    "governance": {
        "preview_before_apply": True, "backup_configuration": True,
        "rollback": True, "audit_log": True, "permission_control": True,
    },
}


class VirtualRAMContractTests(unittest.TestCase):
    def test_accepts_complete_custom_configuration(self):
        self.assertEqual(validate_config(VALID), VALID)

    def test_validated_result_isolated_from_nested_caller_mutations(self):
        candidate = copy.deepcopy(VALID)
        candidate["governance"]["rollback"] = True
        candidate["metadata"] = {"display_name": "Primary", "description": "Untrusted label"}
        validated = validate_config(candidate)

        candidate["governance"]["rollback"] = False
        candidate["metadata"]["display_name"] = "changed by caller"
        self.assertTrue(validated["governance"]["rollback"])
        self.assertEqual(validated["metadata"]["display_name"], "Primary")

        validated["governance"]["audit_log"] = False
        validated["metadata"]["description"] = "changed in returned snapshot"
        self.assertTrue(candidate["governance"]["audit_log"])
        self.assertEqual(candidate["metadata"]["description"], "Untrusted label")

    def test_parses_immutable_typed_configuration(self):
        parsed = parse_config(VALID)
        self.assertIsInstance(parsed, VirtualRAMConfig)
        self.assertEqual(parsed.config_id, VALID["config_id"])
        self.assertEqual(parsed.capabilities, tuple(VALID["capabilities"]))
        self.assertTrue(parsed.governance.preview_before_apply)
        with self.assertRaises((AttributeError, TypeError)):
            parsed.revision = 2

    def test_rejects_unknown_root_and_governance_fields(self):
        for mutate in (
            lambda value: value.update({"execute_host_command": True}),
            lambda value: value["governance"].update({"run_as_root": True}),
        ):
            candidate = copy.deepcopy(VALID)
            mutate(candidate)
            with self.subTest(candidate=candidate), self.assertRaises(VirtualRAMConfigError):
                validate_config(candidate)

    def test_rejects_bool_as_revision_and_schema_version(self):
        for field in ("revision", "schema_version"):
            candidate = copy.deepcopy(VALID)
            candidate[field] = True
            with self.subTest(field=field), self.assertRaises(VirtualRAMConfigError):
                validate_config(candidate)

    def test_rejects_unknown_and_duplicate_capabilities(self):
        for capabilities in (["made_up_capability"], ["linux_zram", "linux_zram"]):
            candidate = copy.deepcopy(VALID)
            candidate["capabilities"] = capabilities
            with self.subTest(capabilities=capabilities), self.assertRaises(VirtualRAMConfigError):
                validate_config(candidate)

    def test_rejects_caller_supplied_authority_or_secrets(self):
        candidate = copy.deepcopy(VALID)
        candidate["tenant_id"] = "attacker-selected"
        with self.assertRaises(VirtualRAMConfigError):
            validate_config(candidate)
        candidate = copy.deepcopy(VALID)
        candidate["governance"]["access_token"] = "not-allowed"
        with self.assertRaises(VirtualRAMConfigError):
            validate_config(candidate)

    def test_canonical_json_and_digest_are_deterministic(self):
        first = canonical_config_json(VALID)
        reordered = dict(reversed(list(VALID.items())))
        self.assertEqual(first, canonical_config_json(reordered))
        self.assertEqual(config_digest(VALID), config_digest(reordered))
        self.assertEqual(len(config_digest(VALID)), 64)

    def test_rejects_unsupported_version_and_invalid_uuid(self):
        for field, value in (("schema_version", 2), ("config_id", "not-a-uuid")):
            candidate = copy.deepcopy(VALID)
            candidate[field] = value
            with self.subTest(field=field), self.assertRaises(VirtualRAMConfigError):
                validate_config(candidate)

    def test_metadata_is_bounded_and_strict_but_untrusted(self):
        candidate = copy.deepcopy(VALID)
        candidate["metadata"] = {"display_name": "Primary", "description": "not authority"}
        self.assertEqual(validate_config(candidate)["metadata"]["display_name"], "Primary")
        # Length/key validation does not identify secrets, paths, or commands in free text.
        candidate["metadata"]["description"] = "review this command: rm -rf /"
        self.assertEqual(
            validate_config(candidate)["metadata"]["description"],
            "review this command: rm -rf /",
        )
        candidate["metadata"]["unexpected"] = "reject"
        with self.assertRaises(VirtualRAMConfigError):
            validate_config(candidate)


if __name__ == "__main__":
    unittest.main()
