"""Deterministic and side-effect-free tests for the VRAM preview engine."""
import copy
import unittest
from tools.virtual_ram.discovery import AVAILABLE, UNKNOWN, UNAVAILABLE, CapabilityEvidence
from tools.virtual_ram.preview import VirtualRAMPreviewError, build_preview, canonical_preview_json

NOW = "2026-12-11T08:00:00Z"
CONFIG = {
    "schema_version": 1, "config_id": "123e4567-e89b-42d3-a456-426614174000",
    "revision": 3, "preset": "custom", "deployment_surfaces": ["dcp_control_panel"],
    "interfaces": ["graphical_ui"], "modes": ["manual"],
    "capabilities": ["physical_ram_monitor", "linux_zram"],
    "governance": {"preview_before_apply": True, "backup_configuration": True,
                   "rollback": True, "audit_log_view": True, "permission_management_ui": True},
}


def ev(capability_id, availability=AVAILABLE, observed=NOW):
    return CapabilityEvidence(capability_id, availability, "mock://read-only-fixture",
                              observed, "Linux", "test-kernel",
                              "low" if availability == UNKNOWN else "high", {"fixture": "test"})


class VirtualRAMPreviewTests(unittest.TestCase):
    def pair(self):
        return [ev("physical_ram_monitor"), ev("linux_zram")]

    def test_identical_inputs_are_byte_stable_and_side_effect_free(self):
        first = build_preview(CONFIG, self.pair(), current_revision=3, evaluated_at_utc=NOW)
        second = build_preview(CONFIG, self.pair(), current_revision=3, evaluated_at_utc=NOW)
        self.assertEqual(canonical_preview_json(first), canonical_preview_json(second))
        self.assertEqual(first["preview_id"], second["preview_id"])
        self.assertEqual(first["apply_actions"], [])
        self.assertEqual(first["side_effects"], "none")

    def test_evidence_order_does_not_change_preview(self):
        left = build_preview(CONFIG, self.pair(), current_revision=3, evaluated_at_utc=NOW)
        right = build_preview(CONFIG, list(reversed(self.pair())), current_revision=3, evaluated_at_utc=NOW)
        self.assertEqual(left["preview_id"], right["preview_id"])

    def test_stale_config_revision_blocks_preview(self):
        result = build_preview(CONFIG, self.pair(), current_revision=4, evaluated_at_utc=NOW)
        self.assertIn("stale_config_revision", {item["code"] for item in result["blockers"]})

    def test_missing_unknown_unavailable_stale_and_future_evidence_fail_closed(self):
        cases = [
            ([ev("physical_ram_monitor")], "capability_evidence_missing"),
            ([ev("physical_ram_monitor"), ev("linux_zram", UNKNOWN)], "capability_unknown"),
            ([ev("physical_ram_monitor"), ev("linux_zram", UNAVAILABLE)], "capability_unavailable"),
            ([ev("physical_ram_monitor"), ev("linux_zram", observed="2026-12-11T07:00:00Z")], "stale_capability_evidence"),
            ([ev("physical_ram_monitor"), ev("linux_zram", observed="2026-12-11T09:00:00Z")], "future_capability_evidence"),
        ]
        for values, expected in cases:
            with self.subTest(expected=expected):
                result = build_preview(CONFIG, values, current_revision=3, evaluated_at_utc=NOW)
                self.assertIn(expected, {item["code"] for item in result["blockers"]})

    def test_available_is_detected_only_not_compatible_or_active(self):
        result = build_preview(CONFIG, self.pair(), current_revision=3, evaluated_at_utc=NOW)
        self.assertEqual({item["state"] for item in result["capabilities"]}, {"detected_only"})
        self.assertIn("detection_is_not_compatibility_or_activation", {item["code"] for item in result["warnings"]})

    def test_automatic_scheduled_and_adaptive_modes_remain_inert(self):
        config = copy.deepcopy(CONFIG)
        config["modes"] = ["manual", "automatic", "scheduled", "adaptive"]
        result = build_preview(config, self.pair(), current_revision=3, evaluated_at_utc=NOW)
        self.assertIn("selected_modes_remain_inert", {item["code"] for item in result["warnings"]})
        self.assertEqual(result["apply_actions"], [])
        self.assertEqual(result["required_approvals"], [])

    def test_untyped_and_duplicate_evidence_are_rejected(self):
        with self.assertRaises(VirtualRAMPreviewError):
            build_preview(CONFIG, [{"capability_id": "linux_zram", "availability": AVAILABLE}],
                          current_revision=3, evaluated_at_utc=NOW)
        with self.assertRaises(VirtualRAMPreviewError):
            build_preview(CONFIG, [ev("linux_zram"), ev("linux_zram")],
                          current_revision=3, evaluated_at_utc=NOW)

    def test_caller_supplied_authority_fields_are_rejected(self):
        config = copy.deepcopy(CONFIG)
        config.update({"actor": "owner", "tenant_id": "untrusted", "permissions": ["apply"]})
        with self.assertRaises(VirtualRAMPreviewError):
            build_preview(config, self.pair(), current_revision=3, evaluated_at_utc=NOW)

    def test_naive_timestamps_and_invalid_limits_are_rejected(self):
        with self.assertRaises(VirtualRAMPreviewError):
            build_preview(CONFIG, self.pair(), current_revision=3, evaluated_at_utc="2026-12-11T08:00:00")
        with self.assertRaises(VirtualRAMPreviewError):
            build_preview(CONFIG, [], current_revision=3, evaluated_at_utc=NOW, max_evidence_age_seconds=0)

    def test_input_values_are_not_mutated(self):
        config = copy.deepcopy(CONFIG)
        original = copy.deepcopy(config)
        values = self.pair()
        value_snapshots = [copy.deepcopy(item.value) for item in values]
        build_preview(config, values, current_revision=3, evaluated_at_utc=NOW)
        self.assertEqual(config, original)
        self.assertEqual([item.value for item in values], value_snapshots)


if __name__ == "__main__":
    unittest.main()
