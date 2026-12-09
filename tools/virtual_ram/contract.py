"""Pure, side-effect-free contract validation for DCP Virtual RAM configuration.

This module validates desired configuration only. It does not probe hosts, execute
commands, alter memory settings, persist data, or authorize operations.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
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
    "audit_log_view", "permission_management_ui",
})
ROOT_KEYS = frozenset({
    "schema_version", "config_id", "revision", "preset", "deployment_surfaces",
    "interfaces", "modes", "capabilities", "governance", "metadata",
})
SET_FIELDS = ("deployment_surfaces", "interfaces", "modes", "capabilities")
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


@dataclass(frozen=True)
class VirtualRAMGovernance:
    preview_before_apply: bool
    backup_configuration: bool
    rollback: bool
    audit_log_view: bool
    permission_management_ui: bool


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

    def __post_init__(self) -> None:
        # Frozen dataclasses are only deeply immutable when every nested value is immutable.
        for field_name in SET_FIELDS:
            if not isinstance(getattr(self, field_name), tuple) or any(
                not isinstance(item, str) for item in getattr(self, field_name)
            ):
                raise VirtualRAMConfigError(f"{field_name} must be an immutable tuple of strings")
        if not isinstance(self.governance, VirtualRAMGovernance):
            raise VirtualRAMConfigError("governance must be a VirtualRAMGovernance value")
        if not isinstance(self.metadata, tuple) or any(
            not isinstance(pair, tuple) or len(pair) != 2
            or not all(isinstance(item, str) for item in pair)
            for pair in self.metadata
        ):
            raise VirtualRAMConfigError("metadata must be an immutable tuple of string pairs")
        if len({key for key, _ in self.metadata}) != len(self.metadata):
            raise VirtualRAMConfigError("metadata keys must be unique")
        validate_config({
            "schema_version": self.schema_version,
            "config_id": self.config_id,
            "revision": self.revision,
            "preset": self.preset,
            "deployment_surfaces": list(self.deployment_surfaces),
            "interfaces": list(self.interfaces),
            "modes": list(self.modes),
            "capabilities": list(self.capabilities),
            "governance": {
                "preview_before_apply": self.governance.preview_before_apply,
                "backup_configuration": self.governance.backup_configuration,
                "rollback": self.governance.rollback,
                "audit_log_view": self.governance.audit_log_view,
                "permission_management_ui": self.governance.permission_management_ui,
            },
            **({"metadata": dict(self.metadata)} if self.metadata else {}),
        })


class VirtualRAMConfigError(ValueError):
    """Raised when a desired configuration violates the versioned contract."""


def _require_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise VirtualRAMConfigError(f"{label} must be an object")
    return value


def _check_keys(value: dict[str, Any], allowed: frozenset[str], label: str) -> None:
    if any(not isinstance(key, str) for key in value):
        raise VirtualRAMConfigError(f"{label} keys must be strings")
    unknown = set(value) - allowed
    if unknown:
        raise VirtualRAMConfigError(f"{label} contains unknown fields: {', '.join(sorted(unknown))}")


def _check_string(value: Any, label: str) -> None:
    if not isinstance(value, str):
        raise VirtualRAMConfigError(f"{label} must be a string")
    if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise VirtualRAMConfigError(f"{label} contains invalid Unicode surrogate code points")


def _check_integer(value: Any, label: str, minimum: int, maximum: int) -> int:
    # JSON Schema Draft 2020-12 treats mathematically integral numbers as integers.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise VirtualRAMConfigError(f"{label} must be an integer")
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise VirtualRAMConfigError(f"{label} must be an integer")
    normalized = int(value)
    if not minimum <= normalized <= maximum:
        raise VirtualRAMConfigError(f"{label} must be between {minimum} and {maximum}")
    return normalized


def _check_string_list(value: Any, allowed: frozenset[str], label: str) -> None:
    if not isinstance(value, list):
        raise VirtualRAMConfigError(f"{label} must be an array")
    for item in value:
        _check_string(item, f"{label} entries")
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

    normalized = copy.deepcopy(value)
    normalized["schema_version"] = _check_integer(
        value["schema_version"], "schema_version", SCHEMA_VERSION, SCHEMA_VERSION
    )
    config_id = value["config_id"]
    _check_string(config_id, "config_id")
    if not UUID_RE.fullmatch(config_id):
        raise VirtualRAMConfigError("config_id must be a canonical lowercase UUID")
    try:
        if str(uuid.UUID(config_id)) != config_id:
            raise ValueError
    except (ValueError, AttributeError):
        raise VirtualRAMConfigError("config_id must be a canonical lowercase UUID") from None
    normalized["revision"] = _check_integer(value["revision"], "revision", 1, 2_147_483_647)
    _check_string(value["preset"], "preset")
    if value["preset"] not in PRESETS:
        raise VirtualRAMConfigError("preset must be custom")
    for field, allowed in (
        ("deployment_surfaces", DEPLOYMENT_SURFACES),
        ("interfaces", INTERFACES),
        ("modes", MODES),
        ("capabilities", CAPABILITIES),
    ):
        _check_string_list(value[field], allowed, field)

    governance = _require_object(value["governance"], "governance")
    _check_keys(governance, GOVERNANCE_KEYS, "governance")
    if set(governance) != GOVERNANCE_KEYS:
        raise VirtualRAMConfigError("governance must define every governance preference")
    if any(type(flag) is not bool for flag in governance.values()):
        raise VirtualRAMConfigError("governance preferences must be booleans")

    if "metadata" in value:
        metadata = _require_object(value["metadata"], "metadata")
        _check_keys(metadata, frozenset({"display_name", "description"}), "metadata")
        if "display_name" in metadata:
            _check_string(metadata["display_name"], "metadata.display_name")
            if not 1 <= len(metadata["display_name"]) <= 80:
                raise VirtualRAMConfigError("metadata.display_name must contain 1 to 80 characters")
        if "description" in metadata:
            _check_string(metadata["description"], "metadata.description")
            if len(metadata["description"]) > 500:
                raise VirtualRAMConfigError("metadata.description must be at most 500 characters")
    return normalized


def canonical_config_json(config: Any) -> str:
    """Return deterministic canonical JSON after strict validation.

    Selection arrays are mathematical sets in version 1, so their order is
    normalized before serialization and hashing.
    """
    validated = validate_config(config)
    for field in SET_FIELDS:
        validated[field] = sorted(validated[field])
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
