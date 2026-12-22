"""Static server-owned workflow operation catalog; no operation is executed here."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .workflow_graph import validate_workflow_graph


class WorkflowOperationCatalogError(ValueError):
    """Raised when a workflow references an unknown, unsafe or unaccepted operation."""


def _canonical_sha256(value: Any) -> str:
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise WorkflowOperationCatalogError("catalog is not canonical JSON") from exc
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def workflow_operation_catalog_digest(catalog: Any) -> str:
    return _canonical_sha256(catalog)


def load_workflow_operation_catalog_schema() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "schemas" / "workflow-operation-catalog.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def load_workflow_operation_catalog() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "docs" / "workflow-operation-catalog.json"
    return json.loads(path.read_text(encoding="utf-8"))


def validate_workflow_operation_catalog(catalog: Any) -> dict[str, Any]:
    validator = Draft202012Validator(load_workflow_operation_catalog_schema())
    errors = sorted(validator.iter_errors(catalog), key=lambda error: (list(error.absolute_path), error.message))
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise WorkflowOperationCatalogError(details)
    operation_ids = [item["operation_id"] for item in catalog["operations"]]
    if len(operation_ids) != len(set(operation_ids)):
        raise WorkflowOperationCatalogError("duplicate operation_id in server catalog")
    return catalog


def validate_workflow_graph_operations(graph: Any, catalog: Any | None = None) -> dict[str, Any]:
    """Check operation identity, runtime and typed ports without authorizing or executing.

    Disabled/unknown catalog entries are rejected. This function does not authenticate
    a caller, evaluate tenant ownership, grant capabilities, create a Job, or run code.
    """
    validate_workflow_graph(graph)
    active_catalog = validate_workflow_operation_catalog(
        load_workflow_operation_catalog() if catalog is None else catalog
    )
    operations = {item["operation_id"]: item for item in active_catalog["operations"]}
    bindings: list[dict[str, Any]] = []
    for node in graph["nodes"]:
        operation = operations.get(node["operation_id"])
        if operation is None:
            raise WorkflowOperationCatalogError(
                f"node {node['id']} references unknown operation {node['operation_id']}"
            )
        if operation["status"] != "enabled":
            raise WorkflowOperationCatalogError(
                f"node {node['id']} operation {node['operation_id']} is {operation['status']}: {operation['availability_reason']}"
            )
        if node["runtime"] not in operation["runtime_targets"]:
            raise WorkflowOperationCatalogError(
                f"node {node['id']} runtime is not allowed for {node['operation_id']}"
            )
        for direction in ("inputs", "outputs"):
            expected = sorted(
                (port["name"], port["type"], port["required"])
                for port in operation[direction]
            )
            supplied = sorted(
                (port["name"], port["type"], port["required"])
                for port in node[direction]
            )
            if supplied != expected:
                raise WorkflowOperationCatalogError(
                    f"node {node['id']} {direction} do not match the server catalog for {node['operation_id']}"
                )
        bindings.append({
            "node_id": node["id"],
            "operation_id": operation["operation_id"],
            "required_capabilities": list(operation["authorization"]["capability_ids"]),
            "approval_class": operation["authorization"]["approval_class"],
        })
    return {"catalog_sha256": workflow_operation_catalog_digest(active_catalog), "bindings": bindings}
