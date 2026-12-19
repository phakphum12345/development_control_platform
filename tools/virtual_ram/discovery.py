"""Read-only host memory capability evidence for Virtual RAM Manager.

Discovery reads OS-provided telemetry only. It never invokes a shell, changes host
settings, installs packages, starts services, requests elevation or applies memory policy.
Callers should run probes only from an explicitly authorized local diagnostic context.
"""
from __future__ import annotations

import ctypes
import glob
import math
import platform
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


AVAILABLE = "available"
UNAVAILABLE = "unavailable"
UNKNOWN = "unknown"
_HIGH = "high"
_MEDIUM = "medium"
_LOW = "low"


@dataclass(frozen=True)
class CapabilityEvidence:
    capability_id: str
    availability: str
    source: str
    observed_at_utc: str
    platform: str
    platform_version: str
    confidence: str
    value: dict

    def __post_init__(self) -> None:
        if self.availability not in {AVAILABLE, UNAVAILABLE, UNKNOWN}:
            raise ValueError("invalid capability availability")
        if self.confidence not in {_HIGH, _MEDIUM, _LOW}:
            raise ValueError("invalid evidence confidence")
        if not all(isinstance(item, str) and item for item in (
            self.capability_id, self.source, self.observed_at_utc, self.platform, self.platform_version
        )):
            raise ValueError("evidence identity fields must be non-empty strings")
        if not isinstance(self.value, dict):
            raise ValueError("evidence value must be an object")


def _timestamp(value: str | None) -> str:
    if value is not None:
        return value
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _evidence(
    capability_id: str,
    availability: str,
    source: str,
    observed_at: str,
    platform_name: str,
    platform_version: str,
    confidence: str,
    value: dict | None = None,
) -> CapabilityEvidence:
    return CapabilityEvidence(
        capability_id=capability_id,
        availability=availability,
        source=source,
        observed_at_utc=observed_at,
        platform=platform_name,
        platform_version=platform_version,
        confidence=confidence,
        value=value or {},
    )


def _read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _linux_meminfo(text: str) -> dict[str, int]:
    result: dict[str, int] = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0].endswith(":"):
            key = fields[0][:-1]
            try:
                amount = int(fields[1], 10)
            except ValueError:
                continue
            if len(fields) >= 3 and fields[2] == "kB":
                amount *= 1024
            result[key] = amount
    return result


def _parse_swaps(text: str) -> list[dict]:
    lines = text.splitlines()
    if not lines or not lines[0].startswith("Filename"):
        raise ValueError("/proc/swaps header is missing")
    entries = []
    for line in lines[1:]:
        fields = line.split()
        if len(fields) != 5:
            raise ValueError("/proc/swaps contains a malformed entry")
        try:
            size_kib, used_kib, priority = (int(fields[index], 10) for index in (2, 3, 4))
        except ValueError as exc:
            raise ValueError("/proc/swaps contains invalid numeric fields") from exc
        if size_kib < 0 or used_kib < 0 or used_kib > size_kib:
            raise ValueError("/proc/swaps contains out-of-range values")
        entries.append({
            "filename": fields[0],
            "type": fields[1],
            "size_bytes": size_kib * 1024,
            "used_bytes": used_kib * 1024,
            "priority": priority,
        })
    return entries


def _parse_pressure(text: str) -> dict[str, dict[str, float | int]]:
    result = {}
    for line in text.splitlines():
        fields = line.split()
        if not fields or fields[0] not in {"some", "full"}:
            continue
        metrics: dict[str, float | int] = {}
        for field in fields[1:]:
            if "=" not in field:
                continue
            key, raw = field.split("=", 1)
            try:
                metrics[key] = int(raw) if key == "total" else float(raw)
            except ValueError as exc:
                raise ValueError("memory pressure metrics are malformed") from exc
        if not {"avg10", "avg60", "avg300", "total"}.issubset(metrics):
            raise ValueError("memory pressure metrics are incomplete")
        if any(
            not isinstance(metrics[key], (int, float))
            or not math.isfinite(metrics[key])
            or metrics[key] < 0
            for key in ("avg10", "avg60", "avg300", "total")
        ):
            raise ValueError("memory pressure metrics are out of range")
        result[fields[0]] = metrics
    if "some" not in result:
        raise ValueError("memory pressure some line is missing")
    return result


