"""Synthetic adversarial tests for verified identity resolution."""
import sqlite3
import unittest

from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.tenant_authorization import TENANT_ROLES
from tools.cloud_gateway.identity_resolver import (
    IdentityResolutionError,
    resolve_verified_identity,
)


class IdentityResolverTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.row_factory = sqlite3.Row
        apply_identity_migrations(self.db, now=1_800_000_000)

    def tearDown(self):
        self.db.close()

    def add_principal(self, *, issuer="https://issuer.example", subject="subject",
                      principal_id="principal-1", status="active"):
        self.db.execute(
            """INSERT INTO identity_principals
               (principal_id, issuer, subject, status, created_at, updated_at)
               VALUES(?,?,?,?,?,?)""",
            (principal_id, issuer, subject, status, 1, 1),
        )

    def add_personal_tenant(self, *, principal_id="principal-1",
                            tenant_id="tenant-1", status="active"):
        self.db.execute(
            """INSERT INTO identity_tenants
               (tenant_id, tenant_type, display_name, status,
                personal_owner_principal_id, created_at)
               VALUES(?,'personal','Personal workspace',?,?,?)""",
            (tenant_id, status, principal_id, 1),
        )

    def add_membership(self, *, principal_id="principal-1",
                       tenant_id="tenant-1", status="active", revoked_at=None):
        self.db.execute(
            """INSERT INTO identity_memberships
               (membership_id, tenant_id, principal_id, role, status,
                granted_by_principal_id, created_at, revoked_at)
               VALUES('membership-1',?,?, 'tenant_admin', ?, ?, 1, ?)""",
            (tenant_id, principal_id, status, principal_id, revoked_at),
        )

    def test_first_verified_login_provisions_principal_tenant_membership_and_audit(self):
        result = resolve_verified_identity(
            self.db, issuer="https://issuer.example", subject="opaque-subject",
            now=1_800_000_001, correlation_id="7c7c76d2-0a42-4d93-9e4d-6e0bb9df7a2a",
        )
        self.assertEqual(result.tenant_role, "tenant_admin")
        self.assertIn(result.tenant_role, TENANT_ROLES)
        self.assertTrue(result.principal_created)
        self.assertTrue(result.personal_tenant_created)
        self.assertTrue(result.membership_created)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_tenants").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_memberships").fetchone()[0], 1)
        audit = self.db.execute("SELECT * FROM identity_audit_events").fetchone()
        self.assertEqual(audit["actor_principal_id"], result.principal_id)
        self.assertEqual(audit["tenant_id"], result.tenant_id)
        self.assertEqual(audit["correlation_id"], result.correlation_id)
        self.assertNotIn("subject", audit.keys())

    def test_repeated_resolution_is_idempotent_and_does_not_duplicate_audit(self):
        first = resolve_verified_identity(
            self.db, issuer="https://issuer.example", subject="subject", now=10
        )
        second = resolve_verified_identity(
            self.db, issuer="https://issuer.example", subject="subject", now=11
        )
        self.assertEqual(first.principal_id, second.principal_id)
        self.assertEqual(first.tenant_id, second.tenant_id)
        self.assertEqual(first.membership_id, second.membership_id)
        self.assertFalse(second.principal_created)
        self.assertFalse(second.personal_tenant_created)
        self.assertFalse(second.membership_created)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_audit_events").fetchone()[0], 1)

    def test_same_subject_from_different_issuers_creates_distinct_principals(self):
        a = resolve_verified_identity(
            self.db, issuer="https://issuer-a.example", subject="same", now=10
        )
        b = resolve_verified_identity(
            self.db, issuer="https://issuer-b.example", subject="same", now=10
        )
        self.assertNotEqual(a.principal_id, b.principal_id)
        self.assertNotEqual(a.tenant_id, b.tenant_id)

    def test_disabled_or_quarantined_principal_is_never_auto_activated(self):
        for status in ("disabled", "quarantined"):
            with self.subTest(status=status):
                self.add_principal(principal_id="p-" + status, subject="subject-" + status, status=status)
                with self.assertRaises(IdentityResolutionError):
                    resolve_verified_identity(
                        self.db, issuer="https://issuer.example",
                        subject="subject-" + status, now=10
                    )
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_tenants").fetchone()[0], 0)

    def test_suspended_personal_tenant_is_not_reactivated(self):
        self.add_principal()
        self.add_personal_tenant(status="suspended")
        with self.assertRaises(IdentityResolutionError):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="subject", now=10
            )
        self.assertEqual(self.db.execute(
            "SELECT status FROM identity_tenants"
        ).fetchone()[0], "suspended")

    def test_existing_personal_tenant_without_membership_requires_manual_review(self):
        self.add_principal()
        self.add_personal_tenant()
        with self.assertRaisesRegex(IdentityResolutionError, "no membership"):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="subject", now=10
            )
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM identity_memberships").fetchone()[0],
            0,
        )

    def test_revoked_membership_is_not_silently_recreated_or_reactivated(self):
        self.add_principal()
        self.add_personal_tenant()
        self.add_membership(status="revoked", revoked_at=9)
        with self.assertRaises(IdentityResolutionError):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="subject", now=10
            )
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_memberships").fetchone()[0], 1)
        self.assertEqual(self.db.execute(
            "SELECT status FROM identity_memberships"
        ).fetchone()[0], "revoked")

    def test_invalid_issuer_subject_timestamp_and_correlation_are_rejected(self):
        invalid_issuers = (
            "http://issuer.example", "https://", "https://issuer.example:invalid/",
            "https://issuer .example/", "https://user:pass@issuer.example/",
            "https://issuer.example/?query=1", "https://issuer.example/#fragment",
            "https://issuer.example/\n", "https://issuer.example/\t",
            "https://issuer-é.example",
        )
        for issuer in invalid_issuers:
            with self.subTest(issuer=issuer), self.assertRaises(ValueError):
                resolve_verified_identity(
                    self.db, issuer=issuer, subject="subject", now=10
                )
        for subject in ("", "s" * 256, "é", "subject\n", "subject\t", "\x00"):
            with self.subTest(subject_length=len(subject)), self.assertRaises(ValueError):
                resolve_verified_identity(
                    self.db, issuer="https://issuer.example", subject=subject, now=10
                )
        for now in (True, -1, "10"):
            with self.subTest(now=now), self.assertRaises(ValueError):
                resolve_verified_identity(
                    self.db, issuer="https://issuer.example", subject="subject", now=now
                )
        with self.assertRaises(ValueError):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="subject",
                now=10, correlation_id="not-a-uuid",
            )
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 0)

    def test_existing_outer_transaction_is_rejected_without_joining_it(self):
        self.db.execute("BEGIN")
        with self.assertRaises(IdentityResolutionError):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="subject", now=10
            )
        self.db.rollback()
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 0)

    def test_audit_failure_rolls_back_principal_tenant_and_membership(self):
        self.db.execute(
            """CREATE TRIGGER reject_identity_audit BEFORE INSERT ON identity_audit_events
               BEGIN SELECT RAISE(ABORT, 'audit unavailable'); END"""
        )
        with self.assertRaises(sqlite3.IntegrityError):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="subject", now=10
            )
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_tenants").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_memberships").fetchone()[0], 0)

    def test_schema_checksum_tampering_fails_closed(self):
        self.db.execute(
            "UPDATE dcp_identity_schema_migrations SET checksum='tampered' WHERE version=1"
        )
        with self.assertRaises(IdentityResolutionError):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="subject", now=10
            )
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
