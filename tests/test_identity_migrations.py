"""Synthetic-only adversarial tests for WSP-01C identity schema migration."""
import sqlite3
import unittest

from tools.cloud_gateway.identity_migrations import (
    IdentityMigrationError,
    MIGRATION_TABLE,
    apply_identity_migrations,
)


class IdentityMigrationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.row_factory = sqlite3.Row

    def tearDown(self):
        self.db.close()

    def migrate(self):
        return apply_identity_migrations(self.db, now=1_800_000_000)

    def add_principal(self, principal_id, issuer, subject):
        self.db.execute(
            "INSERT INTO identity_principals VALUES(?,?,?,?,?,?)",
            (principal_id, issuer, subject, "active", 1, 1),
        )

    def test_fresh_database_migrates_and_records_checksum(self):
        self.assertEqual(self.migrate(), 1)
        row = self.db.execute(
            f"SELECT version, checksum, applied_at FROM {MIGRATION_TABLE}"
        ).fetchone()
        self.assertEqual(row["version"], 1)
        self.assertEqual(len(row["checksum"]), 64)
        self.assertEqual(row["applied_at"], 1_800_000_000)
        self.assertEqual(self.db.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_migration_is_idempotent_and_preserves_existing_unrelated_rows(self):
        self.db.execute("CREATE TABLE legacy_jobs(id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        self.db.execute("INSERT INTO legacy_jobs VALUES('old-1','preserve-me')")
        self.assertEqual(self.migrate(), 1)
        before = self.db.execute("SELECT * FROM legacy_jobs").fetchall()
        self.assertEqual(self.migrate(), 1)
        after = self.db.execute("SELECT * FROM legacy_jobs").fetchall()
        self.assertEqual([tuple(row) for row in before], [tuple(row) for row in after])
        self.assertEqual(self.db.execute(
            f"SELECT count(*) FROM {MIGRATION_TABLE}"
        ).fetchone()[0], 1)

    def test_same_subject_from_different_issuers_is_distinct(self):
        self.migrate()
        self.add_principal("p1", "https://issuer-a.example", "same-subject")
        self.add_principal("p2", "https://issuer-b.example", "same-subject")
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM identity_principals"
        ).fetchone()[0], 2)

    def test_non_https_issuer_is_rejected(self):
        self.migrate()
        for issuer in ("http://issuer.example", "issuer.example", "javascript://issuer"):
            with self.subTest(issuer=issuer):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.add_principal("p-" + str(len(issuer)), issuer, "subject")

    def test_issuer_rejects_whitespace_control_and_non_ascii_characters(self):
        self.migrate()
        for issuer in (
            "https://issuer.example ",
            "https://issuer.example\n",
            "https://issuer.example\t",
            "https://issuer-é.example",
        ):
            with self.subTest(issuer=repr(issuer)):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.add_principal("p-" + str(len(issuer)), issuer, "subject")

    def test_duplicate_exact_issuer_subject_is_rejected(self):
        self.migrate()
        self.add_principal("p1", "https://issuer.example", "subject")
        with self.assertRaises(sqlite3.IntegrityError):
            self.add_principal("p2", "https://issuer.example", "subject")

    def test_subject_comparison_is_case_sensitive(self):
        self.migrate()
        self.add_principal("p1", "https://issuer.example", "User")
        self.add_principal("p2", "https://issuer.example", "user")
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM identity_principals"
        ).fetchone()[0], 2)

    def test_subject_rejects_control_and_non_ascii_characters(self):
        self.migrate()
        for subject in ("subject\nwith-control", "subject\x00with-nul", "non-ascii-é"):
            with self.subTest(subject=repr(subject)):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.add_principal("p-" + str(len(subject)), "https://issuer.example", subject)

    def test_personal_tenant_is_unique_per_principal(self):
        self.migrate()
        self.add_principal("p1", "https://issuer.example", "sub")
        values = ("personal", "Personal", "active", "p1", 1)
        self.db.execute(
            "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
            ("t1", *values),
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
                ("t2", *values),
            )

    def test_tenant_type_owner_constraints_are_enforced(self):
        self.migrate()
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
                ("bad-personal", "personal", "Bad", "active", None, 1),
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
                ("bad-org", "organization", "Bad", "active", "p1", 1),
            )

    def test_membership_is_unique_and_role_is_tenant_scoped(self):
        self.migrate()
        self.add_principal("p1", "https://issuer.example", "sub")
        self.db.execute(
            "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
            ("t1", "personal", "Personal", "active", "p1", 1),
        )
        self.db.execute(
            "INSERT INTO identity_memberships VALUES(?,?,?,?,?,?,?,?)",
            ("m1", "t1", "p1", "member", "active", None, 1, None),
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_memberships VALUES(?,?,?,?,?,?,?,?)",
                ("m2", "t1", "p1", "member", "active", None, 1, None),
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_memberships VALUES(?,?,?,?,?,?,?,?)",
                ("m3", "t1", "p1", "owner", "active", None, 1, None),
            )

    def test_revoked_membership_requires_revocation_timestamp(self):
        self.migrate()
        self.add_principal("p1", "https://issuer.example", "sub")
        self.db.execute(
            "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
            ("t1", "personal", "Personal", "active", "p1", 1),
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_memberships VALUES(?,?,?,?,?,?,?,?)",
                ("m1", "t1", "p1", "member", "revoked", None, 1, None),
            )

    def test_identity_connection_helper_enables_foreign_keys_per_connection(self):
        from tools.cloud_gateway.identity_migrations import configure_identity_connection

        second = sqlite3.connect(":memory:", isolation_level=None)
        try:
            self.assertEqual(second.execute("PRAGMA foreign_keys").fetchone()[0], 0)
            apply_identity_migrations(second, now=1_800_000_000)
            self.assertEqual(second.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            second.execute("PRAGMA foreign_keys=OFF")
            configure_identity_connection(second)
            self.assertEqual(second.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            with self.assertRaises(sqlite3.IntegrityError):
                second.execute(
                    "INSERT INTO identity_tenants "
                    "(tenant_id,tenant_type,display_name,status,personal_owner_principal_id,created_at) "
                    "VALUES('orphan','personal','Personal','active','missing-principal',1)"
                )
        finally:
            second.close()

    def test_identity_connection_helper_rejects_late_configuration(self):
        from tools.cloud_gateway.identity_migrations import (
            IdentityMigrationError, configure_identity_connection,
        )

        self.db.execute("BEGIN")
        with self.assertRaises(IdentityMigrationError):
            configure_identity_connection(self.db)
        self.db.rollback()

    def test_foreign_key_violation_is_rejected(self):
        self.migrate()
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
                ("t1", "personal", "Personal", "active", "missing-principal", 1),
            )

    def test_legacy_quarantine_stores_classification_not_resource_payload(self):
        self.migrate()
        self.db.execute(
            "INSERT INTO identity_legacy_quarantine VALUES(?,?,?,?,?)",
            ("jobs.sqlite3", "job", "legacy-1", "legacy_unassigned", None),
        )
        row = self.db.execute(
            "SELECT * FROM identity_legacy_quarantine"
        ).fetchone()
        self.assertEqual(row["classification"], "legacy_unassigned")
        self.assertNotIn("payload", row.keys())

    def test_legacy_quarantine_rejects_unverified_owner_classification(self):
        self.migrate()
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_legacy_quarantine VALUES(?,?,?,?,?)",
                ("jobs.sqlite3", "job", "legacy-2", "verified_owner", None),
            )

    def test_interrupted_migration_rolls_back_and_can_be_retried(self):
        def deny_membership_table(action, arg1, arg2, database, trigger):
            if action == sqlite3.SQLITE_CREATE_TABLE and arg1 == "identity_memberships":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        self.db.set_authorizer(deny_membership_table)
        with self.assertRaises(sqlite3.DatabaseError):
            self.migrate()
        self.db.set_authorizer(None)
        names = {
            row[0] for row in self.db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        self.assertNotIn(MIGRATION_TABLE, names)
        self.assertFalse(any(name.startswith("identity_") for name in names))
        self.assertEqual(self.migrate(), 1)

    def test_newer_schema_version_fails_without_mutation(self):
        self.db.execute(
            f"CREATE TABLE {MIGRATION_TABLE} "
            "(version INTEGER PRIMARY KEY NOT NULL, checksum TEXT NOT NULL, applied_at INTEGER NOT NULL)"
        )
        self.db.execute(
            f"INSERT INTO {MIGRATION_TABLE} VALUES(99,'future-checksum',1)"
        )
        before = [tuple(row) for row in self.db.execute(
            "SELECT * FROM sqlite_master ORDER BY name"
        )]
        with self.assertRaisesRegex(IdentityMigrationError, "newer"):
            self.migrate()
        after = [tuple(row) for row in self.db.execute(
            "SELECT * FROM sqlite_master ORDER BY name"
        )]
        self.assertEqual(before, after)

    def test_checksum_mismatch_fails_closed(self):
        self.migrate()
        self.db.execute(
            f"UPDATE {MIGRATION_TABLE} SET checksum='tampered' WHERE version=1"
        )
        before = self.db.execute("SELECT * FROM identity_principals").fetchall()
        with self.assertRaisesRegex(IdentityMigrationError, "checksum"):
            self.migrate()
        self.assertEqual(self.db.execute(
            "SELECT * FROM identity_principals"
        ).fetchall(), before)

    def test_applied_schema_with_weakened_constraints_is_rejected(self):
        self.migrate()
        self.db.execute("DROP TABLE identity_principals")
        self.db.execute(
            """CREATE TABLE identity_principals (
                principal_id TEXT PRIMARY KEY NOT NULL,
                issuer TEXT NOT NULL,
                subject TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                UNIQUE(issuer, subject)
            )"""
        )
        with self.assertRaisesRegex(IdentityMigrationError, "constraints"):
            self.migrate()

    def test_unversioned_partial_identity_schema_is_rejected_without_mutation(self):
        self.db.execute(
            "CREATE TABLE identity_principals (principal_id TEXT PRIMARY KEY)"
        )
        before = [
            tuple(row) for row in self.db.execute(
                "SELECT type, name, sql FROM sqlite_master ORDER BY type, name"
            )
        ]
        with self.assertRaisesRegex(IdentityMigrationError, "Unversioned identity tables"):
            self.migrate()
        after = [
            tuple(row) for row in self.db.execute(
                "SELECT type, name, sql FROM sqlite_master ORDER BY type, name"
            )
        ]
        self.assertEqual(before, after)
        self.assertFalse(self.db.in_transaction)

    def test_empty_migration_ledger_with_partial_identity_schema_is_rejected(self):
        self.db.execute(
            f"CREATE TABLE {MIGRATION_TABLE} "
            "(version INTEGER PRIMARY KEY NOT NULL, checksum TEXT NOT NULL, applied_at INTEGER NOT NULL)"
        )
        self.db.execute(
            "CREATE TABLE identity_principals (principal_id TEXT PRIMARY KEY)"
        )
        before = [
            tuple(row) for row in self.db.execute(
                "SELECT type, name, sql FROM sqlite_master ORDER BY type, name"
            )
        ]
        with self.assertRaisesRegex(IdentityMigrationError, "partial identity schema"):
            self.migrate()
        after = [
            tuple(row) for row in self.db.execute(
                "SELECT type, name, sql FROM sqlite_master ORDER BY type, name"
            )
        ]
        self.assertEqual(before, after)
        self.assertEqual(
            self.db.execute(f"SELECT count(*) FROM {MIGRATION_TABLE}").fetchone()[0],
            0,
        )

    def test_identity_field_limits_match_contract_and_reject_empty_issuer_authority(self):
        self.migrate()
        for issuer in ("https://",):
            with self.subTest(issuer=issuer), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(
                    "INSERT INTO identity_principals VALUES(?,?,?,?,?,?)",
                    ("p-" + str(len(issuer)), issuer, "subject", "active", 1, 1),
                )
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_principals VALUES(?,?,?,?,?,?)",
                ("p-long", "https://issuer.example", "s" * 256, "active", 1, 1),
            )
        self.add_principal("p1", "https://issuer.example", "subject")
        self.add_principal("p-max-subject", "https://issuer.example", "s" * 255)
        with self.assertRaises(sqlite3.IntegrityError):
            self.add_principal("p-nonascii", "https://issuer.example", "é")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
                ("t-long", "personal", "n" * 121, "active", "p1", 1),
            )

    def test_identity_audit_event_schema_is_credential_free_and_tenant_bound(self):
        self.migrate()
        self.add_principal("p1", "https://issuer.example", "subject")
        self.db.execute(
            "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
            ("t1", "personal", "Personal", "active", "p1", 1),
        )
        self.db.execute(
            "INSERT INTO identity_audit_events VALUES(?,?,?,?,?,?,?)",
            ("e1", "p1", "t1", "personal_tenant.provisioned", "allow", "c1", 2),
        )
        row = self.db.execute(
            "SELECT * FROM identity_audit_events WHERE event_id='e1'"
        ).fetchone()
        self.assertEqual(row["actor_principal_id"], "p1")
        self.assertEqual(row["tenant_id"], "t1")
        self.assertEqual(row["decision"], "allow")
        self.assertNotIn("issuer", row.keys())
        self.assertNotIn("subject", row.keys())
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_audit_events VALUES(?,?,?,?,?,?,?)",
                ("e2", "p1", "t1", "unexpected.action", "allow", "c2", 3),
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO identity_audit_events VALUES(?,?,?,?,?,?,?)",
                ("e3", "missing-principal", "t1", "personal_tenant.provisioned", "allow", "c3", 4),
            )

    def test_identity_audit_events_are_append_only(self):
        self.migrate()
        self.add_principal("p1", "https://issuer.example", "subject")
        self.db.execute(
            "INSERT INTO identity_tenants VALUES(?,?,?,?,?,?)",
            ("t1", "personal", "Personal", "active", "p1", 1),
        )
        self.db.execute(
            "INSERT INTO identity_audit_events VALUES(?,?,?,?,?,?,?)",
            ("e1", "p1", "t1", "personal_tenant.provisioned", "allow", "c1", 2),
        )
        with self.assertRaisesRegex(sqlite3.IntegrityError, "append-only"):
            self.db.execute(
                "UPDATE identity_audit_events SET decision='deny' WHERE event_id='e1'"
            )
        with self.assertRaisesRegex(sqlite3.IntegrityError, "append-only"):
            self.db.execute("DELETE FROM identity_audit_events WHERE event_id='e1'")
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM identity_audit_events").fetchone()[0],
            1,
        )

    def test_schema_validator_accepts_exact_applied_v1(self):
        from tools.cloud_gateway.identity_migrations import validate_identity_schema
        self.migrate()
        self.assertIsNone(validate_identity_schema(self.db))

    def test_schema_validator_rejects_tampered_checksum(self):
        from tools.cloud_gateway.identity_migrations import validate_identity_schema
        self.migrate()
        self.db.execute(
            f"UPDATE {MIGRATION_TABLE} SET checksum='tampered' WHERE version=1"
        )
        with self.assertRaisesRegex(IdentityMigrationError, "version or checksum"):
            validate_identity_schema(self.db)

    def test_schema_validator_rejects_missing_table(self):
        from tools.cloud_gateway.identity_migrations import validate_identity_schema
        self.migrate()
        self.db.execute("DROP TABLE identity_audit_events")
        with self.assertRaisesRegex(IdentityMigrationError, "incomplete"):
            validate_identity_schema(self.db)

    def test_migration_rejects_nested_transaction_and_invalid_timestamp(self):
        self.db.execute("BEGIN")
        with self.assertRaisesRegex(IdentityMigrationError, "outside a transaction"):
            self.migrate()
        self.db.rollback()
        with self.assertRaises(ValueError):
            apply_identity_migrations(self.db, now=True)


if __name__ == "__main__":
    unittest.main()
