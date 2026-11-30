"""Static integration contract for the crash-recoverable WP-06 bootstrap."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRANSACTION = (ROOT / "tools" / "protected_bootstrap_transaction.py").read_text(encoding="utf-8")
BOOTSTRAP = (ROOT / "Setup-DCP-Local-Runner.ps1").read_text(encoding="utf-8-sig")
LOCAL_LAUNCHER = (ROOT / "Start-DCP-Local-Runner.ps1").read_text(encoding="utf-8-sig")
GATEWAY_LAUNCHER = (ROOT / "Start-DCP-Gateway-Runner.ps1").read_text(encoding="utf-8-sig")
AUTH_PROXY = (ROOT / "tools" / "local_auth_proxy.py").read_text(encoding="utf-8")
BOOTSTRAP_TEST = (ROOT / "tests" / "test_local_runner_bootstrap.ps1").read_text(encoding="utf-8-sig")


class ProtectedRunnerBootstrapTransactionContractTests(unittest.TestCase):
    def test_journal_has_explicit_durable_states_and_digest_bound_snapshots(self):
        for state in ("PREPARED", "COMMITTING", "COMMITTED", "RECOVERY_REQUIRED"):
            self.assertIn(state, TRANSACTION)
        self.assertIn("hashlib.sha256", TRANSACTION)
        self.assertIn('"original": _snapshot(original)', TRANSACTION)
        self.assertIn('"desired": _snapshot(desired[name])', TRANSACTION)

    def test_journal_is_written_before_targets_and_commit_marker_after_both(self):
        commit = TRANSACTION[TRANSACTION.index("def commit_protected_state"):]
        prepared = commit.index('journal = {')
        prepare = commit.index('_save_journal(locked, journal)', prepared)
        committing = commit.index('journal["state"] = "COMMITTING"', prepare)
        committing_durable = commit.index('_save_journal(locked, journal)', committing)
        publish = commit.index('_atomic_write(locked / name, desired[name]', committing_durable)
        verify = commit.index('_verify_desired(locked, journal)', publish)
        committed = commit.index('journal["state"] = "COMMITTED"', verify)
        committed_durable = commit.index('_save_journal(locked, journal)', committed)
        cleanup = commit.index('_journal_path(locked).unlink', committed_durable)
        self.assertLess(prepared, prepare)
        self.assertLess(prepare, committing)
        self.assertLess(committing, committing_durable)
        self.assertLess(committing_durable, publish)
        self.assertLess(publish, verify)
        self.assertLess(verify, committed)
        self.assertLess(committed, committed_durable)
        self.assertLess(committed_durable, cleanup)

    def test_same_process_lock_covers_recovery_and_pair_reads(self):
        read_state = TRANSACTION[TRANSACTION.index("def read_protected_state"):TRANSACTION.index("def commit_protected_state")]
        self.assertIn("with protected_state_lock(directory)", read_state)
        self.assertIn("_recover_locked(locked)", read_state)
        self.assertIn("FILES[0]", read_state)
        self.assertIn("FILES[1]", read_state)

    def test_windows_writer_uses_transaction_commit_cli_not_individual_file_publish(self):
        self.assertIn("commit-state --directory $dataDir", BOOTSTRAP)
        self.assertNotIn("Write-ProtectedJsonFile", BOOTSTRAP)
        self.assertNotIn("Move-Item -LiteralPath $temporary -Destination $Path -Force", BOOTSTRAP)

    def test_both_powershell_readers_use_the_locked_recovery_snapshot(self):
        for source in (LOCAL_LAUNCHER, GATEWAY_LAUNCHER):
            self.assertIn("read-state --directory $dataDir", source)
            self.assertNotIn("Get-Content -LiteralPath $credentialFile -Raw", source)
            self.assertNotIn("Get-Content -LiteralPath $settingsFile -Raw", source)

    def test_windows_bootstrap_acceptance_uses_transaction_reader(self):
        self.assertIn("read-state --directory $Directory", BOOTSTRAP_TEST)
        self.assertNotIn("Get-Content -LiteralPath $credentialFile -Raw", BOOTSTRAP_TEST)
        self.assertNotIn("Get-Content -LiteralPath $settingsFile -Raw", BOOTSTRAP_TEST)

    def test_auth_proxy_gateway_environment_reads_both_values_once(self):
        start = AUTH_PROXY.index("def gateway_child_environment")
        end = AUTH_PROXY.index("def password_record", start)
        gateway_env = AUTH_PROXY[start:end]
        self.assertEqual(gateway_env.count("read_protected_state("), 1)
        self.assertIn("_validate_runner_token_map", gateway_env)
        self.assertIn("_validate_gateway_settings", gateway_env)

    def test_transaction_preserves_recovery_evidence_on_rollback_failure(self):
        self.assertIn('journal["state"] = "RECOVERY_REQUIRED"', TRANSACTION)
        self.assertIn("preserve the journal and backups", TRANSACTION)

    def test_reader_rejects_reparse_points_and_broad_file_acls(self):
        self.assertIn("def _is_reparse", TRANSACTION)
        self.assertIn("def _assert_private_acl", TRANSACTION)
        self.assertIn("_assert_private_acl(path, label)", TRANSACTION)
        self.assertIn("O_NOFOLLOW", TRANSACTION)

    def test_docs_distinguish_logical_atomicity_from_unproven_handle_relative_races(self):
        contract = (ROOT / "docs" / "WP06-PROTECTED-BOOTSTRAP-TRANSACTION.md").read_text(encoding="utf-8")
        self.assertIn("crash-atomic", contract)
        self.assertIn("RECOVERY_REQUIRED", contract)
        self.assertIn("handle-relative", contract)

    def test_docs_separate_pair_consistency_process_recovery_and_filesystem_durability(self):
        contract = (ROOT / "docs" / "WP06-PROTECTED-BOOTSTRAP-TRANSACTION.md").read_text(encoding="utf-8")
        for statement in (
            "Logical pair consistency",
            "Process-crash recovery",
            "Filesystem crash durability",
            "does **not** claim to be fully crash-atomic",
            "directory fsync is not currently guaranteed",
            "direct reads or writes",
            "power-loss durability",
        ):
            with self.subTest(statement=statement):
                self.assertIn(statement, contract)

    def test_docs_define_fail_closed_manual_recovery_without_direct_editing(self):
        contract = (ROOT / "docs" / "WP06-PROTECTED-BOOTSTRAP-TRANSACTION.md").read_text(encoding="utf-8")
        self.assertIn("Operational recovery procedure for RECOVERY_REQUIRED", contract)
        self.assertIn("does not provide an in-place manual-repair command", contract)
        self.assertIn("Do not delete the journal", contract)
        self.assertIn("separately reviewed recovery change/tool", contract)


if __name__ == "__main__":
    unittest.main()
