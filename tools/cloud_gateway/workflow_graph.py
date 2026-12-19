"""Pure validation for DCP's bounded declarative workflow graph contract.

This module validates planning data only. It does not authorize operations,
resolve tenant ownership, create jobs, contact providers, or execute nodes.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any


class WorkflowGraphValidationError(ValueError):
    """Raised when a declarative workflow graph is malformed or unsafe."""


_MAX_GRAPH_BYTES = 1024 * 1024
_MAX_JSON_DEPTH = 12
_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")
_WORKFLOW_ID_RE = re.compile(r"^wf-[a-z0-9][a-z0-9-]{1,62}$")
_OPERATION_RE = re.compile(r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$")
_PORT_TYPES = {"string", "integer", "number", "boolean", "object", "array", "artifact"}
_NODE_KEYS = {
    "id", "operation_id", "runtime", "depends_on", "inputs", "outputs",
    "timeout_seconds", "max_output_bytes",
}
_PORT_KEYS = {"name", "type", "required"}
_EDGE_KEYS = {"from_step", "from_output", "to_step", "to_input", "max_bytes"}
_LIMIT_KEYS = {"timeout_seconds", "max_parallel_steps", "max_artifact_bytes"}
_RETRY_KEYS = {"max_attempts", "base_delay_seconds", "max_delay_seconds"}
_ROOT_KEYS = {
    "schema_version", "workflow_id", "name", "entrypoints", "nodes",
    "artifact_edges", "limits", "retry_policy", "cancellation_policy",
}


def _check_json_bounds(
    value: Any, *, budget: list[int], active: set[int], depth: int = 0
) -> None:
    """Reject non-JSON, cyclic, over-deep or oversized Python values safely."""
    if depth > _MAX_JSON_DEPTH:
        raise WorkflowGraphValidationError("workflow graph exceeds maximum JSON depth")

    def spend(amount: int) -> None:
        budget[0] += amount
        if budget[0] > _MAX_GRAPH_BYTES:
            raise WorkflowGraphValidationError("workflow graph exceeds maximum JSON size")

    if value is None:
        spend(4)
    elif isinstance(value, bool):
        spend(5 if value else 4)
    elif isinstance(value, int):
        if value.bit_length() > 512:
            raise WorkflowGraphValidationError("workflow graph contains an oversized integer")
        spend(len(str(value)))
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise WorkflowGraphValidationError("workflow graph must contain finite JSON numbers")
        spend(len(repr(value)))
    elif isinstance(value, str):
        try:
            spend(len(value.encode("utf-8")) + 2)
        except UnicodeEncodeError:
            raise WorkflowGraphValidationError("workflow graph contains invalid Unicode") from None
    elif isinstance(value, list):
        identity = id(value)
        if identity in active:
            raise WorkflowGraphValidationError("workflow graph contains a cyclic container")
        active.add(identity)
        spend(2 + max(0, len(value) - 1))
        for item in value:
            _check_json_bounds(item, budget=budget, active=active, depth=depth + 1)
        active.remove(identity)
    elif isinstance(value, dict):
        identity = id(value)
        if identity in active:
            raise WorkflowGraphValidationError("workflow graph contains a cyclic container")
        active.add(identity)
        spend(2 + max(0, len(value) - 1))
        for key, item in value.items():
            if not isinstance(key, str):
                raise WorkflowGraphValidationError("workflow graph object keys must be strings")
            try:
                spend(len(key.encode("utf-8")) + 3)
            except UnicodeEncodeError:
                raise WorkflowGraphValidationError("workflow graph contains invalid Unicode") from None
            _check_json_bounds(item, budget=budget, active=active, depth=depth + 1)
        active.remove(identity)
    else:
        raise WorkflowGraphValidationError("workflow graph must contain JSON values")


def _is_int(value: Any) -> bool:
    """Match JSON Schema integer semantics while rejecting booleans."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value) and value.is_integer()


def _object_errors(
    value: Any, *, path: str, allowed: set[str], required: set[str], errors: list[str]
) -> bool:
    if not isinstance(value, dict):
        errors.append(f"{path} must be an object")
        return False
    for key in sorted(set(value) - allowed, key=str):
        errors.append(f"{path}.{key} is not allowed")
    for key in sorted(required - set(value)):
        errors.append(f"{path}.{key} is required")
    return True


def _string(
    value: Any, *, path: str, pattern: re.Pattern[str], maximum: int,
    errors: list[str], minimum: int = 1,
) -> bool:
    if not isinstance(value, str) or not minimum <= len(value) <= maximum:
        errors.append(f"{path} must be a string of length {minimum}..{maximum}")
        return False
    if pattern.fullmatch(value) is None:
        errors.append(f"{path} has an invalid format")
        return False
    return True


