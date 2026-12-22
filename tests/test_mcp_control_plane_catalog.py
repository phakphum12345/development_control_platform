"""Tests for the DCP MCP control-plane capability catalog."""
import unittest

from tools.mcp_control_plane.catalog import (
    CATALOG_VERSION,
    Capability,
    enabled_capabilities,
    get_capability,
    list_capabilities,
    validate_capability,
    validate_catalog,
)


class CapabilityCatalogTests(unittest.TestCase):
    def test_catalog_is_versioned_and_all_initial_adapters_are_disabled(self):
        catalog = list_capabilities()
        self.assertEqual(catalog["catalog_version"], CATALOG_VERSION)
        self.assertEqual(CATALOG_VERSION, 1)
        self.assertEqual(
            {item["name"] for item in catalog["capabilities"]},
            {
                "repository_list",
                "repository_ref_get",
                "repository_commit_get",
                "issue_get",
                "pull_request_get",
                "workflow_runs_list",
                "job_status_get",
                "runner_status_get",
                "evidence_get",
            },
        )
        self.assertEqual(enabled_capabilities(), ())
        for item in catalog["capabilities"]:
            with self.subTest(tool=item["name"]):
                self.assertEqual(item["status"], "disabled")
                self.assertEqual(item["tool_class"], "read_only")
                self.assertEqual(item["side_effect"], "none")
                self.assertEqual(item["idempotency"], "read_only")
                self.assertTrue(item["required_scopes"])
                self.assertTrue(item["audit_action"].startswith("mcp.read."))

    def test_every_input_schema_is_closed_and_has_explicit_required_fields(self):
        for item in list_capabilities()["capabilities"]:
            schema = item["input_schema"]
            with self.subTest(tool=item["name"]):
                self.assertEqual(schema["type"], "object")
                self.assertIs(schema["additionalProperties"], False)
                self.assertTrue(schema["properties"])
                self.assertTrue(set(schema["required"]).issubset(schema["properties"]))

    def test_catalog_output_is_detached_from_internal_definitions(self):
        first = list_capabilities()
        first["capabilities"][0]["input_schema"]["additionalProperties"] = True
        first["capabilities"][0]["required_scopes"].append("admin")
        second = list_capabilities()
        self.assertIs(second["capabilities"][0]["input_schema"]["additionalProperties"], False)
        self.assertNotIn("admin", second["capabilities"][0]["required_scopes"])

    def test_lookup_returns_a_detached_capability(self):
        capability = get_capability("issue_get")
        self.assertIsNotNone(capability)
        capability.input_schema["additionalProperties"] = True
        self.assertIs(
            get_capability("issue_get").input_schema["additionalProperties"],
            False,
        )
        self.assertIsNone(get_capability("calendar_sync"))

    def test_duplicate_names_are_rejected(self):
        capability = get_capability("issue_get")
        with self.assertRaisesRegex(ValueError, "unique"):
            validate_catalog([capability, capability])

    def test_open_input_schema_is_rejected(self):
        capability = get_capability("issue_get")
        capability.input_schema["additionalProperties"] = True
        with self.assertRaisesRegex(ValueError, "closed object"):
            validate_capability(capability)

    def test_missing_scope_or_audit_contract_is_rejected(self):
        capability = get_capability("issue_get")
        with self.assertRaisesRegex(ValueError, "authorization scopes"):
            validate_capability(
                Capability(
                    **{
                        **capability.to_dict(),
                        "required_scopes": (),
                    }
                )
            )
        with self.assertRaisesRegex(ValueError, "audit action"):
            validate_capability(
                Capability(
                    **{
                        **capability.to_dict(),
                        "audit_action": "issue.read",
                    }
                )
            )

    def test_malformed_scope_and_property_schema_types_are_rejected(self):
        capability = get_capability("issue_get")
        with self.assertRaisesRegex(ValueError, "authorization scopes"):
            validate_capability(
                Capability(
                    **{
                        **capability.to_dict(),
                        "required_scopes": "issue:read",
                    }
                )
            )

        capability = get_capability("issue_get")
        capability.input_schema["properties"]["repo"]["type"] = "callable"
        with self.assertRaisesRegex(ValueError, "JSON Schema types"):
            validate_capability(capability)

    def test_duplicate_required_fields_are_rejected(self):
        capability = get_capability("issue_get")
        capability.input_schema["required"] = ["owner", "owner"]
        with self.assertRaisesRegex(ValueError, "unique declared properties"):
            validate_capability(capability)

    def test_read_only_capability_cannot_claim_a_side_effect(self):
        capability = get_capability("issue_get")
        with self.assertRaisesRegex(ValueError, "side effects"):
            validate_capability(
                Capability(
                    **{
                        **capability.to_dict(),
                        "side_effect": "repository_write",
                    }
                )
            )

    def test_write_capability_cannot_be_enabled_by_catalog_metadata(self):
        capability = get_capability("issue_get")
        with self.assertRaisesRegex(ValueError, "separate approval"):
            validate_capability(
                Capability(
                    **{
                        **capability.to_dict(),
                        "tool_class": "write",
                        "audit_action": "mcp.write.issue_update",
                        "idempotency": "required",
                        "side_effect": "github_mutation",
                        "status": "implemented",
                    }
                )
            )


if __name__ == "__main__":
    unittest.main()
