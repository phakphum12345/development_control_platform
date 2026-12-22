"""Versioned, fail-closed capability catalog for the DCP MCP control plane.

This catalog is metadata only: a capability is not callable until a separately
reviewed adapter is registered and its server-side authorization is enforced.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
import re
from typing import Any


CATALOG_VERSION = 1
_CAPABILITY_STATES = frozenset({"implemented", "disabled", "blocked", "unknown"})
_TOOL_CLASSES = frozenset({"read_only", "write"})
_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_AUDIT_PATTERN = re.compile(r"^mcp\.(read|write)\.[a-z][a-z0-9_.-]{1,95}$")


@dataclass(frozen=True, slots=True)
class Capability:
    """Closed description of one potential MCP tool capability."""

    name: str
    description: str
    input_schema: dict[str, Any]
    tool_class: str
    required_scopes: tuple[str, ...]
    audit_action: str
    idempotency: str
    side_effect: str
    evidence: str
    status: str = "disabled"

    def to_dict(self) -> dict[str, Any]:
        """Return a detached JSON-compatible representation."""
        value = asdict(self)
        value["required_scopes"] = list(self.required_scopes)
        return deepcopy(value)


def _object_schema(properties: dict[str, dict[str, Any]], required: tuple[str, ...]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": deepcopy(properties),
        "required": list(required),
        "additionalProperties": False,
    }


def _string(minimum: int = 1, maximum: int = 200) -> dict[str, Any]:
    return {"type": "string", "minLength": minimum, "maxLength": maximum}


def _positive_integer(maximum: int = 2_147_483_647) -> dict[str, Any]:
    return {"type": "integer", "minimum": 1, "maximum": maximum}


def _read_capability(
    name: str,
    description: str,
    properties: dict[str, dict[str, Any]],
    required: tuple[str, ...],
    scope: str,
    evidence: str,
) -> Capability:
    return Capability(
        name=name,
        description=description,
        input_schema=_object_schema(properties, required),
        tool_class="read_only",
        required_scopes=(scope,),
        audit_action=f"mcp.read.{name}",
        idempotency="read_only",
        side_effect="none",
        evidence=evidence,
        # No adapter is enabled by this contract-only slice.
        status="disabled",
    )


_READ_ONLY_CAPABILITIES = (
    _read_capability(
        "repository_list",
        "List repositories visible to the authenticated DCP principal.",
        {"owner": _string(maximum=100)},
        ("owner",),
        "repository:read",
        "repository_catalog_reference",
    ),
    _read_capability(
        "repository_ref_get",
        "Verify and inspect one repository ref.",
        {"owner": _string(maximum=100), "repo": _string(maximum=100), "ref": _string(maximum=255)},
        ("owner", "repo", "ref"),
        "repository:read",
        "ref_resolution",
    ),
    _read_capability(
        "repository_commit_get",
        "Inspect one full commit SHA in an authorized repository.",
        {"owner": _string(maximum=100), "repo": _string(maximum=100), "sha": {"type": "string", "pattern": "^[0-9a-fA-F]{40}$"}},
        ("owner", "repo", "sha"),
        "repository:read",
        "commit_reference",
    ),
    _read_capability(
        "issue_get",
        "Inspect an issue visible through the authorized repository catalog.",
        {"owner": _string(maximum=100), "repo": _string(maximum=100), "issue_number": _positive_integer()},
        ("owner", "repo", "issue_number"),
        "issue:read",
        "issue_reference",
    ),
    _read_capability(
        "pull_request_get",
        "Inspect a pull request and its source/base refs.",
        {"owner": _string(maximum=100), "repo": _string(maximum=100), "pull_number": _positive_integer()},
        ("owner", "repo", "pull_number"),
        "pull_request:read",
        "pull_request_reference",
    ),
    _read_capability(
        "workflow_runs_list",
        "Inspect workflow runs for an authorized repository commit.",
        {"owner": _string(maximum=100), "repo": _string(maximum=100), "commit_sha": {"type": "string", "pattern": "^[0-9a-fA-F]{40}$"}},
        ("owner", "repo", "commit_sha"),
        "workflow:read",
        "workflow_run_references",
    ),
    _read_capability(
        "job_status_get",
        "Inspect a DCP-owned job status without exposing private execution payloads.",
        {"job_id": _string(maximum=128)},
        ("job_id",),
        "job:read",
        "job_status_reference",
    ),
    _read_capability(
        "runner_status_get",
        "Inspect a DCP runner's freshness-bound status.",
        {"runner_id": _string(maximum=128)},
        ("runner_id",),
        "runner:read",
        "runner_status_reference",
    ),
    _read_capability(
        "evidence_get",
        "Retrieve a bounded evidence or checkpoint reference.",
        {"evidence_id": _string(maximum=160)},
        ("evidence_id",),
        "evidence:read",
        "evidence_reference",
    ),
)


def validate_capability(capability: Capability) -> None:
    """Reject ambiguous, open-ended, or side-effect-misclassified entries."""
    if not isinstance(capability, Capability):
        raise ValueError("Capability entries must use the Capability contract.")
    if not _NAME_PATTERN.fullmatch(capability.name):
        raise ValueError("Capability name is invalid.")
    if not isinstance(capability.description, str) or not capability.description.strip():
        raise ValueError("Capability description is required.")
    if capability.status not in _CAPABILITY_STATES:
        raise ValueError("Capability status is not recognized.")
    if capability.tool_class not in _TOOL_CLASSES:
        raise ValueError("Capability class is not recognized.")
    if (
        not isinstance(capability.required_scopes, (tuple, list))
        or not capability.required_scopes
        or any(
            not isinstance(scope, str) or not scope.strip()
            for scope in capability.required_scopes
        )
        or len(set(capability.required_scopes)) != len(capability.required_scopes)
    ):
        raise ValueError("Every capability requires unique explicit authorization scopes.")
    if not _AUDIT_PATTERN.fullmatch(capability.audit_action):
        raise ValueError("Capability requires a namespaced audit action.")
    if not isinstance(capability.evidence, str) or not capability.evidence.strip():
        raise ValueError("Capability evidence contract is required.")

    schema = capability.input_schema
    if (
        not isinstance(schema, dict)
        or schema.get("type") != "object"
        or schema.get("additionalProperties") is not False
        or not isinstance(schema.get("properties"), dict)
        or not isinstance(schema.get("required"), list)
    ):
        raise ValueError("MCP inputs must use a closed object schema.")
    if any(
        not isinstance(key, str) or not isinstance(value, dict)
        for key, value in schema["properties"].items()
    ):
        raise ValueError("MCP input properties must have named object schemas.")
    if (
        any(not isinstance(key, str) for key in schema["required"])
        or len(set(schema["required"])) != len(schema["required"])
        or any(key not in schema["properties"] for key in schema["required"])
    ):
        raise ValueError("Required MCP inputs must be unique declared properties.")
    supported_property_types = {"string", "integer", "number", "boolean", "array", "object"}
    if any(
        value.get("type") not in supported_property_types
        for value in schema["properties"].values()
    ):
        raise ValueError("MCP input properties require supported JSON Schema types.")

    if capability.tool_class == "read_only":
        if capability.side_effect != "none" or capability.idempotency != "read_only":
            raise ValueError("Read-only capabilities cannot declare side effects.")
        if capability.audit_action.startswith("mcp.write."):
            raise ValueError("Read-only capabilities cannot use write audit actions.")
    elif capability.status == "implemented":
        raise ValueError("Write capabilities require a separate approval and gate contract.")


def validate_catalog(capabilities: tuple[Capability, ...] | list[Capability]) -> None:
    """Validate the complete catalog and reject duplicate tool names."""
    seen: set[str] = set()
    for capability in capabilities:
        validate_capability(capability)
        if capability.name in seen:
            raise ValueError("Capability names must be unique.")
        seen.add(capability.name)


validate_catalog(_READ_ONLY_CAPABILITIES)


def list_capabilities() -> dict[str, Any]:
    """Return the version and detached capability map for operator inspection."""
    return {
        "catalog_version": CATALOG_VERSION,
        "capabilities": [item.to_dict() for item in _READ_ONLY_CAPABILITIES],
    }


def _copy_capability(item: Capability) -> Capability:
    """Return an independent capability object with detached schema data."""
    return Capability(
        **{
            **item.to_dict(),
            "required_scopes": tuple(item.required_scopes),
        }
    )


def enabled_capabilities() -> tuple[Capability, ...]:
    """Return detached implemented entries; disabled placeholders are never callable."""
    return tuple(
        _copy_capability(item)
        for item in _READ_ONLY_CAPABILITIES
        if item.status == "implemented"
    )


def get_capability(name: str) -> Capability | None:
    """Look up one catalog entry without exposing mutable catalog state."""
    for item in _READ_ONLY_CAPABILITIES:
        if item.name == name:
            return _copy_capability(item)
    return None