def _bounded_int(
    value: Any, *, path: str, minimum: int, maximum: int, errors: list[str]
) -> bool:
    if not _is_int(value) or not minimum <= value <= maximum:
        errors.append(f"{path} must be an integer in {minimum}..{maximum}")
        return False
    return True


def _validate_ports(
    value: Any, *, path: str, errors: list[str]
) -> dict[str, tuple[str, bool]]:
    result: dict[str, tuple[str, bool]] = {}
    if not isinstance(value, list) or len(value) > 50:
        errors.append(f"{path} must be an array with at most 50 ports")
        return result
    for index, port in enumerate(value):
        item_path = f"{path}[{index}]"
        if not _object_errors(
            port, path=item_path, allowed=_PORT_KEYS,
            required=_PORT_KEYS, errors=errors,
        ):
            continue
        name_ok = _string(
            port.get("name"), path=f"{item_path}.name", pattern=_ID_RE,
            maximum=64, errors=errors,
        )
        port_type = port.get("type")
        if not isinstance(port_type, str) or port_type not in _PORT_TYPES:
            errors.append(f"{item_path}.type is unsupported")
        if not isinstance(port.get("required"), bool):
            errors.append(f"{item_path}.required must be a boolean")
        required_flag = port.get("required")
        if name_ok and isinstance(port_type, str) and port_type in _PORT_TYPES:
            name = port["name"]
            if name in result:
                errors.append(f"{path} contains duplicate port {name!r}")
            elif isinstance(required_flag, bool):
                result[name] = (port_type, required_flag)
    return result


