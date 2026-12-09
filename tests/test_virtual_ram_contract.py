"""Tests for the inert Virtual RAM configuration contract."""
import copy
import unittest

from tools.virtual_ram.contract import (
    VirtualRAMConfig, VirtualRAMConfigError, VirtualRAMGovernance,
    canonical_config_json, config_digest, parse_config, validate_config,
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
        "rollback": True, "audit_log_view": True, "permission_management_ui": True,
    },
}


class VirtualRAMContractTests(unittest.TestCase):
    def test_accepts_complete_custom_configuration(self):
        self.assertEqual(validate_config(VALID), VALID)

    def test_validated_result_isolated_from_nested_caller_mutations(self):
        candidate = copy.deepcopy(VALID)
        validated = validate_config(candidate)
        candidate["deployment_surfaces"].append("standalone_application")
        candidate["governance"]["preview_before_apply"] = False
        self.assertEqual(
            validated["deployment_surfaces"],
            VALID["deployment_surfaces"],
        )
        self.assertTrue(validated["governance"]["preview_before_apply"])
        validated["governance"]["preview_before_apply"] = False
        self.assertFalse(candidate["governance"]["preview_before_apply"])

    def test_parses_immutable_typed_configuration(self):
        parsed = parse_config(VALID)
        self.assertIsInstance(parsed, VirtualRAMConfig)
        self.assertEqual(parsed.config_id, VALID["config_id"])
        self.assertEqual(parsed.capabilities, tuple(VALID["capabilities"]))
        self.assertTrue(parsed.governance.preview_before_apply)
        with self.assertRaises((AttributeError, TypeError)):
            parsed.revision = 2

    def test_direct_dataclass_construction_cannot_bypass_validation(self):
        valid = parse_config(VALID)
        with self.assertRaises(VirtualRAMConfigError):
            VirtualRAMConfig(**{**valid.__dict__, "revision": -1})
        with self.assertRaises(VirtualRAMConfigError):
            VirtualRAMConfig(**{**valid.__dict__, "capabilities": ["made_up"]})
        with self.assertRaises(VirtualRAMConfigError):
            VirtualRAMConfig(**{**valid.__dict__, "revision": 1.0})
        with self.assertRaises(VirtualRAMConfigError):
            VirtualRAMConfig(**{**valid.__dict__, "schema_version": 1.0})

    def test_rejects_non_string_mapping_keys_as_contract_errors(self):
        candidate = copy.deepcopy(VALID)
        candidate[17] = "unexpected"
        with self.assertRaises(VirtualRAMConfigError):
            validate_config(candidate)
        candidate = copy.deepcopy(VALID)
        candidate["metadata"] = {17: "unexpected"}
        with self.assertRaises(VirtualRAMConfigError):
            validate_config(candidate)

    def test_rejects_lone_unicode_surrogates_before_digest(self):
        candidate = copy.deepcopy(VALID)
        candidate["config_id"] = "bad-\ud800-value"
        with self.assertRaises(VirtualRAMConfigError):
            validate_config(candidate)
        with self.assertRaises(VirtualRAMConfigError):
            config_digest(candidate)

    def test_accepts_integral_decimal_json_numbers_and_normalizes_them(self):
        candidate = copy.deepcopy(VALID)
        candidate["revision"] = 1.0
        candidate["schema_version"] = 1.0
        normalized = validate_config(candidate)
        self.assertIs(type(normalized["revision"]), int)
        self.assertIs(type(normalized["schema_version"]), int)

    def test_set_valued_arrays_have_order_independent_digest(self):
        reordered = copy.deepcopy(VALID)
        for field in ("deployment_surfaces", "interfaces", "modes", "capabilities"):
            reordered[field] = list(reversed(reordered[field]))
        self.assertEqual(canonical_config_json(VALID), canonical_config_json(reordered))
        self.assertEqual(config_digest(VALID), config_digest(reordered))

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

    def test_rejects_free_form_metadata_in_version_one(self):
        candidate = copy.deepcopy(VALID)
        candidate["metadata"] = {"description": "untrusted free-form text"}
        with self.assertRaises(VirtualRAMConfigError):
            validate_config(candidate)


    def test_rejects_config_id_with_trailing_newline(self):
        candidate = copy.deepcopy(VALID)
        candidate["config_id"] = "123e4567-e89b-42d3-a456-426614174000\\n"
        with self.assertRaises(VirtualRAMConfigError):
            validate_config(candidate)


if __name__ == "__main__":
    unittest.main()
