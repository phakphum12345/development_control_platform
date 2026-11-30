"""Adversarial acceptance for the protected Runner/Gateway transaction journal."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tools import protected_bootstrap_transaction as tx


def private_temp_directory():
    temp = tempfile.TemporaryDirectory()
    directory = Path(temp.name)
    if os.name != "nt":
        directory.chmod(0o700)
    else:
        try:
            tx.prepare_private_state_directory(
                directory, (*tx.FILES, tx.JOURNAL, tx.LOCK)
            )
        except Exception:
            temp.cleanup()
            raise
    return temp, directory


class ProtectedBootstrapTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp, self.directory = private_temp_directory()

    def tearDown(self):
        self.temp.cleanup()

    def write_pair(self, tokens=b'{"worker-a":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}',
                   settings=b'{"allowed_repositories":["owner/app"]}'):
        with tx.protected_state_lock(self.directory) as locked:
            tx._atomic_write(locked / tx.FILES[0], tokens, tx.MAX_RUNNER_BYTES, tx.FILES[0])
            tx._atomic_write(locked / tx.FILES[1], settings, tx.MAX_SETTINGS_BYTES, tx.FILES[1])

    def prepare_interrupted_journal(self, state="COMMITTING", replace_first=False):
        with tx.protected_state_lock(self.directory) as locked:
            originals = {
                tx.FILES[0]: tx._safe_read(locked / tx.FILES[0], tx.MAX_RUNNER_BYTES, tx.FILES[0]),
                tx.FILES[1]: tx._safe_read(locked / tx.FILES[1], tx.MAX_SETTINGS_BYTES, tx.FILES[1]),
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
        with tx.protected_state_lock(self.directory) as locked:
            for name in tx.FILES:
                maximum = tx.MAX_RUNNER_BYTES if name == tx.FILES[0] else tx.MAX_SETTINGS_BYTES
                tx._atomic_write(locked / name, desired[name], maximum, name)
            journal["state"] = "COMMITTED"
            tx._save_journal(locked, journal)
        state = tx.read_protected_state(self.directory)
        self.assertEqual(state["runner_tokens"], json.loads(desired[tx.FILES[0]]))
        self.assertEqual(state["gateway_settings"], json.loads(desired[tx.FILES[1]]))
        self.assertFalse((self.directory / tx.JOURNAL).exists())

    def test_committed_digest_mismatch_fails_closed_and_retains_recovery_journal(self):
        self.write_pair()
        _, desired, journal = self.prepare_interrupted_journal(state="COMMITTING")
        with tx.protected_state_lock(self.directory) as locked:
            for name in tx.FILES:
                maximum = tx.MAX_RUNNER_BYTES if name == tx.FILES[0] else tx.MAX_SETTINGS_BYTES
                tx._atomic_write(locked / name, desired[name], maximum, name)
            journal["state"] = "COMMITTED"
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

    def test_failure_persisting_committed_marker_rolls_back_original_pair(self):
        self.write_pair()
        original = [(self.directory / name).read_bytes() for name in tx.FILES]
        real_save = tx._save_journal

        def fail_committed(directory, journal):
            if journal["state"] == "COMMITTED":
                raise OSError("injected failure persisting COMMITTED marker")
            return real_save(directory, journal)

        from unittest.mock import patch
        with patch.object(tx, "_save_journal", side_effect=fail_committed):
            with self.assertRaisesRegex(tx.TransactionError, "original state was restored"):
                tx.commit_protected_state(
                    self.directory,
                    {"worker-a": "b" * 40},
                    {"allowed_repositories": ["owner/new-app"]},
                )
        self.assertEqual([(self.directory / name).read_bytes() for name in tx.FILES], original)
        self.assertFalse((self.directory / tx.JOURNAL).exists())

    def test_rollback_failure_retains_recovery_required_journal(self):
        self.write_pair()
        real_write = tx._atomic_write
        runner_writes = {"count": 0}

        def fail_publish_and_rollback(path, data, maximum, label):
            if label == tx.FILES[0]:
                runner_writes["count"] += 1
                if runner_writes["count"] == 1:
                    real_write(path, data, maximum, label)
                    raise OSError("injected failure after first destination publish")
                if runner_writes["count"] == 2:
                    raise OSError("injected rollback failure")
            return real_write(path, data, maximum, label)

        from unittest.mock import patch
        with patch.object(tx, "_atomic_write", side_effect=fail_publish_and_rollback):
            with self.assertRaisesRegex(tx.TransactionError, "rollback is incomplete"):
                tx.commit_protected_state(
                    self.directory,
                    {"worker-a": "b" * 40},
                    {"allowed_repositories": ["owner/new-app"]},
                )
        retained = json.loads((self.directory / tx.JOURNAL).read_text(encoding="utf-8"))
        self.assertEqual(retained["state"], "RECOVERY_REQUIRED")
        with self.assertRaisesRegex(tx.TransactionError, "manual recovery"):
            tx.read_protected_state(self.directory)
        self.assertTrue((self.directory / tx.JOURNAL).exists())

    def test_acl_inspection_failure_fails_closed(self):
        from unittest.mock import patch
        with patch.object(tx, "_assert_private_acl", side_effect=tx.TransactionError("ACL inspection unavailable")), \
             patch.object(tx.WindowsProtectedStateSession, "verify_private_acl",
                          side_effect=tx.TransactionError("ACL inspection unavailable")):
            with self.assertRaisesRegex(tx.TransactionError, "ACL inspection unavailable"):
                tx.read_protected_state(self.directory)
        self.assertFalse((self.directory / tx.JOURNAL).exists())

    def test_destination_symlink_is_rejected(self):
        target = self.directory / "outside-runner-tokens.json"
        target.write_text('{"worker-a":"' + ("a" * 40) + '"}', encoding="utf-8")
        if os.name != "nt":
            target.chmod(0o600)
        link = self.directory / tx.FILES[0]
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("File symlink creation is unavailable on this host")
        with self.assertRaisesRegex(tx.TransactionError, "symlink or reparse point"):
            tx.read_protected_state(self.directory)
        self.assertTrue(link.is_symlink())

    def test_interprocess_lock_blocks_reader_until_writer_releases(self):
        self.write_pair()
        child_code = (
            "from pathlib import Path\n"
            "import sys\n"
            "sys.path.insert(0, str(Path.cwd()))\n"
            "from tools.protected_bootstrap_transaction import protected_state_lock\n"
            "with protected_state_lock(Path(sys.argv[1])):\n"
            " print('LOCKED', flush=True)\n"
            " sys.stdin.readline()\n"
        )
        child = subprocess.Popen(
            [sys.executable, "-c", child_code, str(self.directory)],
            cwd=str(Path.cwd()),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        ready = threading.Event()
        ready_line = []

        def read_child_ready():
            ready_line.append(child.stdout.readline())
            ready.set()

        ready_thread = threading.Thread(target=read_child_ready, daemon=True)
        ready_thread.start()
        if not ready.wait(15):
            child.kill()
            child.wait(timeout=5)
            for stream in (child.stdin, child.stdout, child.stderr):
                if stream is not None:
                    stream.close()
            self.fail("Lock-holder subprocess did not acquire the transaction lock")
        reader = None
        try:
            self.assertEqual(ready_line, ["LOCKED\n"])
            reader_done = threading.Event()
            reader_started = threading.Event()
            reader_errors = []

            def read_state():
                reader_started.set()
                try:
                    tx.read_protected_state(self.directory)
                except Exception as exc:
                    reader_errors.append(exc)
                finally:
                    reader_done.set()

            reader = threading.Thread(target=read_state, daemon=True)
            reader.start()
            self.assertTrue(reader_started.wait(5), "Reader thread did not start")
            time.sleep(0.2)
            self.assertFalse(reader_done.is_set(), "Reader bypassed the held inter-process lock")
            child.stdin.write("release\n")
            child.stdin.flush()
            child.wait(timeout=15)
            reader.join(timeout=15)
            self.assertTrue(reader_done.is_set(), "Reader did not continue after lock release")
            self.assertEqual(reader_errors, [])
        finally:
            if child.poll() is None:
                child.stdin.write("release\n")
                child.stdin.flush()
                child.wait(timeout=15)
            if reader is not None and reader.is_alive():
                reader.join(timeout=15)
            for stream in (child.stdin, child.stdout, child.stderr):
                if stream is not None and not stream.closed:
                    stream.close()

    def test_concurrent_writers_leave_a_complete_consistent_pair(self):
        self.write_pair()
        writer_code = (
            "import sys\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, str(Path.cwd()))\n"
            "from tools.protected_bootstrap_transaction import commit_protected_state\n"
            "directory, worker, token, repository = sys.argv[1:]\n"
            "commit_protected_state(Path(directory), {worker: token}, "
            "{'allowed_repositories': [repository]})\n"
        )
        writers = [
            subprocess.Popen(
                [
                    sys.executable, "-c", writer_code, str(self.directory),
                    "worker-a", "a" * 40, "owner/a",
                ],
                cwd=str(Path.cwd()),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            ),
            subprocess.Popen(
                [
                    sys.executable, "-c", writer_code, str(self.directory),
                    "worker-b", "b" * 40, "owner/b",
                ],
                cwd=str(Path.cwd()),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            ),
        ]
        results = [writer.communicate(timeout=30) for writer in writers]
        for writer in writers:
            for stream in (writer.stdin, writer.stdout, writer.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        self.assertEqual([writer.returncode for writer in writers], [0, 0], results)
        state = tx.read_protected_state(self.directory)
        worker, token = next(iter(state["runner_tokens"].items()))
        repository = state["gateway_settings"]["allowed_repositories"][0]
        self.assertEqual(repository, "owner/" + worker[-1])
        self.assertEqual(token, worker[-1] * 40)
        self.assertFalse((self.directory / tx.JOURNAL).exists())

    def test_commit_cli_accepts_utf8_bom_payload_from_windows_powershell(self):
        payload = json.dumps({
            "runner_tokens": {"worker-a": "a" * 40},
            "gateway_settings": {"allowed_repositories": ["owner/app"]},
        }).encode("utf-8")
        result = subprocess.run(
            [
                sys.executable, "-c",
                "import runpy, sys; from pathlib import Path; "
                "sys.path.insert(0, str(Path.cwd())); "
                "sys.argv = ['tools.protected_bootstrap_transaction', *sys.argv[1:]]; "
                "runpy.run_module('tools.protected_bootstrap_transaction', run_name='__main__')",
                "commit-state", "--directory", str(self.directory),
            ],
            input=b"\xef\xbb\xbf" + payload,
            capture_output=True,
            cwd=str(Path.cwd()),
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", errors="replace"))
        state = tx.read_protected_state(self.directory)
        self.assertEqual(state["runner_tokens"], {"worker-a": "a" * 40})
        self.assertEqual(state["gateway_settings"], {"allowed_repositories": ["owner/app"]})

    def test_invalid_state_types_are_rejected_before_journaling(self):
        with self.assertRaises(tx.TransactionError):
            tx.commit_protected_state(self.directory, ["not", "a", "map"], None)
        with self.assertRaises(tx.TransactionError):
            tx.commit_protected_state(self.directory, {"worker": "x"}, ["not", "an", "object"])
        self.assertFalse((self.directory / tx.JOURNAL).exists())


class ProtectedWindowsAclPrincipalTests(unittest.TestCase):
    def test_local_administrator_alias_is_not_treated_as_current_user(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from tools.windows_protected_state import WindowsProtectedStateError

        current_user_sid = "S-1-5-21-111-222-333-1001"
        session = object.__new__(tx.WindowsProtectedStateSession)
        session.user_sid = current_user_sid
        session.api = SimpleNamespace(
            snapshot_dacl=Mock(),
            read_sddl=Mock(return_value=(
                "D:(A;;FA;;;SY)(A;;FA;;;BA)"
                f"(A;;FA;;;{current_user_sid})(A;;FA;;;LA)"
            )),
        )
        session._owner_sid = lambda entry: current_user_sid
        entry = SimpleNamespace(path="C:\\protected-state")

        with self.assertRaisesRegex(WindowsProtectedStateError, "unapproved principal LA"):
            session.verify_private_acl(entry)


    def test_local_administrator_alias_is_accepted_only_for_verified_local_rid_500(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from tools.windows_protected_state import WindowsProtectedStateError

        current_user_sid = "S-1-5-21-111-222-333-500"
        session = object.__new__(tx.WindowsProtectedStateSession)
        session.user_sid = current_user_sid
        session.api = SimpleNamespace(
            snapshot_dacl=Mock(),
            read_sddl=Mock(return_value="D:(A;;FA;;;LA)(A;;FA;;;SY)(A;;FA;;;BA)"),
        )
        session._owner_sid = lambda entry: current_user_sid
        session._current_user_is_local_administrator = lambda: True
        entry = SimpleNamespace(path="C:\\protected-state")

        session.verify_private_acl(entry)

    def test_local_administrator_sid_identity_requires_local_machine_domain(self):
        from tools.windows_protected_state import _is_local_administrator_identity

        local_admin_sid = "S-1-5-21-111-222-333-500"
        domain_admin_sid = "S-1-5-21-999-888-777-500"
        self.assertTrue(
            _is_local_administrator_identity(local_admin_sid, "DCP-HOST", "dcp-host")
        )
        self.assertFalse(
            _is_local_administrator_identity(domain_admin_sid, "EXAMPLE", "DCP-HOST")
        )
        self.assertFalse(
            _is_local_administrator_identity(
                "S-1-5-21-111-222-333-1001", "DCP-HOST", "DCP-HOST"
            )
        )


    def test_inherit_only_ace_cannot_satisfy_current_object_acl(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from tools.windows_protected_state import WindowsProtectedStateError

        current_user_sid = "S-1-5-21-111-222-333-1001"
        session = object.__new__(tx.WindowsProtectedStateSession)
        session.user_sid = current_user_sid
        session.api = SimpleNamespace(
            snapshot_dacl=Mock(),
            read_sddl=Mock(return_value=(
                "D:(A;;FA;;;SY)(A;;FA;;;BA)"
                f"(A;IO;FA;;;{current_user_sid})"
            )),
        )
        session._owner_sid = lambda entry: current_user_sid
        entry = SimpleNamespace(path="C:\\protected-state\\runner-tokens.json")

        with self.assertRaisesRegex(WindowsProtectedStateError, "inherit-only ACE"):
            session.verify_private_acl(entry)


if __name__ == "__main__":
    unittest.main()
