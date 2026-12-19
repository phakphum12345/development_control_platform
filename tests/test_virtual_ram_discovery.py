"""Mocked tests for read-only VRAM capability discovery; no host probes are run."""
import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.virtual_ram.discovery import (
    AVAILABLE,
    UNAVAILABLE,
    UNKNOWN,
    CapabilityEvidence,
    discover_linux,
    discover_windows,
)


class VirtualRAMDiscoveryTests(unittest.TestCase):
    observed = "2026-12-11T00:00:00+00:00"

    def test_linux_discovery_reports_typed_memory_zram_swap_and_pressure_evidence(self):
        files = {
            "/proc/meminfo": "MemTotal: 16384000 kB\nMemAvailable: 8192000 kB\n",
            "/sys/block/zram0/disksize": "1073741824\n",
            "/proc/swaps": (
                "Filename Type Size Used Priority\n"
                "/dev/zram0 partition 1048576 1024 100\n"
                "/swapfile file 2097152 0 -2\n"
            ),
            "/proc/pressure/memory": (
                "some avg10=0.10 avg60=0.20 avg300=0.30 total=1000\n"
                "full avg10=0.01 avg60=0.02 avg300=0.03 total=100\n"
            ),
        }
        reads = []
        patterns = []

        def read_text(path):
            reads.append(path)
            return files[path]

        def list_paths(pattern):
            patterns.append(pattern)
            return ["/sys/block/zram0/disksize"]

        evidence = discover_linux(
            read_text=read_text,
            list_paths=list_paths,
            platform_version="6.8.0-test",
            observed_at_utc=self.observed,
        )
        by_id = {item.capability_id: item for item in evidence}
        self.assertEqual(by_id["physical_ram_monitor"].availability, AVAILABLE)
        self.assertEqual(by_id["physical_ram_monitor"].value["total_bytes"], 16384000 * 1024)
        self.assertEqual(by_id["linux_zram"].availability, AVAILABLE)
        self.assertEqual(by_id["linux_zram"].value["device_count"], 1)
        self.assertNotIn("devices", by_id["linux_zram"].value)
        self.assertEqual(by_id["linux_ssd_swap"].availability, UNKNOWN)
        self.assertEqual(by_id["linux_ssd_swap"].value["entry_count"], 1)
        self.assertEqual(
            by_id["linux_ssd_swap"].value["total_size_bytes"], 2097152 * 1024
        )
        self.assertEqual(by_id["linux_ssd_swap"].value["total_used_bytes"], 0)
        self.assertNotIn("entries", by_id["linux_ssd_swap"].value)
        self.assertEqual(by_id["linux_ssd_swap"].value["zram_swap_entries_excluded"], 1)
        self.assertEqual(by_id["memory_pressure_analysis"].availability, AVAILABLE)
        self.assertEqual(by_id["ssd_health_monitoring"].availability, UNKNOWN)
        self.assertEqual(patterns, ["/sys/block/zram*/disksize"])
        self.assertCountEqual(reads, list(files))
        self.assertTrue(all(item.platform == "Linux" for item in evidence))
        self.assertTrue(all(item.platform_version == "6.8.0-test" for item in evidence))
        self.assertTrue(all(item.observed_at_utc == self.observed for item in evidence))

    def test_linux_evidence_does_not_disclose_swap_paths_or_device_names(self):
        private_swap = "/home/alice/private-project/cache.swap"
        encrypted_device = "/dev/mapper/tenant-a-root"
        files = {
            "/proc/meminfo": "MemTotal: 4096 kB\nMemAvailable: 1024 kB\n",
            "/sys/block/zram0/disksize": "1024\n",
            "/proc/swaps": (
                "Filename Type Size Used Priority\n"
                + private_swap + " file 2048 16 -2\n"
                + encrypted_device + " partition 4096 32 -3\n"
                + "/dev/zram0 partition 1024 8 100\n"
            ),
            "/proc/pressure/memory": "some avg10=0 avg60=0 avg300=0 total=0\n",
        }
        evidence = discover_linux(
            read_text=lambda path: files[path],
            list_paths=lambda _: ["/sys/block/zram0/disksize"],
            platform_version="test-kernel",
            observed_at_utc=self.observed,
        )
        public_payload = json.dumps(
            [item.__dict__ for item in evidence], sort_keys=True
        )
        self.assertNotIn(private_swap, public_payload)
        self.assertNotIn(encrypted_device, public_payload)
        self.assertNotIn("/dev/zram0", public_payload)
        by_id = {item.capability_id: item for item in evidence}
        self.assertEqual(by_id["linux_ssd_swap"].value["entry_count"], 2)
        self.assertEqual(
            by_id["linux_ssd_swap"].value["total_size_bytes"],
            (2048 + 4096) * 1024,
        )
        self.assertEqual(
            by_id["linux_ssd_swap"].value["total_used_bytes"],
            (16 + 32) * 1024,
        )
        self.assertEqual(by_id["linux_zram"].value["device_count"], 1)

    def test_discovery_does_not_invoke_process_or_filesystem_mutation_apis(self):
        linux_files = {
            "/proc/meminfo": "MemTotal: 4096 kB\nMemAvailable: 1024 kB\n",
            "/proc/swaps": "Filename Type Size Used Priority\n",
            "/proc/pressure/memory": "some avg10=0 avg60=0 avg300=0 total=0\n",
        }
        forbidden = AssertionError("discovery attempted a process or filesystem mutation")
        with (
            patch.object(subprocess, "Popen", side_effect=forbidden) as popen,
            patch.object(subprocess, "run", side_effect=forbidden) as run,
            patch.object(os, "system", side_effect=forbidden) as system,
            patch.object(Path, "write_text", side_effect=forbidden) as write_text,
            patch.object(Path, "write_bytes", side_effect=forbidden) as write_bytes,
            patch.object(Path, "mkdir", side_effect=forbidden) as mkdir,
            patch.object(Path, "unlink", side_effect=forbidden) as unlink,
            patch.object(Path, "replace", side_effect=forbidden) as replace,
        ):
            discover_linux(
                read_text=lambda path: linux_files[path],
                list_paths=lambda _: [],
                platform_version="test-kernel",
                observed_at_utc=self.observed,
            )
            discover_windows(
                memory_status=lambda: {
                    "total_physical_bytes": 4096,
                    "available_physical_bytes": 2048,
                    "total_pagefile_commit_bytes": 8192,
                    "available_pagefile_commit_bytes": 4096,
                },
                platform_version="test-windows",
                observed_at_utc=self.observed,
            )
        for mock in (popen, run, system, write_text, write_bytes, mkdir, unlink, replace):
            mock.assert_not_called()

    def test_linux_absence_is_unavailable_but_missing_evidence_is_unknown(self):
        files = {
            "/proc/meminfo": "MemTotal: 4096 kB\nMemAvailable: 1024 kB\n",
            "/proc/swaps": "Filename Type Size Used Priority\n",
        }

        def read_text(path):
            if path not in files:
                raise FileNotFoundError(path)
            return files[path]

        evidence = discover_linux(
            read_text=read_text,
            list_paths=lambda _: [],
            platform_version="test-kernel",
            observed_at_utc=self.observed,
        )
        by_id = {item.capability_id: item for item in evidence}
        self.assertEqual(by_id["physical_ram_monitor"].availability, AVAILABLE)
        self.assertEqual(by_id["linux_zram"].availability, UNAVAILABLE)
        self.assertEqual(by_id["linux_ssd_swap"].availability, UNAVAILABLE)
        self.assertEqual(by_id["memory_pressure_analysis"].availability, UNKNOWN)
        self.assertEqual(by_id["ssd_health_monitoring"].availability, UNKNOWN)

    def test_linux_malformed_or_non_finite_pressure_fails_closed(self):
        files = {
            "/proc/meminfo": "MemTotal: 4096 kB\nMemAvailable: 1024 kB\n",
            "/proc/swaps": "Filename Type Size Used Priority\n",
            "/proc/pressure/memory": "some avg10=nan avg60=0 avg300=0 total=0\n",
        }
        evidence = discover_linux(
            read_text=lambda path: files[path],
            list_paths=lambda _: [],
            platform_version="test-kernel",
            observed_at_utc=self.observed,
        )
        by_id = {item.capability_id: item for item in evidence}
        self.assertEqual(by_id["memory_pressure_analysis"].availability, UNKNOWN)

    def test_windows_discovery_uses_injected_status_and_labels_pagefile_as_estimate(self):
        calls = []
        def memory_status():
            calls.append("read-memory-status")
            return {
                "total_physical_bytes": 16 * 1024**3,
                "available_physical_bytes": 8 * 1024**3,
                "total_pagefile_commit_bytes": 24 * 1024**3,
                "available_pagefile_commit_bytes": 12 * 1024**3,
            }

        evidence = discover_windows(
            memory_status=memory_status,
            platform_version="Windows test build",
            observed_at_utc=self.observed,
        )
        by_id = {item.capability_id: item for item in evidence}
        self.assertEqual(calls, ["read-memory-status"])
        self.assertEqual(by_id["physical_ram_monitor"].availability, AVAILABLE)
        self.assertEqual(by_id["windows_pagefile"].availability, AVAILABLE)
        self.assertEqual(by_id["windows_pagefile"].confidence, "medium")
        self.assertEqual(by_id["windows_pagefile"].value["estimated_capacity_bytes"], 8 * 1024**3)
        self.assertEqual(by_id["linux_zram"].availability, UNAVAILABLE)
        self.assertEqual(by_id["linux_ssd_swap"].availability, UNAVAILABLE)
        self.assertEqual(by_id["memory_pressure_analysis"].availability, UNKNOWN)
        self.assertTrue(all(item.platform == "Windows" for item in evidence))

    def test_windows_missing_or_invalid_status_returns_unknown_not_guessed_support(self):
        for callback in (
            lambda: (_ for _ in ()).throw(OSError("not available")),
            lambda: {"total_physical_bytes": 1},
            lambda: {
                "total_physical_bytes": 100,
                "available_physical_bytes": 101,
                "total_pagefile_commit_bytes": 200,
                "available_pagefile_commit_bytes": 50,
            },
        ):
            evidence = discover_windows(
                memory_status=callback,
                platform_version="test",
                observed_at_utc=self.observed,
            )
            by_id = {item.capability_id: item for item in evidence}
            self.assertEqual(by_id["physical_ram_monitor"].availability, UNKNOWN)
            self.assertEqual(by_id["windows_pagefile"].availability, UNKNOWN)

    def test_evidence_rejects_invalid_state_and_mutable_identity_fields(self):
        with self.assertRaises(ValueError):
            CapabilityEvidence("physical_ram_monitor", "enabled", "source", self.observed,
                               "Linux", "test", "high", {})
        with self.assertRaises(ValueError):
            CapabilityEvidence("", UNKNOWN, "source", self.observed, "Linux", "test", "low", {})


if __name__ == "__main__":
    unittest.main()
