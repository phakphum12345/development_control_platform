from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.audit_metadata import (
    read_audit_metadata,
    validate_audit_metadata,
    write_audit_metadata,
)


CHECKOUT = "a" * 40
PR_HEAD = "b" * 40
PR_BASE = "c" * 40


class AuditMetadataTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "evidence" / "dcp-audit-metadata.json"

    def test_push_metadata_round_trips_as_valid_json_with_real_newline(self):
        metadata = {
            "event": "push",
            "checkout_sha": CHECKOUT,
            "pr_head_sha": "",
            "pr_base_sha": "",
        }

        write_audit_metadata(self.path, metadata)
        raw = self.path.read_bytes()
        loaded = json.loads(raw)

        self.assertTrue(raw.endswith(b"\n"))
        self.assertFalse(raw.endswith(b"\\n"))
        self.assertEqual(loaded, metadata)
        self.assertEqual(
            read_audit_metadata(
                self.path,
                expected_event="push",
                expected_checkout_sha=CHECKOUT,
                expected_pr_head_sha="",
                expected_pr_base_sha="",
            ),
            metadata,
        )

    def test_pull_request_metadata_requires_both_exact_pr_shas(self):
        metadata = {
            "event": "pull_request",
            "checkout_sha": CHECKOUT,
            "pr_head_sha": PR_HEAD,
            "pr_base_sha": PR_BASE,
        }
        write_audit_metadata(self.path, metadata)
        self.assertEqual(
            read_audit_metadata(
                self.path,
                expected_event="pull_request",
                expected_checkout_sha=CHECKOUT,
                expected_pr_head_sha=PR_HEAD,
                expected_pr_base_sha=PR_BASE,
            ),
            metadata,
        )

    def test_reader_rejects_literal_backslash_n_suffix(self):
        metadata = {
            "event": "push",
            "checkout_sha": CHECKOUT,
            "pr_head_sha": "",
            "pr_base_sha": "",
        }
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(metadata) + "\\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not valid UTF-8 JSON"):
            read_audit_metadata(self.path)

    def test_reader_rejects_checkout_sha_mismatch(self):
        metadata = {
            "event": "push",
            "checkout_sha": CHECKOUT,
            "pr_head_sha": "",
            "pr_base_sha": "",
        }
        write_audit_metadata(self.path, metadata)
        with self.assertRaisesRegex(ValueError, "checkout_sha"):
            read_audit_metadata(self.path, expected_checkout_sha="d" * 40)

    def test_validation_rejects_incomplete_pr_identity_and_unknown_fields(self):
        metadata = {
            "event": "pull_request",
            "checkout_sha": CHECKOUT,
            "pr_head_sha": PR_HEAD,
            "pr_base_sha": "",
        }
        with self.assertRaisesRegex(ValueError, "supplied together"):
            validate_audit_metadata(metadata)
        metadata["pr_base_sha"] = PR_BASE
        metadata["token"] = "must-not-be-present"
        with self.assertRaisesRegex(ValueError, "exactly the required fields"):
            validate_audit_metadata(metadata)