def validate_workflow_graph(graph: Any) -> dict[str, Any]:
    """Validate a bounded workflow DAG and return the original graph.

    Validation is deterministic and side-effect-free. Tenant, principal,
    authorization, approval, runtime trust and operation permissions are
    deliberately outside this graph schema and must be resolved server-side.
    """
    errors: list[str] = []
    _check_json_bounds(graph, budget=[0], active=set())

    if not _object_errors(
        graph, path="$", allowed=_ROOT_KEYS, required=_ROOT_KEYS, errors=errors
    ):
        raise WorkflowGraphValidationError("; ".join(errors))

    if graph.get("schema_version") != 1 or not _is_int(graph.get("schema_version")):
        errors.append("$.schema_version must be integer 1")
    _string(
        graph.get("workflow_id"), path="$.workflow_id", pattern=_WORKFLOW_ID_RE,
        maximum=68, minimum=5, errors=errors,
    )
    name = graph.get("name")
    if not isinstance(name, str) or not 1 <= len(name) <= 100:
        errors.append("$.name must be a string of length 1..100")

    limits = graph.get("limits")
    limits_valid = _object_errors(
        limits, path="$.limits", allowed=_LIMIT_KEYS,
        required=_LIMIT_KEYS, errors=errors,
    )
    if limits_valid:
        _bounded_int(limits.get("timeout_seconds"), path="$.limits.timeout_seconds",
                     minimum=1, maximum=3600, errors=errors)
        _bounded_int(limits.get("max_parallel_steps"), path="$.limits.max_parallel_steps",
                     minimum=1, maximum=10, errors=errors)
        _bounded_int(limits.get("max_artifact_bytes"), path="$.limits.max_artifact_bytes",
                     minimum=1, maximum=1048576, errors=errors)
    max_artifact_bytes = limits.get("max_artifact_bytes") if limits_valid else None
    graph_timeout = limits.get("timeout_seconds") if limits_valid else None

    retry = graph.get("retry_policy")
    if _object_errors(
        retry, path="$.retry_policy", allowed=_RETRY_KEYS,
        required=_RETRY_KEYS, errors=errors,
    ):
        _bounded_int(retry.get("max_attempts"), path="$.retry_policy.max_attempts",
                     minimum=1, maximum=3, errors=errors)
        base_delay_ok = _bounded_int(
            retry.get("base_delay_seconds"), path="$.retry_policy.base_delay_seconds",
            minimum=1, maximum=60, errors=errors,
        )
        max_delay_ok = _bounded_int(
            retry.get("max_delay_seconds"), path="$.retry_policy.max_delay_seconds",
            minimum=1, maximum=300, errors=errors,
        )
        if (base_delay_ok and max_delay_ok
                and retry["base_delay_seconds"] > retry["max_delay_seconds"]):
            errors.append("$.retry_policy.base_delay_seconds cannot exceed max_delay_seconds")

    if not isinstance(graph.get("cancellation_policy"), str) or graph["cancellation_policy"] not in {
        "stop_unstarted", "request_inflight_then_stop"
    }:
        errors.append("$.cancellation_policy is unsupported")

    entrypoints = graph.get("entrypoints")
    if not isinstance(entrypoints, list) or not 1 <= len(entrypoints) <= 10:
        errors.append("$.entrypoints must contain 1..10 step IDs")
        entrypoints = []
    elif len(entrypoints) != len(set(x for x in entrypoints if isinstance(x, str))):
        errors.append("$.entrypoints contains duplicate step IDs")
    for index, entrypoint in enumerate(entrypoints):
        _string(entrypoint, path=f"$.entrypoints[{index}]", pattern=_ID_RE,
                maximum=64, errors=errors)

    nodes_value = graph.get("nodes")
    if not isinstance(nodes_value, list) or not 1 <= len(nodes_value) <= 50:
        errors.append("$.nodes must contain 1..50 nodes")
        nodes_value = []

    nodes: dict[str, dict[str, Any]] = {}
    output_ports: dict[str, dict[str, str]] = {}
    input_ports: dict[str, dict[str, str]] = {}
    dependency_map: dict[str, list[str]] = {}

    for index, node in enumerate(nodes_value):
        path = f"$.nodes[{index}]"
        if not _object_errors(
            node, path=path, allowed=_NODE_KEYS,
            required=_NODE_KEYS, errors=errors,
        ):
            continue
        node_id_ok = _string(
            node.get("id"), path=f"{path}.id", pattern=_ID_RE,
            maximum=64, errors=errors,
        )
        _string(
            node.get("operation_id"), path=f"{path}.operation_id",
            pattern=_OPERATION_RE, maximum=128, minimum=3, errors=errors,
        )
        if not isinstance(node.get("runtime"), str) or node["runtime"] not in {"local", "github"}:
            errors.append(f"{path}.runtime must be local or github")
        deps = node.get("depends_on")
        if not isinstance(deps, list) or len(deps) > 50:
            errors.append(f"{path}.depends_on must be an array with at most 50 IDs")
            deps = []
        else:
            if any(not isinstance(dep, str) for dep in deps):
                errors.append(f"{path}.depends_on entries must be strings")
            if len(deps) != len(set(dep for dep in deps if isinstance(dep, str))):
                errors.append(f"{path}.depends_on contains duplicate IDs")
            for dep_index, dep in enumerate(deps):
                _string(dep, path=f"{path}.depends_on[{dep_index}]",
                        pattern=_ID_RE, maximum=64, errors=errors)
        input_ports_for_node = _validate_ports(
            node.get("inputs"), path=f"{path}.inputs", errors=errors
        )
        output_ports_for_node = _validate_ports(
            node.get("outputs"), path=f"{path}.outputs", errors=errors
        )
        timeout_ok = _bounded_int(
            node.get("timeout_seconds"), path=f"{path}.timeout_seconds",
            minimum=1, maximum=1800, errors=errors,
        )
        output_size_ok = _bounded_int(
            node.get("max_output_bytes"), path=f"{path}.max_output_bytes",
            minimum=1, maximum=1048576, errors=errors,
        )
        if timeout_ok and _is_int(graph_timeout) and node["timeout_seconds"] > graph_timeout:
            errors.append(f"{path}.timeout_seconds exceeds workflow timeout")
        if output_size_ok and _is_int(max_artifact_bytes) and node["max_output_bytes"] > max_artifact_bytes:
            errors.append(f"{path}.max_output_bytes exceeds workflow artifact limit")
        if node_id_ok:
            node_id = node["id"]
            if node_id in nodes:
                errors.append(f"$.nodes contains duplicate node ID {node_id!r}")
            else:
                nodes[node_id] = node
                output_ports[node_id] = output_ports_for_node
                input_ports[node_id] = input_ports_for_node
                dependency_map[node_id] = deps

    if limits_valid and isinstance(nodes_value, list) and nodes:
        parallel = limits.get("max_parallel_steps")
        if _is_int(parallel) and parallel > len(nodes):
            errors.append("$.limits.max_parallel_steps exceeds node count")

    for node_id, deps in dependency_map.items():
        for dependency in deps:
            if not isinstance(dependency, str):
                continue
            if dependency == node_id:
                errors.append(f"node {node_id!r} cannot depend on itself")
            elif dependency not in nodes:
                errors.append(f"node {node_id!r} depends on unknown step {dependency!r}")

    for entrypoint in entrypoints:
        if isinstance(entrypoint, str):
            if entrypoint not in nodes:
                errors.append(f"entrypoint {entrypoint!r} does not identify a node")
            elif dependency_map.get(entrypoint):
                errors.append(f"entrypoint {entrypoint!r} cannot have dependencies")

    # DFS over predecessor links rejects cycles, including disconnected cycles.
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node_id: str) -> None:
        if node_id in visiting:
            errors.append(f"workflow graph contains a dependency cycle at {node_id!r}")
            return
        if node_id in visited:
            return
        visiting.add(node_id)
        for dependency in dependency_map.get(node_id, []):
            if isinstance(dependency, str) and dependency in nodes:
                visit(dependency)
        visiting.remove(node_id)
        visited.add(node_id)

    for node_id in sorted(nodes):
        visit(node_id)

    # Every node must be reachable from a declared root; isolated components
    # cannot silently become runnable jobs.
    dependents: dict[str, list[str]] = {node_id: [] for node_id in nodes}
    for node_id, deps in dependency_map.items():
        for dependency in deps:
            if isinstance(dependency, str) and dependency in dependents:
                dependents[dependency].append(node_id)
    reachable: set[str] = set()
    pending = [item for item in entrypoints if isinstance(item, str) and item in nodes]
    while pending:
        current = pending.pop()
        if current in reachable:
            continue
        reachable.add(current)
        pending.extend(sorted(dependents.get(current, []), reverse=True))
    for node_id in sorted(set(nodes) - reachable):
        errors.append(f"node {node_id!r} is not reachable from a declared entrypoint")

    edges = graph.get("artifact_edges")
    if not isinstance(edges, list) or len(edges) > 200:
        errors.append("$.artifact_edges must be an array with at most 200 edges")
        edges = []
    incoming_inputs: set[tuple[str, str]] = set()
    seen_edges: set[tuple[str, str, str, str]] = set()
    for index, edge in enumerate(edges):
        path = f"$.artifact_edges[{index}]"
        if not _object_errors(
            edge, path=path, allowed=_EDGE_KEYS,
            required=_EDGE_KEYS, errors=errors,
        ):
            continue
        from_step, from_output = edge.get("from_step"), edge.get("from_output")
        to_step, to_input = edge.get("to_step"), edge.get("to_input")
        for field, value in (
            ("from_step", from_step), ("from_output", from_output),
            ("to_step", to_step), ("to_input", to_input),
        ):
            _string(value, path=f"{path}.{field}", pattern=_ID_RE,
                    maximum=64, errors=errors)
        max_bytes_ok = _bounded_int(
            edge.get("max_bytes"), path=f"{path}.max_bytes",
            minimum=1, maximum=1048576, errors=errors,
        )
        if not all(isinstance(x, str) for x in (from_step, from_output, to_step, to_input)):
            continue
        edge_key = (from_step, from_output, to_step, to_input)
        if edge_key in seen_edges:
            errors.append(f"{path} duplicates an artifact edge")
        seen_edges.add(edge_key)
        if from_step not in nodes or to_step not in nodes:
            errors.append(f"{path} references an unknown node")
            continue
        if from_step == to_step:
            errors.append(f"{path} cannot connect a node to itself")
        if from_step not in dependency_map.get(to_step, []):
            errors.append(f"{path} target must directly depend on its source step")
        source_port = output_ports.get(from_step, {}).get(from_output)
        target_port = input_ports.get(to_step, {}).get(to_input)
        if source_port is None:
            errors.append(f"{path} references an unknown source output")
        if target_port is None:
            errors.append(f"{path} references an unknown target input")
        if (source_port is not None and target_port is not None
                and source_port[0] != target_port[0]):
            errors.append(f"{path} connects incompatible port types")
        input_key = (to_step, to_input)
        if input_key in incoming_inputs:
            errors.append(f"{path} connects more than one source to the same input")
        incoming_inputs.add(input_key)
        if max_bytes_ok and _is_int(max_artifact_bytes) and edge["max_bytes"] > max_artifact_bytes:
            errors.append(f"{path}.max_bytes exceeds workflow artifact limit")
        source_limit = nodes[from_step].get("max_output_bytes")
        if max_bytes_ok and _is_int(source_limit) and edge["max_bytes"] > source_limit:
            errors.append(f"{path}.max_bytes exceeds source output limit")

    # Version 1 has no external/workflow-input declaration. Every required
    # operation input must therefore be satisfied by one typed artifact edge.
    for node_id, ports in input_ports.items():
        for port_name, (_, required_flag) in ports.items():
            if required_flag and (node_id, port_name) not in incoming_inputs:
                errors.append(
                    f"required input {node_id!r}.{port_name!r} has no artifact edge"
                )

    if errors:
        # Stable ordering makes diagnostics reproducible for identical input.
        raise WorkflowGraphValidationError("; ".join(sorted(set(errors))))

    return graph


def workflow_graph_digest(graph: Any) -> str:
    """Return the SHA-256 of a validated graph using canonical JSON encoding."""
    validate_workflow_graph(graph)
    encoded = json.dumps(
        graph, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
