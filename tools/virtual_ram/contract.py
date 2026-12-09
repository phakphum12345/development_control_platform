"""Pure, side-effect-free contract validation for DCP Virtual RAM configuration.

This module validates desired configuration only. It does not probe hosts, execute
commands, alter memory settings, persist data, or authorize operations.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from typing import Any

SCHEMA_VERSION = 1
PRESETS = frozenset({"custom"})
DEPLOYMENT_SURFACES = frozenset({
    "standalone_application", "research_os_integration",
    "dcp_control_panel", "universal_core",
})
INTERFACES = frozenset({"graphical_ui", "command_line", "rest_api", "automatic_control"})
MODES = frozenset({"manual", "automatic", "scheduled", "adaptive"})
CAPABILITIES = frozenset({
    "physical_ram_monitor", "linux_zram", "linux_ssd_swap", "windows_pagefile",
    "memory_cache", "memory_leak_detection", "oom_detection",
    "memory_pressure_analysis", "predictive_management", "workload_profiles",
    "application_memory_policy", "zram_optimization", "swap_pagefile_optimization",
    "cache_management", "emergency_stop", "watchdog", "safe_mode",
    "tamper_detection", "recovery_points", "change_approval",
    "ssd_health_monitoring", "io_pressure_monitoring", "performance_benchmarking",
    "resource_cost_control", "multi_device_management", "centralized_policy",
    "agent_health", "offline_mode", "cross_platform_compatibility",
})
GOVERNANCE_KEYS = frozenset({
    "preview_before_apply", "backup_configuration", "rollback",
    "audit_log", "permission_control",
})
ROOT_KEYS = frozenset({
    "schema_version", "config_id", "revision", "preset", "deployment_surfaces",
    "interfaces", "modes", "capabilities", "governance", "metadata",
})
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


@dataclass(frozen=True)
class VirtualRAMGovernance:
    preview_before_apply: bool
    backup_configuration: bool
    rollback: bool
    audit_log: bool
    permission_control: bool


@dataclass(frozen=True)
class VirtualRAMConfig:
    schema_version: int
    config_id: str
    revision: int
    preset: str
    deployment_surfaces: tuple[str, ...]
    interfaces: tuple[str, ...]
    modes: tuple[str, ...]
    capabilities: tuple[str, ...]
    governance: VirtualRAMGovernance
    metadata: tuple[tuple[str, str], ...] = ()


class VirtualRAMConfigError(ValueError):
    """Raised when a desired configuration violates the versioned contract."""


def _require_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise VirtualRAMConfigError(f"{label} must be an object")
    return value


def _check_keys(value: dict[str, Any], allowed: frozenset[str], label: str) -> None:
    unknown = set(value) - allowed
    if unknown:
        raise VirtualRAMConfigError(f"{label} contains unknown fields: {', '.join(sorted(unknown))}")


def _check_string_list(value: Any, allowed: frozenset[str], label: str) -> None:
    if not isinstance(value, list):
        raise VirtualRAMConfigError(f"{label} must be an array")
    if any(not isinstance(item, str) for item in value):
        raise VirtualRAMConfigError(f"{label} entries must be strings")
    if len(value) != len(set(value)):
        raise VirtualRAMConfigError(f"{label} must not contain duplicates")
    unknown = set(value) - allowed
    if unknown:
        raise VirtualRAMConfigError(f"{label} contains unsupported values: {', '.join(sorted(unknown))}")


def validate_config(config: Any) -> dict[str, Any]:
    """Validate and return a defensive deep copy of inert desired configuration.

    Free-form metadata remains untrusted display text. Callers must escape it for
    the output context and must not treat it as authority or executable input.
    """
    value = _require_object(config, "config")
    _check_keys(value, ROOT_KEYS, "config")
    missing = ROOT_KEYS.intersection({
        "schema_version", "config_id", "revision", "preset", "deployment_surfaces",
        "interfaces", "modes", "capabilities", "governance",
    }) - set(value)
    if missing:
        raise VirtualRAMConfigError(f"config is missing required fields: {', '.join(sorted(missing))}")
    if type(value["schema_version"]) is not int or value["schema_version"] != SCHEMA_VERSION:
        raise VirtualRAMConfigError("unsupported schema_version")
    config_id = value["config_id"]
    if not isinstance(config_id, str) or not UUID_RE.fullmatch(config_id):
        raise VirtualRAMConfigError("config_id must be a canonical lowercase UUID")
    try:
        if str(uuid.UUID(config_id)) != config_id:
            raise ValueError
    except (ValueError, AttributeError):
        raise VirtualRAMConfigError("config_id must be a canonical lowercase UUID") from None
    revision = value["revision"]
    if type(revision) is not int or not 1 <= revision <= 2_147_483_647:
        raise VirtualRAMConfigError("revision must be an integer between 1 and 2147483647")
    if not isinstance(value["preset"], str) or value["preset"] not in PRESETS:
        raise VirtualRAMConfigError("preset must be custom")
    _check_string_list(value["deployment_surfaces"], DEPLOYMENT_SURFACES, "deployment_surfaces")
    _check_string_list(value["interfaces"], INTERFACES, "interfaces")
    _check_string_list(value["modes"], MODES, "modes")
    _check_string_list(value["capabilities"], CAPABILITIES, "capabilities")

    governance = _require_object(value["governance"], "governance")
    _check_keys(governance, GOVERNANCE_KEYS, "governance")
    if set(governance) != GOVERNANCE_KEYS:
        raise VirtualRAMConfigError("governance must define every governance control")
    if any(type(flag) is not bool for flag in governance.values()):
        raise VirtualRAMConfigError("governance controls must be booleans")

    if "metadata" in value:
        metadata = _require_object(value["metadata"], "metadata")
        _check_keys(metadata, frozenset({"display_name", "description"}), "metadata")
        if "display_name" in metadata and (
            not isinstance(metadata["display_name"], str)
            or not 1 <= len(metadata["display_name"]) <= 80
        ):
            raise VirtualRAMConfigError("metadata.display_name must contain 1 to 80 characters")
        if "description" in metadata and (
            not isinstance(metadata["description"], str) or len(metadata["description"]) > 500
        ):
            raise VirtualRAMConfigError("metadata.description must be at most 500 characters")
    # Return an isolated snapshot: nested caller-owned mappings must not remain aliased.
    return copy.deepcopy(value)


def canonical_config_json(config: Any) -> str:
    """Return deterministic canonical JSON after strict validation."""
    validated = validate_config(config)
    return json.dumps(validated, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def config_digest(config: Any) -> str:
    """Return the SHA-256 digest of the canonical validated configuration."""
    return hashlib.sha256(canonical_config_json(config).encode("utf-8")).hexdigest()


def parse_config(config: Any) -> VirtualRAMConfig:
    """Validate input and return an immutable, typed configuration value."""
    value = validate_config(config)
    governance = VirtualRAMGovernance(**value["governance"])
    metadata = tuple(sorted(value.get("metadata", {}).items()))
    return VirtualRAMConfig(
        schema_version=value["schema_version"],
        config_id=value["config_id"],
        revision=value["revision"],
        preset=value["preset"],
        deployment_surfaces=tuple(value["deployment_surfaces"]),
        interfaces=tuple(value["interfaces"]),
        modes=tuple(value["modes"]),
        capabilities=tuple(value["capabilities"]),
        governance=governance,
        metadata=metadata,
    )
