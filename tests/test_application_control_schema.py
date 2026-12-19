"""Schema contract tests for the initial DCP Application Control domain model."""
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads(
    (ROOT / "schemas" / "application-control.schema.json").read_text(encoding="utf-8")
)
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


class ApplicationControlSchemaTests(unittest.TestCase):
    def test_schema_is_valid(self):
        Draft202012Validator.check_schema(SCHEMA)

    def test_accepts_dcp_managed_application(self):
        candidate = {
            "schema_version": 1,
            "record_type": "application",
            "application_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "tenant_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "display_name": "Example DCP Project",
            "kind": "dcp_project",
            "source": {
                "source_type": "dcp_project",
                "project_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                "repository": "owner/repository",
                "commit_sha": "1" * 40,
                "snapshot_sha256": "2" * 64,
            },
            "status": "active",
            "created_at": "2026-11-30T00:00:00Z",
            "updated_at": "2026-11-30T00:00:00Z",
        }
        VALIDATOR.validate(candidate)

    def test_accepts_explicitly_adopted_installed_application(self):
        candidate = {
            "schema_version": 1,
            "record_type": "application",
            "application_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "tenant_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "display_name": "Approved Desktop App",
            "kind": "desktop",
            "source": {
                "source_type": "installed_app",
                "device_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                "installation_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
            },
            "status": "active",
            "created_at": "2026-11-30T00:00:00Z",
            "updated_at": "2026-11-30T00:00:00Z",
        }
        VALIDATOR.validate(candidate)

    def test_accepts_typed_operation_without_command_payload(self):
        candidate = {
            "schema_version": 1,
            "record_type": "application_operation",
            "operation_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "idempotency_key": "app-open-00000001",
            "tenant_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "application_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
            "actor_principal_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
            "action": "open",
            "state": "requested",
            "policy_decision": "pending",
            "requested_at": "2026-11-30T00:00:00Z",
        }
        VALIDATOR.validate(candidate)

    def test_rejects_arbitrary_shell_command_and_unknown_fields(self):
        candidate = {
            "schema_version": 1,
            "record_type": "application_operation",
            "operation_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "idempotency_key": "app-open-00000001",
            "tenant_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "application_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
            "actor_principal_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
            "action": "open",
            "state": "requested",
            "requested_at": "2026-11-30T00:00:00Z",
            "shell": "powershell -enc ...",
            "argv": ["arbitrary", "command"],
        }
        self.assertGreater(len(list(VALIDATOR.iter_errors(candidate))), 0)

    def test_rejects_unbounded_or_unsupported_capabilities(self):
        candidate = {
            "schema_version": 1,
            "record_type": "device",
            "device_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "tenant_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "platform": "windows",
            "agent_version": "1.0.0",
            "status": "active",
            "capabilities": ["inventory_read", "arbitrary_shell"],
            "created_at": "2026-11-30T00:00:00Z",
            "updated_at": "2026-11-30T00:00:00Z",
        }
        self.assertGreater(len(list(VALIDATOR.iter_errors(candidate))), 0)

    def test_rejects_invalid_operation_state_and_non_uuid_identity(self):
        candidate = {
            "schema_version": 1,
            "record_type": "application_operation",
            "operation_id": "not-a-uuid",
            "idempotency_key": "app-open-00000001",
            "tenant_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "application_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
            "actor_principal_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
            "action": "shell",
            "state": "completed",
            "requested_at": "not-a-timestamp",
        }
        self.assertGreater(len(list(VALIDATOR.iter_errors(candidate))), 0)



    def test_domain_schema_is_exhaustive_and_all_record_objects_are_closed(self):
        expected_records = {
            "application",
            "device",
            "installation",
            "grant",
            "operation",
            "event",
        }
        root_records = {
            item["$ref"].rsplit("/", 1)[-1] for item in SCHEMA["oneOf"]
        }
        self.assertEqual(root_records, expected_records)
        for record_name in sorted(expected_records):
            with self.subTest(record=record_name):
                self.assertIs(
                    SCHEMA["$defs"][record_name].get("additionalProperties"),
                    False,
                    f"{record_name} records must reject undeclared authority fields",
                )

if __name__ == "__main__":
    unittest.main()
