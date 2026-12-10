"""Schema contracts for the first Workspace identity and tenancy slice."""
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from tools.cloud_gateway.tenant_authorization import TENANT_ROLES


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
    name: json.loads((ROOT / "schemas" / filename).read_text(encoding="utf-8"))
    for name, filename in {
        "identity": "identity-context-v2.schema.json",
        "identity_v1": "identity-context.schema.json",
        "tenant": "tenant.schema.json",
        "workspace": "workspace.schema.json",
        "membership": "workspace-membership.schema.json",
    }.items()
}
FORMAT_CHECKER = FormatChecker()


class WorkspaceIdentityContractTests(unittest.TestCase):
    def test_all_schemas_are_valid_draft_2020_12(self):
        for name, schema in SCHEMAS.items():
            with self.subTest(schema=name):
                Draft202012Validator.check_schema(schema)

    def test_minimal_verified_identity_has_no_implicit_platform_authority(self):
        identity = {
            "schema_version": 2,
            "principal": {
                "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
                "issuer": "https://identity.example.test/",
                "subject": "opaque-provider-subject-123",
            },
            "session": {
                "session_id": "session_identifier_123",
                "issued_at": "2026-12-01T00:00:00Z",
                "expires_at": "2026-12-01T01:00:00Z",
                "authentication_method": "oidc",
                "audience": "dcp-client",
            },
            "platform_authorities": [],
        }
        Draft202012Validator(
            SCHEMAS["identity"], format_checker=FORMAT_CHECKER
        ).validate(identity)


    def test_oidc_context_requires_trusted_audience_in_session_not_principal(self):
        identity = {
            "schema_version": 2,
            "principal": {
                "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
                "issuer": "https://identity.example.test/",
                "subject": "opaque-provider-subject-123",
            },
            "session": {
                "session_id": "session_identifier_123",
                "issued_at": "2026-12-01T00:00:00Z",
                "expires_at": "2026-12-01T01:00:00Z",
                "authentication_method": "oidc",
                "audience": "dcp-client",
            },
            "platform_authorities": [],
        }
        validator = Draft202012Validator(
            SCHEMAS["identity"], format_checker=FORMAT_CHECKER
        )
        validator.validate(identity)
        self.assertIn("audience", SCHEMAS["identity"]["properties"]["session"]["properties"])
        self.assertNotIn("audience", SCHEMAS["identity"]["properties"]["principal"]["properties"])

        missing_method = json.loads(json.dumps(identity))
        del missing_method["session"]["authentication_method"]
        self.assertGreater(len(list(validator.iter_errors(missing_method))), 0)

        missing = json.loads(json.dumps(identity))
        del missing["session"]["audience"]
        self.assertGreater(len(list(validator.iter_errors(missing))), 0)
        for invalid_audience in ("", "x" * 513):
            with self.subTest(audience_length=len(invalid_audience)):
                malformed = json.loads(json.dumps(identity))
                malformed["session"]["audience"] = invalid_audience
                self.assertGreater(len(list(validator.iter_errors(malformed))), 0)

        trusted_proxy_context = json.loads(json.dumps(identity))
        trusted_proxy_context["session"]["authentication_method"] = "trusted_proxy"
        del trusted_proxy_context["session"]["audience"]
        validator.validate(trusted_proxy_context)

    def test_identity_context_v1_remains_available_for_legacy_contract(self):
        legacy = {
            "schema_version": 1,
            "principal": {
                "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
                "issuer": "https://identity.example.test/",
                "subject": "opaque-provider-subject-123",
            },
            "session": {
                "session_id": "session_identifier_123",
                "issued_at": "2026-12-01T00:00:00Z",
                "expires_at": "2026-12-01T01:00:00Z",
                "authentication_method": "oidc",
            },
            "platform_authorities": [],
        }
        Draft202012Validator(
            SCHEMAS["identity_v1"], format_checker=FORMAT_CHECKER
        ).validate(legacy)

    def test_identity_issuer_and_tenant_field_limits_are_enforced(self):
        identity = {
            "schema_version": 2,
            "principal": {
                "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
                "issuer": "http://identity.example.test/",
                "subject": "opaque-subject",
            },
            "session": {
                "session_id": "session_identifier_123",
                "issued_at": "2026-12-01T00:00:00Z",
                "expires_at": "2026-12-01T01:00:00Z",
                "authentication_method": "trusted_proxy",
            },
            "platform_authorities": [],
        }
        identity_validator = Draft202012Validator(
            SCHEMAS["identity"], format_checker=FORMAT_CHECKER
        )
        self.assertGreater(len(list(identity_validator.iter_errors(identity))), 0)
        identity["principal"]["issuer"] = "https://identity.example.test/"
        identity["principal"]["subject"] = "s" * 255
        self.assertEqual(len(list(identity_validator.iter_errors(identity))), 0)
        identity["principal"]["subject"] = "é"
        self.assertGreater(len(list(identity_validator.iter_errors(identity))), 0)
        identity["principal"]["subject"] = "subject\nwith-control"
        self.assertGreater(len(list(identity_validator.iter_errors(identity))), 0)
        identity["principal"]["subject"] = "subject\x00with-nul"
        self.assertGreater(len(list(identity_validator.iter_errors(identity))), 0)
        identity["principal"]["subject"] = "s" * 256
        self.assertGreater(len(list(identity_validator.iter_errors(identity))), 0)

        tenant = {
            "tenant_id": "5dca7a5d-73d9-44cc-96fd-6d68d12a70c8",
            "tenant_type": "personal",
            "status": "active",
            "display_name": "n" * 121,
            "created_at": "2026-12-01T00:00:00Z",
            "version": 1,
        }
        tenant_validator = Draft202012Validator(
            SCHEMAS["tenant"], format_checker=FORMAT_CHECKER
        )
        self.assertGreater(len(list(tenant_validator.iter_errors(tenant))), 0)

    def test_identity_contract_rejects_forged_role_and_unknown_claims(self):
        identity = {
            "schema_version": 2,
            "principal": {
                "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
                "issuer": "https://identity.example.test/",
                "subject": "opaque-provider-subject-123",
            },
            "session": {
                "session_id": "session_identifier_123",
                "issued_at": "2026-12-01T00:00:00Z",
                "expires_at": "2026-12-01T01:00:00Z",
                "authentication_method": "trusted_proxy",
            },
            "platform_authorities": ["owner"],
            "role": "owner",
        }
        validator = Draft202012Validator(
            SCHEMAS["identity"], format_checker=FORMAT_CHECKER
        )
        self.assertGreater(len(list(validator.iter_errors(identity))), 0)

    def test_tenant_and_workspace_require_explicit_tenant_scope(self):
        tenant = {
            "tenant_id": "5dca7a5d-73d9-44cc-96fd-6d68d12a70c8",
            "tenant_type": "personal",
            "status": "active",
            "display_name": "Personal",
            "created_at": "2026-12-01T00:00:00Z",
            "version": 1,
        }
        workspace = {
            "workspace_id": "cc68d2c0-7281-4e34-b5e9-5c1d71a19fd4",
            "tenant_id": tenant["tenant_id"],
            "workspace_type": "personal",
            "name": "My Workspace",
            "status": "active",
            "created_by": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "created_at": "2026-12-01T00:00:00Z",
            "version": 1,
        }
        Draft202012Validator(
            SCHEMAS["tenant"], format_checker=FORMAT_CHECKER
        ).validate(tenant)
        Draft202012Validator(
            SCHEMAS["workspace"], format_checker=FORMAT_CHECKER
        ).validate(workspace)

    def test_tenant_and_workspace_membership_roles_are_independent_domains(self):
        tenant_roles = set(TENANT_ROLES)
        workspace_roles = set(SCHEMAS["membership"]["properties"]["role"]["enum"])

        self.assertEqual(
            tenant_roles,
            {"member", "viewer", "contributor", "maintainer", "tenant_admin"},
        )
        self.assertEqual(
            workspace_roles,
            {"viewer", "contributor", "maintainer", "tenant_admin"},
        )
        # Shared labels are independently valid in each scope, not convertible
        # authority. "member" is intentionally tenant-only.
        self.assertEqual(tenant_roles.intersection(workspace_roles), workspace_roles)
        self.assertIn("member", tenant_roles)
        self.assertNotIn("member", workspace_roles)

        membership = {
            "membership_id": "a9e3f5b1-c4e2-4f6d-8a1b-2c3d4e5f6a70",
            "workspace_id": "cc68d2c0-7281-4e34-b5e9-5c1d71a19fd4",
            "tenant_id": "5dca7a5d-73d9-44cc-96fd-6d68d12a70c8",
            "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "role": "tenant_admin",
            "status": "active",
            "granted_by": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "created_at": "2026-12-01T00:00:00Z",
            "version": 1,
        }
        validator = Draft202012Validator(
            SCHEMAS["membership"], format_checker=FORMAT_CHECKER
        )
        validator.validate(membership)
        membership["role"] = "member"
        self.assertGreater(len(list(validator.iter_errors(membership))), 0)
        membership["role"] = "platform.owner"
        self.assertGreater(len(list(validator.iter_errors(membership))), 0)

    def test_workspace_membership_rejects_global_platform_roles(self):
        membership = {
            "membership_id": "a9e3f5b1-c4e2-4f6d-8a1b-2c3d4e5f6a70",
            "workspace_id": "cc68d2c0-7281-4e34-b5e9-5c1d71a19fd4",
            "tenant_id": "5dca7a5d-73d9-44cc-96fd-6d68d12a70c8",
            "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "role": "platform.owner",
            "status": "active",
            "granted_by": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "created_at": "2026-12-01T00:00:00Z",
            "version": 1,
        }
        validator = Draft202012Validator(
            SCHEMAS["membership"], format_checker=FORMAT_CHECKER
        )
        self.assertGreater(len(list(validator.iter_errors(membership))), 0)

    def test_membership_requires_tenant_and_principal_scope(self):
        membership = {
            "membership_id": "a9e3f5b1-c4e2-4f6d-8a1b-2c3d4e5f6a70",
            "workspace_id": "cc68d2c0-7281-4e34-b5e9-5c1d71a19fd4",
            "tenant_id": "5dca7a5d-73d9-44cc-96fd-6d68d12a70c8",
            "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "role": "contributor",
            "status": "active",
            "granted_by": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "created_at": "2026-12-01T00:00:00Z",
            "version": 1,
        }
        Draft202012Validator(
            SCHEMAS["membership"], format_checker=FORMAT_CHECKER
        ).validate(membership)

    def test_membership_requires_workspace_tenant_and_principal_ids(self):
        membership = {
            "membership_id": "a9e3f5b1-c4e2-4f6d-8a1b-2c3d4e5f6a70",
            "workspace_id": "cc68d2c0-7281-4e34-b5e9-5c1d71a19fd4",
            "tenant_id": "5dca7a5d-73d9-44cc-96fd-6d68d12a70c8",
            "principal_id": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "role": "contributor",
            "status": "active",
            "granted_by": "8c6f4f1a-95f8-4b5c-8d52-cc9c2bcb9f10",
            "created_at": "2026-12-01T00:00:00Z",
            "version": 1,
        }
        validator = Draft202012Validator(
            SCHEMAS["membership"], format_checker=FORMAT_CHECKER
        )
        validator.validate(membership)

        for required_scope_field in ("workspace_id", "tenant_id", "principal_id"):
            with self.subTest(missing_required_scope_field=required_scope_field):
                incomplete_membership = dict(membership)
                del incomplete_membership[required_scope_field]
                errors = list(validator.iter_errors(incomplete_membership))
                self.assertTrue(
                    any(
                        error.validator == "required"
                        and required_scope_field in error.validator_value
                        for error in errors
                    ),
                    f"schema must require {required_scope_field}",
                )


if __name__ == "__main__":
    unittest.main()
