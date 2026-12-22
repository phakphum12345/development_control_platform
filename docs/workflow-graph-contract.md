# DCP Declarative Workflow Graph Contract

**Status:** schema and static validator foundation; not an execution or authorization contract.

## Purpose

The workflow graph is a bounded declarative planning input. It describes operation references, runtime selection, dependency order, typed ports, artifact edges, resource bounds, retry policy and cancellation behavior. A graph is not a grant of authority.

- The schema is `schemas/workflow-graph.schema.json` (JSON Schema Draft 2020-12, version 1).
- The pure Python validator is `tools/cloud_gateway/workflow_graph.py`.
- Contract and adversarial tests are `tests/test_cloud_gateway_workflow_graph.py`.

## Shape and limits

A graph has a stable `workflow_id`, display name, one or more root `entrypoints`, a bounded set of nodes and typed artifact edges. Each node refers to a catalog `operation_id`, selects exactly one runtime (`local` or `github`), declares predecessor IDs and typed input/output ports, and has timeout/output-size ceilings.

Version 1 bounds the graph to 50 nodes, 200 artifact edges, 10 entrypoints, a 3,600-second graph timeout, 10 parallel steps, 1 MiB per artifact and at most 3 attempts. Node timeouts are bounded to 1,800 seconds and node output to 1 MiB. These are schema ceilings, not default resource grants; server policy may impose lower limits. The Python validator also caps the serialized JSON value budget at 1 MiB and nesting depth at 12 before deeper validation.

The graph must be a DAG. Entrypoints must exist and be roots. Every node must be reachable from a declared entrypoint. Every artifact edge must bind a declared source output to a declared destination input of the same type; the destination must directly depend on the source. Every required operation input must have exactly one declared artifact-edge source in schema version 1 (external workflow inputs are not part of this version). An input may have at most one artifact-edge source.

## Authority separation

The schema intentionally rejects unknown fields. It does not accept tenant IDs, principal IDs, roles, permissions, approval decisions, repository grants, provider credentials, secret references, lease tokens, shell commands, executable scripts, arbitrary URLs, filesystem paths or caller-defined capability claims.

An `operation_id` is only an identifier to be resolved against the server-owned node catalog (tracked separately in #445). It is not executable text. Runtime labels and graph validity do not establish runtime trust or availability.

The planner and Gateway must separately resolve verified identity, tenant membership, resource ownership, operation permissions, provider connection scopes, runtime health, data classification, approval policy, quota and current revocation state. Unknown or stale evidence blocks execution. A client-supplied graph cannot override these decisions.

## Validation behavior

`validate_workflow_graph()` uses only the Python standard library. It rejects non-JSON/non-finite/cyclic values, over-deep or oversized inputs, unknown fields, malformed IDs, unsupported enums, boolean-as-integer values, duplicate nodes/ports, unknown/self dependencies, cycles, disconnected nodes, malformed entrypoints, unbound required inputs, invalid port bindings, type mismatches, unbounded limits and oversized artifact edges. JSON Schema integer semantics are matched, including finite integral JSON numbers such as 1.0, while booleans are rejected as integers. Diagnostics are deterministically ordered.

`workflow_graph_digest()` validates before producing SHA-256 over canonical JSON (sorted object keys, compact separators, UTF-8). Array order remains meaningful. The digest is an integrity identifier for the exact graph representation, not an authorization token or signature.

## Execution boundary

This contract does not create a Job, claim a Runner lease, call GitHub, connect an account, copy an artifact, run a process, create cloud resources or mutate a host. A later dispatcher must reuse the existing JobStore/Runner lease authority and revalidate all policy at the protected resource boundary. Local execution remains blocked by #239/#240 and applicable host acceptance gates. Hybrid data movement remains blocked until tenant ownership, artifact integrity and retention gates pass.

## Verification

Run:

```sh
python -m unittest tests.test_cloud_gateway_workflow_graph -v
```

The test suite validates the JSON Schema itself and the pure graph validator, including cycles, unreachable nodes, caller-supplied authority/executor fields, unhashable malformed enum values, invalid artifact bindings, type mismatch and duplicate input sources.