def discover_linux(
    *,
    read_text: Callable[[str], str] = _read_text,
    list_paths: Callable[[str], list[str]] = glob.glob,
    platform_version: str | None = None,
    observed_at_utc: str | None = None,
) -> list[CapabilityEvidence]:
    """Collect Linux evidence from procfs/sysfs using read-only file access."""
    observed = _timestamp(observed_at_utc)
    version = platform_version if platform_version is not None else platform.release()
    result: list[CapabilityEvidence] = []

    try:
        memory = _linux_meminfo(read_text("/proc/meminfo"))
        total = memory["MemTotal"]
        available = memory.get("MemAvailable")
        if total <= 0 or available is None or not 0 <= available <= total:
            raise ValueError("physical memory counters are incomplete or invalid")
        result.append(_evidence(
            "physical_ram_monitor", AVAILABLE, "/proc/meminfo", observed, "Linux", version, _HIGH,
            {"total_bytes": total, "available_bytes": available, "used_bytes": total - available},
        ))
    except (OSError, KeyError, ValueError):
        result.append(_evidence(
            "physical_ram_monitor", UNKNOWN, "/proc/meminfo", observed, "Linux", version, _LOW,
        ))

    try:
        zram_paths = sorted(list_paths("/sys/block/zram*/disksize"))
        devices = []
        for path in zram_paths:
            raw = read_text(path).strip()
            size = int(raw, 10)
            if size < 0:
                raise ValueError("negative ZRAM disk size")
            if size:
                devices.append({"device": str(Path(path).parent.name), "disk_size_bytes": size})
        # Expose aggregate capability evidence only. Device identifiers are host
        # inventory details and are not needed by the VRAM compatibility planner.
        result.append(_evidence(
            "linux_zram", AVAILABLE if devices else UNAVAILABLE,
            "/sys/block/zram*/disksize", observed, "Linux", version, _HIGH,
            {
                "device_count": len(devices),
                "total_disk_size_bytes": sum(item["disk_size_bytes"] for item in devices),
            },
        ))
    except (OSError, ValueError):
        result.append(_evidence(
            "linux_zram", UNKNOWN, "/sys/block/zram*/disksize", observed, "Linux", version, _LOW,
        ))

    try:
        swaps = _parse_swaps(read_text("/proc/swaps"))
        zram_swaps = [
            entry for entry in swaps
            if Path(entry["filename"]).name.startswith("zram")
        ]
        disk_backed_swaps = [
            entry for entry in swaps
            if not Path(entry["filename"]).name.startswith("zram")
        ]
        result.append(_evidence(
            "linux_ssd_swap", UNKNOWN if disk_backed_swaps else UNAVAILABLE,
            "/proc/swaps (ZRAM-backed entries excluded; SSD backing not verified)",
            observed, "Linux", version, _LOW if disk_backed_swaps else _HIGH,
            {
                # Never return /proc/swaps filenames or device names: they may
                # disclose usernames, mount layout or encrypted-volume labels.
                "entry_count": len(disk_backed_swaps),
                "total_size_bytes": sum(item["size_bytes"] for item in disk_backed_swaps),
                "total_used_bytes": sum(item["used_bytes"] for item in disk_backed_swaps),
                "zram_swap_entries_excluded": len(zram_swaps),
                "backing_medium": "not-verified",
            },
        ))
    except (OSError, ValueError):
        result.append(_evidence(
            "linux_ssd_swap", UNKNOWN, "/proc/swaps", observed, "Linux", version, _LOW,
        ))

    try:
        pressure = _parse_pressure(read_text("/proc/pressure/memory"))
        result.append(_evidence(
            "memory_pressure_analysis", AVAILABLE, "/proc/pressure/memory",
            observed, "Linux", version, _HIGH, pressure,
        ))
    except (OSError, ValueError):
        result.append(_evidence(
            "memory_pressure_analysis", UNKNOWN, "/proc/pressure/memory",
            observed, "Linux", version, _LOW,
        ))

    # SSD health requires device-specific health data and often elevated access.
    # Do not invoke smartctl, shell commands or privileged ioctls from this adapter.
    result.append(_evidence(
        "ssd_health_monitoring", UNKNOWN, "not-probed: privileged/device-specific boundary",
        observed, "Linux", version, _LOW,
    ))
    return result


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _windows_memory_status() -> dict[str, int]:
    """Read MEMORYSTATUSEX through Kernel32; no process or shell is started."""
    if platform.system() != "Windows":
        raise OSError("Windows memory API is unavailable on this platform")
    status = _MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(_MEMORYSTATUSEX)]
    kernel32.GlobalMemoryStatusEx.restype = ctypes.c_int
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError(ctypes.get_last_error(), "GlobalMemoryStatusEx failed")
    return {
        "total_physical_bytes": int(status.ullTotalPhys),
        "available_physical_bytes": int(status.ullAvailPhys),
        "total_pagefile_commit_bytes": int(status.ullTotalPageFile),
        "available_pagefile_commit_bytes": int(status.ullAvailPageFile),
    }


