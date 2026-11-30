"""Adversarial acceptance for the protected Runner/Gateway transaction journal."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools import protected_bootstrap_transaction as tx


def private_temp_directory():
    temp = tempfile.TemporaryDirectory()
    directory = Path(temp.name)
    if os.name != "nt":
        directory.chmod(0o700)
    else:
        domain = os.getenv("USERDOMAIN", "")
        username = os.getenv("USERNAME") or os.getenv("USER")
        identity = f"{domain}\\{username}" if domain else username
        result = subprocess.run(
            [
                "icacls.exe", str(directory), "/inheritance:r", "/grant:r",
                f"{identity}:(OI)(CI)(F)", "*S-1-5-18:(OI)(CI)(F)",
                "*S-1-5-32-544:(OI)(CI)(F)",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode:
            temp.cleanup()
            raise RuntimeError("Could not prepare isolated protected transaction test directory")
    return temp, directory


class ProtectedBootstrapTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp, self.directory = private_temp_directory()

    def tearDown(self):
        self.temp.cleanup()

    def write_pair(self, tokens=b'{"worker-a":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}',
                   settings=b'{"allowed_repositories":["owner/app"]}'):
        tx._atomic_write(self.directory / tx.FILES[0], tokens, tx.MAX_RUNNER_BYTES, tx.FILES[0])
        tx._atomic_write(self.directory / tx.FILES[1], settings, tx.MAX_SETTINGS_BYTES, tx.FILES[1])

    def prepare_interrupted_journal(self, state="COMMITTING", replace_first=False):
        originals = {
            tx.FILES[0]: tx._safe_read(self.directory / tx.FILES[0], tx.MAX_RUNNER_BYTES, tx.FILES[0]),
            tx.FILES[1]: tx._safe_read(self.directory / tx.FILES[1], tx.MAX_SETTINGS_BYTES, tx.FILES[1]),
        }
        desired = {
            tx.FILES[0]: b'{"worker-a":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}',
            tx.FILES[1]: b'{"allowed_repositories":["owner/new-app"]}',
        }
        journal = {
            "version": 1,
            "transaction_id": "test-transaction",
            "state": state,
            "files": {
                name: {
                    "original": tx._snapshot(originals[name]),
                    "desired": tx._snapshot(desired[name]),
                }
                for name in tx.FILES
            },
        }
        with tx.protected_state_lock(self.directory) as locked:
            tx._save_journal(locked, journal)
            if replace_first:
                tx._atomic_write(
                    locked / tx.FILES[0], desired[tx.FILES[0]],
                    tx.MAX_RUNNER_BYTES, tx.FILES[0],
                )
        return originals, desired, journal

    def test_normal_commit_updates_both_files_and_removes_journal(self):
        tx.commit_protected_state(
            self.directory,
            {"worker-a": "a" * 40},
            {"allowed_repositories": ["owner/app"]},
        )
        state = tx.read_protected_state(self.directory)
        self.assertEqual(state["runner_tokens"], {"worker-a": "a" * 40})
        self.assertEqual(state["gateway_settings"], {"allowed_repositories": ["owner/app"]})
        self.assertFalse((self.directory / tx.JOURNAL).exists())

    def test_missing_settings_remains_absent_in_same_transaction(self):
        tx.commit_protected_state(self.directory, {"worker-a": "a" * 40}, None)
        state = tx.read_protected_state(self.directory)
        self.assertEqual(state["runner_tokens"], {"worker-a": "a" * 40})
        self.assertIsNone(state["gateway_settings"])
        self.assertFalse((self.directory / tx.FILES[1]).exists())

    def test_committing_state_rolls_back_both_files_after_partial_publish(self):
        self.write_pair()
        originals, _, _ = self.prepare_interrupted_journal(replace_first=True)
        recovered = tx.read_protected_state(self.directory)
        self.assertEqual(recovered["runner_tokens"], json.loads(originals[tx.FILES[0]]))
        self.assertEqual(recovered["gateway_settings"], json.loads(originals[tx.FILES[1]]))
        self.assertFalse((self.directory / tx.JOURNAL).exists())

    def test_prepared_state_is_recovered_idempotently(self):
        self.write_pair()
        originals, _, _ = self.prepare_interrupted_journal(state="PREPARED")
        self.assertTrue(tx.recover_pending_transaction(self.directory))
        self.assertFalse(tx.recover_pending_transaction(self.directory))
        self.assertEqual(
            (self.directory / tx.FILES[0]).read_bytes(),
            originals[tx.FILES[0]],
        )
        self.assertEqual(
            (self.directory / tx.FILES[1]).read_bytes(),
            originals[tx.FILES[1]],
        )

    def test_committed_state_is_verified_then_finalized(self):
        self.write_pair()
        _, desired, journal = self.prepare_interrupted_journal(state="COMMITTING")
        for name in tx.FILES:
            maximum = tx.MAX_RUNNER_BYTES if name == tx.FILES[0] else tx.MAX_SETTINGS_BYTES
            tx._atomic_write(self.directory / name, desired[name], maximum, name)
        journal["state"] = "COMMITTED"
        with tx.protected_state_lock(self.directory) as locked:
            tx._save_journal(locked, journal)
        state = tx.read_protected_state(self.directory)
        self.assertEqual(state["runner_tokens"], json.loads(desired[tx.FILES[0]]))
        self.assertEqual(state["gateway_settings"], json.loads(desired[tx.FILES[1]]))
        self.assertFalse((self.directory / tx.JOURNAL).exists())

    def test_committed_digest_mismatch_fails_closed_and_retains_recovery_journal(self):
        self.write_pair()
        _, desired, journal = self.prepare_interrupted_journal(state="COMMITTING")
        for name in tx.FILES:
            maximum = tx.MAX_RUNNER_BYTES if name == tx.FILES[0] else tx.MAX_SETTINGS_BYTES
            tx._atomic_write(self.directory / name, desired[name], maximum, name)
        journal["state"] = "COMMITTED"
        with tx.protected_state_lock(self.directory) as locked:
            tx._save_journal(locked, journal)
            tx._atomic_write(locked / tx.FILES[0], b'{"tampered":true}', tx.MAX_RUNNER_BYTES, tx.FILES[0])
        with self.assertRaisesRegex(tx.TransactionError, "digest"):
            tx.read_protected_state(self.directory)
        retained = json.loads((self.directory / tx.JOURNAL).read_text(encoding="utf-8"))
        self.assertEqual(retained["state"], "RECOVERY_REQUIRED")

    def test_corrupt_journal_fails_closed_without_mutating_files(self):
        self.write_pair()
        before = [(self.directory / name).read_bytes() for name in tx.FILES]
        (self.directory / tx.JOURNAL).write_text("{broken", encoding="utf-8")
        if os.name != "nt":
            (self.directory / tx.JOURNAL).chmod(0o600)
        with self.assertRaisesRegex(tx.TransactionError, "corrupt"):
            tx.read_protected_state(self.directory)
        self.assertEqual([(self.directory / name).read_bytes() for name in tx.FILES], before)

    def test_duplicate_json_keys_in_protected_state_are_rejected(self):
        duplicate_tokens = (
            '{"worker-a":"' + ("a" * 40) + '","worker-a":"' + ("b" * 40) + '"}'
        )
        token_path = self.directory / tx.FILES[0]
        token_path.write_text(duplicate_tokens, encoding="utf-8")
        if os.name != "nt":
            token_path.chmod(0o600)
        with self.assertRaisesRegex(tx.TransactionError, "invalid"):
            tx.read_protected_state(self.directory)

    def test_duplicate_journal_keys_are_rejected(self):
        journal_path = self.directory / tx.JOURNAL
        journal_path.write_text(
            '{"version":1,"state":"PREPARED","state":"COMMITTED","transaction_id":"duplicate","files":{}}',
            encoding="utf-8",
        )
        if os.name != "nt":
            journal_path.chmod(0o600)
        with self.assertRaisesRegex(tx.TransactionError, "corrupt"):
            tx.read_protected_state(self.directory)

    def test_invalid_base64_snapshot_fails_closed(self):
        self.write_pair()
        _, _, journal = self.prepare_interrupted_journal()
        journal["files"][tx.FILES[0]]["original"]["data_b64"] = "%%%not-base64%%%"
        with tx.protected_state_lock(self.directory) as locked:
            tx._save_journal(locked, journal)
        with self.assertRaisesRegex(tx.TransactionError, "invalid.*backup data"):
            tx.read_protected_state(self.directory)

    def test_oversized_journal_fails_closed_before_parsing(self):
        journal_path = self.directory / tx.JOURNAL
        journal_path.write_bytes(b" " * (tx.MAX_JOURNAL_BYTES + 1))
        if os.name != "nt":
            journal_path.chmod(0o600)
        with self.assertRaisesRegex(tx.TransactionError, "size limit"):
            tx.read_protected_state(self.directory)

    def test_recovery_required_journal_is_preserved_for_manual_recovery(self):
        self.write_pair()
        _, _, journal = self.prepare_interrupted_journal(state="RECOVERY_REQUIRED")
        before = [(self.directory / name).read_bytes() for name in tx.FILES]
        with self.assertRaisesRegex(tx.TransactionError, "manual recovery"):
            tx.read_protected_state(self.directory)
        retained = json.loads((self.directory / tx.JOURNAL).read_text(encoding="utf-8"))
        self.assertEqual(retained["state"], "RECOVERY_REQUIRED")
        self.assertEqual([(self.directory / name).read_bytes() for name in tx.FILES], before)

    def test_backup_digest_mismatch_fails_closed(self):
        self.write_pair()
        _, _, journal = self.prepare_interrupted_journal()
        journal["files"][tx.FILES[0]]["original"]["sha256"] = "0" * 64
        with tx.protected_state_lock(self.directory) as locked:
            tx._save_journal(locked, journal)
        with self.assertRaisesRegex(tx.TransactionError, "digest mismatch"):
            tx.read_protected_state(self.directory)

    def test_directory_symlink_is_rejected(self):
        link = self.directory.with_name(self.directory.name + "-link")
        try:
            link.symlink_to(self.directory, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlink creation is unavailable on this host")
        try:
            with self.assertRaisesRegex(tx.TransactionError, "regular directory"):
                tx.read_protected_state(link)
        finally:
            link.unlink(missing_ok=True)

    def test_injected_failure_after_first_replace_rolls_back_both_files(self):
        self.write_pair()
        original_tokens = (self.directory / tx.FILES[0]).read_bytes()
        original_settings = (self.directory / tx.FILES[1]).read_bytes()
        real_write = tx._atomic_write
        injected = {"fired": False}

        def fail_once_after_runner_publish(path, data, maximum, label):
            result = real_write(path, data, maximum, label)
            if label == tx.FILES[0] and not injected["fired"]:
                injected["fired"] = True
                raise OSError("injected crash immediately after first destination publish")
            return result

        from unittest.mock import patch
        with patch.object(tx, "_atomic_write", side_effect=fail_once_after_runner_publish):
            with self.assertRaisesRegex(tx.TransactionError, "original state was restored"):
                tx.commit_protected_state(
                    self.directory,
                    {"worker-a": "b" * 40},
                    {"allowed_repositories": ["owner/new-app"]},
                )

        self.assertTrue(injected["fired"])
        self.assertEqual((self.directory / tx.FILES[0]).read_bytes(), original_tokens)
        self.assertEqual((self.directory / tx.FILES[1]).read_bytes(), original_settings)
        self.assertFalse((self.directory / tx.JOURNAL).exists())

    def test_invalid_state_types_are_rejected_before_journaling(self):
        with self.assertRaises(tx.TransactionError):
            tx.commit_protected_state(self.directory, ["not", "a", "map"], None)
        with self.assertRaises(tx.TransactionError):
            tx.commit_protected_state(self.directory, {"worker": "x"}, ["not", "an", "object"])
        self.assertFalse((self.directory / tx.JOURNAL).exists())


if __name__ == "__main__":
    unittest.main()
