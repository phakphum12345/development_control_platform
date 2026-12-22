"""Schema and static-safety tests for declarative DCP workflow graphs."""
import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from tools.cloud_gateway.workflow_graph import (
    WorkflowGraphValidationError,
    validate_workflow_graph,
    workflow_graph_digest,
)


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads(
    (ROOT / "schemas" / "workflow-graph.schema.json").read_text(encoding="utf-8")
)


def valid_graph():
    return {
        "schema_version": 1,
        "workflow_id": "wf-demo-pipeline",
        "name": "Demo pipeline",
        "entrypoints": ["inspect"],
        "nodes": [
            {
                "id": "inspect",
                "operation_id": "workspace.inspect",
                "runtime": "local",
                "depends_on": [],
                "inputs": [],
                "outputs": [
                    {"name": "inventory", "type": "artifact", "required": False}
                ],
                "timeout_seconds": 60,
                "max_output_bytes": 65536,
            },
            {
                "id": "ci",
                "operation_id": "github.workflow_dispatch",
                "runtime": "github",
                "depends_on": ["inspect"],
                "inputs": [
                    {"name": "inventory", "type": "artifact", "required": True}
                ],
                "outputs": [
                    {"name": "run", "type": "object", "required": False}
                ],
                "timeout_seconds": 180,
                "max_output_bytes": 65536,
            },
        ],
        "artifact_edges": [
            {
                "from_step": "inspect",
                "from_output": "inventory",
                "to_step": "ci",
                "to_input": "inventory",
                "max_bytes": 65536,
            }
        ],
        "limits": {
            "timeout_seconds": 300,
            "max_parallel_steps": 2,
            "max_artifact_bytes": 1048576,
        },
        "retry_policy": {
            "max_attempts": 2,
            "base_delay_seconds": 1,
            "max_delay_seconds": 30,
        },
        "cancellation_policy": "stop_unstarted",
    }