def discover_windows(
    *,
    memory_status: Callable[[], dict[str, int]] = _windows_memory_status,
    platform_version: str | None = None,
    observed_at_utc: str | None = None,
) -> list[CapabilityEvidence]:
    """Collect Windows memory evidence from GlobalMemoryStatusEx."""
    observed = _timestamp(observed_at_utc)
    version = platform_version if platform_version is not None else platform.version()
    try:
        status = memory_status()
        total = status["total_physical_bytes"]
        available = status["available_physical_bytes"]
        commit_limit = status["total_pagefile_commit_bytes"]
        commit_available = status["available_pagefile_commit_bytes"]
        if total <= 0 or not 0 <= available <= total or commit_limit < total or not 0 <= commit_available <= commit_limit:
            raise ValueError("Windows memory counters are incomplete or invalid")
        physical = _evidence(
            "physical_ram_monitor", AVAILABLE, "Kernel32!GlobalMemoryStatusEx",
            observed, "Windows", version, _HIGH,
            {"total_bytes": total, "available_bytes": available, "used_bytes": total - available},
        )
        estimated_pagefile = commit_limit - total
        pagefile = _evidence(
            "windows_pagefile", AVAILABLE if estimated_pagefile > 0 else UNAVAILABLE,
            "Kernel32!GlobalMemoryStatusEx (commit-limit estimate)",
            observed, "Windows", version, _MEDIUM,
            {
                "estimated_capacity_bytes": estimated_pagefile,
                "commit_limit_bytes": commit_limit,
                "available_commit_bytes": commit_available,
            },
        )
    except (OSError, KeyError, TypeError, ValueError):
        physical = _evidence(
            "physical_ram_monitor", UNKNOWN, "Kernel32!GlobalMemoryStatusEx",
            observed, "Windows", version, _LOW,
        )
        pagefile = _evidence(
            "windows_pagefile", UNKNOWN, "Kernel32!GlobalMemoryStatusEx (commit-limit estimate)",
            observed, "Windows", version, _LOW,
        )
    return [
        physical,
        pagefile,
        _evidence("linux_zram", UNAVAILABLE, "platform-not-applicable", observed, "Windows", version, _HIGH),
        _evidence("linux_ssd_swap", UNAVAILABLE, "platform-not-applicable", observed, "Windows", version, _HIGH),
        _evidence("memory_pressure_analysis", UNKNOWN, "not-probed: no approved Windows pressure source", observed, "Windows", version, _LOW),
        _evidence("ssd_health_monitoring", UNKNOWN, "not-probed: privileged/device-specific boundary", observed, "Windows", version, _LOW),
    ]
