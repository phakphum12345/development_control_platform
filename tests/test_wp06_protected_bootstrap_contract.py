"""Static security contract for the protected Windows Runner bootstrap."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = (ROOT / "Setup-DCP-Local-Runner.ps1").read_text(encoding="utf-8-sig")
CONTRACT = (ROOT / "docs" / "WP06-PROTECTED-BOOTSTRAP-TRANSACTION.md").read_text(
    encoding="utf-8"
)


class ProtectedRunnerBootstrapPublicationTests(unittest.TestCase):
    def test_existing_file_replace_uses_a_real_backup_path(self):
        self.assertIn("$backupPath = $Path + '.' + [Guid]::NewGuid().ToString('N') + '.bak'", BOOTSTRAP)
        self.assertIn("[IO.File]::Replace($temporary, $Path, $backupPath)", BOOTSTRAP)
        self.assertNotIn("[IO.File]::Replace($temporary, $Path, $null)", BOOTSTRAP)

    def test_create_only_path_does_not_overwrite_a_racing_destination(self):
        self.assertIn("[IO.File]::Move($temporary, $Path)", BOOTSTRAP)
        self.assertNotIn("Move-Item -LiteralPath $temporary -Destination $Path -Force", BOOTSTRAP)

    def test_existing_file_acl_is_checked_before_it_becomes_a_backup(self):
        acl_check = BOOTSTRAP.index("Assert-RestrictedFileAcl -Path $Path -Label")
        replace = BOOTSTRAP.index("[IO.File]::Replace($temporary, $Path, $backupPath)")
        self.assertLess(acl_check, replace)
        self.assertIn("$Label has a broad or unverifiable ACL.", BOOTSTRAP)

    def test_failed_post_publish_verification_attempts_restore(self):
        self.assertIn("[IO.File]::Replace($backupPath, $Path, $failedPath)", BOOTSTRAP)
        self.assertIn("Original backup retained at '$backupPath'", BOOTSTRAP)

    def test_temporary_acl_is_restricted_before_sensitive_bytes_are_written(self):
        create = BOOTSTRAP.index("[IO.FileMode]::CreateNew")
        restrict = BOOTSTRAP.index("& icacls.exe @aclArguments")
        write = BOOTSTRAP.index("$stream.Write($bytes, 0, $bytes.Length)")
        self.assertLess(create, restrict)
        self.assertLess(restrict, write)

    def test_new_data_directory_acl_is_restricted_before_verification(self):
        create = BOOTSTRAP.index("New-Item -ItemType Directory -Path $dataDir -Force")
        restrict = BOOTSTRAP.index("& icacls.exe $dataDir /inheritance:r /grant:r")
        verify = BOOTSTRAP.index("Assert-RestrictedFileAcl -Path $dataDir")
        self.assertIn("$isNewDataDir = ($null -eq $existingDataDir)", BOOTSTRAP)
        self.assertLess(create, restrict)
        self.assertLess(restrict, verify)
        self.assertIn("Existing directories are never silently repaired.", BOOTSTRAP)

    def test_data_directory_acl_is_checked_before_protected_json_is_read(self):
        directory_check = BOOTSTRAP.index("Assert-RestrictedFileAcl -Path $dataDir")
        credential_read = BOOTSTRAP.index("Get-Content -LiteralPath $credentialFile -Raw")
        settings_read = BOOTSTRAP.index("Get-Content -LiteralPath $settingsFile -Raw")
        self.assertLess(directory_check, credential_read)
        self.assertLess(directory_check, settings_read)

    def test_existing_acl_is_rejected_before_protected_json_is_read(self):
        credential_check = BOOTSTRAP.index("Assert-RestrictedFileAcl -Path $credentialFile")
        credential_read = BOOTSTRAP.index("Get-Content -LiteralPath $credentialFile -Raw")
        settings_check = BOOTSTRAP.index("Assert-RestrictedFileAcl -Path $settingsFile")
        settings_read = BOOTSTRAP.index("Get-Content -LiteralPath $settingsFile -Raw")
        self.assertLess(credential_check, credential_read)
        self.assertLess(settings_check, settings_read)

    def test_broad_builtin_users_acl_pattern_matches_single_path_separator(self):
        self.assertIn("'Everyone|Authenticated Users|BUILTIN\\\\Users'", BOOTSTRAP)
        self.assertNotIn("BUILTIN\\\\\\\\Users", BOOTSTRAP)

    def test_contract_does_not_claim_two_file_crash_atomicity(self):
        self.assertIn("crash-atomic transaction across both JSON files", CONTRACT)
        self.assertIn("must not be described as an atomic two-file commit", CONTRACT)
        self.assertIn("durable transaction journal", CONTRACT)
        self.assertIn("Parent directory and path-race review", CONTRACT)


if __name__ == "__main__":
    unittest.main()