class WorkflowGraphSchemaTests(unittest.TestCase):
    def test_schema_is_valid_and_accepts_a_bounded_graph(self):
        Draft202012Validator.check_schema(SCHEMA)
        Draft202012Validator(SCHEMA).validate(valid_graph())
        self.assertEqual(validate_workflow_graph(valid_graph()), valid_graph())

    def test_accepts_integral_floats_as_json_schema_integers(self):
        graph = valid_graph()
        graph["schema_version"] = 1.0
        graph["limits"]["max_parallel_steps"] = 2.0
        graph["nodes"][0]["timeout_seconds"] = 60.0
        graph["retry_policy"]["max_attempts"] = 2.0
        Draft202012Validator(SCHEMA).validate(graph)
        self.assertEqual(validate_workflow_graph(graph), graph)

    def test_digest_is_stable_for_equivalent_object_key_order(self):
        graph = valid_graph()
        reversed_graph = dict(reversed(list(graph.items())))
        self.assertEqual(
            workflow_graph_digest(graph),
            workflow_graph_digest(reversed_graph),
        )

    def test_rejects_caller_supplied_authority_and_executor_fields(self):
        graph = valid_graph()
        graph["tenant_id"] = "tenant-controlled"
        graph["nodes"][0]["shell"] = "whoami"
        self.assertGreater(
            len(list(Draft202012Validator(SCHEMA).iter_errors(graph))), 0
        )
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(graph)

    def test_rejects_duplicate_nodes_and_unknown_dependencies(self):
        duplicate = valid_graph()
        duplicate["nodes"].append(copy.deepcopy(duplicate["nodes"][0]))
        with self.assertRaisesRegex(WorkflowGraphValidationError, "duplicate node ID"):
            validate_workflow_graph(duplicate)

        missing = valid_graph()
        missing["nodes"][1]["depends_on"] = ["missing"]
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(missing)

    def test_rejects_cycles_and_nodes_unreachable_from_entrypoints(self):
        cyclic = valid_graph()
        cyclic["nodes"][0]["depends_on"] = ["ci"]
        with self.assertRaisesRegex(WorkflowGraphValidationError, "dependency cycle"):
            validate_workflow_graph(cyclic)

        disconnected = valid_graph()
        disconnected["nodes"].append({
            "id": "orphan",
            "operation_id": "test.noop",
            "runtime": "local",
            "depends_on": [],
            "inputs": [],
            "outputs": [],
            "timeout_seconds": 10,
            "max_output_bytes": 1024,
        })
        with self.assertRaisesRegex(WorkflowGraphValidationError, "not reachable"):
            validate_workflow_graph(disconnected)

    def test_rejects_required_inputs_without_an_artifact_source(self):
        graph = valid_graph()
        graph["artifact_edges"] = []
        with self.assertRaisesRegex(WorkflowGraphValidationError, "required input"):
            validate_workflow_graph(graph)

    def test_rejects_non_root_entrypoints(self):
        graph = valid_graph()
        graph["entrypoints"] = ["ci"]
        with self.assertRaisesRegex(WorkflowGraphValidationError, "cannot have dependencies"):
            validate_workflow_graph(graph)

    def test_rejects_artifact_type_mismatch_and_unordered_edge(self):
        wrong_type = valid_graph()
        wrong_type["nodes"][1]["inputs"][0]["type"] = "string"
        with self.assertRaisesRegex(WorkflowGraphValidationError, "incompatible port types"):
            validate_workflow_graph(wrong_type)

        unordered = valid_graph()
        unordered["nodes"][1]["depends_on"] = []
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(unordered)

    def test_rejects_unknown_ports_and_multiple_sources_for_one_input(self):
        missing_port = valid_graph()
        missing_port["artifact_edges"][0]["from_output"] = "not_declared"
        with self.assertRaisesRegex(WorkflowGraphValidationError, "unknown source output"):
            validate_workflow_graph(missing_port)

        multiple = valid_graph()
        second = copy.deepcopy(multiple["nodes"][0])
        second["id"] = "inspect_again"
        multiple["nodes"].insert(1, second)
        multiple["entrypoints"].append("inspect_again")
        multiple["nodes"][2]["depends_on"].append("inspect_again")
        multiple["artifact_edges"].append({
            "from_step": "inspect_again",
            "from_output": "inventory",
            "to_step": "ci",
            "to_input": "inventory",
            "max_bytes": 32768,
        })
        with self.assertRaisesRegex(WorkflowGraphValidationError, "more than one source"):
            validate_workflow_graph(multiple)

    def test_rejects_duplicate_port_names_and_unbounded_limits(self):
        duplicate_ports = valid_graph()
        duplicate_ports["nodes"][0]["outputs"].append(
            {"name": "inventory", "type": "string", "required": False}
        )
        with self.assertRaisesRegex(WorkflowGraphValidationError, "duplicate port"):
            validate_workflow_graph(duplicate_ports)

        unbounded = valid_graph()
        unbounded["limits"]["timeout_seconds"] = 3601
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(unbounded)

    def test_rejects_boolean_as_integer_and_unhashable_enum_values(self):
        invalid = valid_graph()
        invalid["nodes"][0]["timeout_seconds"] = True
        invalid["nodes"][0]["runtime"] = ["local"]
        invalid["nodes"][0]["outputs"][0]["type"] = {"artifact": True}
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(invalid)

        invalid = valid_graph()
        invalid["nodes"][1]["depends_on"] = [{}]
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(invalid)

        invalid = valid_graph()
        invalid["cancellation_policy"] = {}
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(invalid)

    def test_rejects_non_finite_or_non_json_values(self):
        invalid = valid_graph()
        invalid["limits"]["timeout_seconds"] = float("nan")
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(invalid)

        invalid = valid_graph()
        invalid["metadata"] = object()
        with self.assertRaises(WorkflowGraphValidationError):
            validate_workflow_graph(invalid)

        oversized = valid_graph()
        oversized["unknown"] = "x" * (1024 * 1024 + 1)
        with self.assertRaisesRegex(WorkflowGraphValidationError, "maximum JSON size"):
            validate_workflow_graph(oversized)

        too_deep = valid_graph()
        nested = {"leaf": True}
        for _ in range(14):
            nested = {"child": nested}
        too_deep["unknown"] = nested
        with self.assertRaisesRegex(WorkflowGraphValidationError, "maximum JSON depth"):
            validate_workflow_graph(too_deep)

        cyclic = valid_graph()
        cycle = []
        cycle.append(cycle)
        cyclic["unknown"] = cycle
        with self.assertRaisesRegex(WorkflowGraphValidationError, "cyclic container"):
            validate_workflow_graph(cyclic)


if __name__ == "__main__":
    unittest.main()
