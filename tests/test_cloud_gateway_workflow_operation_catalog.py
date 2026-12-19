"""Schema and fail-closed tests for the server-owned FLOW operation catalog."""
import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from tools.cloud_gateway.workflow_graph import WorkflowGraphValidationError
from tools.cloud_gateway.workflow_operation_catalog import (
    WorkflowOperationCatalogError,
    load_workflow_operation_catalog,
    load_workflow_operation_catalog_schema,
    validate_workflow_graph_operations,
    validate_workflow_operation_catalog,
    workflow_operation_catalog_digest,
)

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas" / "workflow-operation-catalog.schema.json").read_text(encoding="utf-8"))


def graph(operation_id, inputs, outputs):
    return {
        "schema_version": 1, "workflow_id": "wf-catalog-check", "name": "Catalog check",
        "entrypoints": ["step"],
        "nodes": [{"id": "step", "operation_id": operation_id, "runtime": "local", "depends_on": [],
                   "inputs": inputs, "outputs": outputs, "timeout_seconds": 60, "max_output_bytes": 65536}],
        "artifact_edges": [],
        "limits": {"timeout_seconds": 60, "max_parallel_steps": 1, "max_artifact_bytes": 65536},
        "retry_policy": {"max_attempts": 1, "base_delay_seconds": 1, "max_delay_seconds": 1},
        "cancellation_policy": "stop_unstarted",
    }


class WorkflowOperationCatalogTests(unittest.TestCase):
    def test_schema_is_valid_and_current_catalog_matches(self):
        Draft202012Validator.check_schema(SCHEMA)
        catalog = load_workflow_operation_catalog()
        validate_workflow_operation_catalog(catalog)
        self.assertEqual(catalog["observed_source_sha"], "f519deb4fe1b80b9a80f540fe7a672520f208963")

    def test_catalog_is_unique_and_every_unaccepted_operation_is_non_callable(self):
        catalog = load_workflow_operation_catalog()
        ids = [item["operation_id"] for item in catalog["operations"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(item["status"] in {"disabled", "unknown"} for item in catalog["operations"]))
        for operation in catalog["operations"]:
            self.assertEqual(operation["runtime_targets"], [])

    def test_rejects_unknown_identity_or_execution_fields(self):
        catalog = load_workflow_operation_catalog()
        catalog["operations"][0]["tenant_id"] = "tenant-from-client"
        with self.assertRaises(WorkflowOperationCatalogError):
            validate_workflow_operation_catalog(catalog)
        catalog = load_workflow_operation_catalog()
        catalog["operations"][0]["shell"] = "echo unsafe"
        with self.assertRaises(WorkflowOperationCatalogError):
            validate_workflow_operation_catalog(catalog)

    def test_enabled_operation_requires_verified_server_authority_and_review_evidence(self):
        catalog = load_workflow_operation_catalog()
        operation = catalog["operations"][0]
        operation["status"] = "enabled"
        errors = list(Draft202012Validator(SCHEMA).iter_errors(catalog))
        self.assertTrue(errors)

    def test_tenant_scoped_enabled_operation_requires_owner_binding_and_execution_approval(self):
        catalog = load_workflow_operation_catalog()
        operation = copy.deepcopy(catalog["operations"][0])
        operation["status"] = "enabled"
        operation["runtime_targets"] = ["local"]
        operation["owner_scope"] = "project"
        operation["tested_sha"] = "a" * 40
        operation["acceptance_issue"] = 445
        operation["independent_review_ref"] = "PR-review-reference"
        operation["authorization"].update({
            "actor_required": True,
            "server_enforced": True,
            "tenant_owner_required": False,
            "capability_mapping_status": "verified",
            "capability_ids": ["project.inspect"],
            "approval_class": "none",
            "audit_required": True,
        })
        candidate = {"schema_version": 1, "observed_source_sha": catalog["observed_source_sha"], "operations": [operation]}
        errors = list(Draft202012Validator(SCHEMA).iter_errors(candidate))
        self.assertTrue(any("True was expected" in error.message for error in errors))

    def test_execution_operation_cannot_be_enabled_without_explicit_approval(self):
        catalog = load_workflow_operation_catalog()
        operation = copy.deepcopy(next(item for item in catalog["operations"] if item["risk_class"] == "execution"))
        operation.update({
            "status": "enabled",
            "runtime_targets": ["local"],
            "tested_sha": "b" * 40,
            "acceptance_issue": 445,
            "independent_review_ref": "PR-review-reference",
        })
        operation["owner_scope"] = "project"
        operation["authorization"].update({
            "actor_required": True, "server_enforced": True,
            "tenant_owner_required": True, "capability_mapping_status": "verified",
            "capability_ids": ["terminal.execute"], "approval_class": "none",
            "audit_required": True,
        })
        candidate = {"schema_version": 1, "observed_source_sha": catalog["observed_source_sha"], "operations": [operation]}
        errors = list(Draft202012Validator(SCHEMA).iter_errors(candidate))
        self.assertTrue(errors)

    def test_disabled_operation_cannot_be_bound_into_a_workflow_graph(self):
        catalog = load_workflow_operation_catalog()
        operation = next(item for item in catalog["operations"] if item["operation_id"] == "project.intelligence.discover")
        candidate = graph(operation["operation_id"], operation["inputs"], operation["outputs"])
        with self.assertRaisesRegex(WorkflowOperationCatalogError, "is disabled"):
            validate_workflow_graph_operations(candidate, catalog)

    def test_unknown_operation_is_rejected_even_when_graph_schema_is_valid(self):
        catalog = load_workflow_operation_catalog()
        candidate = graph("not.in.catalog", [], [])
        with self.assertRaisesRegex(WorkflowOperationCatalogError, "unknown operation"):
            validate_workflow_graph_operations(candidate, catalog)

    def test_catalog_digest_is_canonical_and_changes_when_policy_changes(self):
        catalog = load_workflow_operation_catalog()
        digest = workflow_operation_catalog_digest(catalog)
        reversed_catalog = dict(reversed(list(catalog.items())))
        self.assertEqual(workflow_operation_catalog_digest(reversed_catalog), digest)
        changed = copy.deepcopy(catalog)
        changed["operations"][0]["availability_reason"] += " Updated."
        self.assertNotEqual(workflow_operation_catalog_digest(changed), digest)

    def test_no_catalog_validation_path_authorizes_or_executes_operations(self):
        catalog = load_workflow_operation_catalog()
        self.assertTrue(all(not item["authorization"]["server_enforced"] or item["status"] != "enabled" for item in catalog["operations"]))
        self.assertTrue(all(item["risk_class"] != "execution" or item["status"] == "disabled" for item in catalog["operations"]))


if __name__ == "__main__":
    unittest.main()
