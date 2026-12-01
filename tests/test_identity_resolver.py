"""Synthetic-only tests for trusted identity resolution and personal tenant provisioning."""
import sqlite3
import unittest

from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.identity_resolver import (
    IdentityResolutionError,
    resolve_verified_identity,
)


class IdentityResolverTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        apply_identity_migrations(self.db, now=1_800_000_000)

    def tearDown(self):
        self.db.close()

    def resolve(self, issuer="https://issuer.example", subject="opaque-subject"):
        return resolve_verified_identity(
            self.db, issuer=issuer, subject=subject, now=1_800_000_100
        )

    def test_first_login_creates_principal_personal_tenant_and_scoped_admin(self):
        result = self.resolve()
        self.assertTrue(result.principal_created)
        self.assertTrue(result.personal_tenant_created)
        self.assertTrue(result.membership_created)
        self.assertEqual(result.tenant_role, "tenant_admin")
        principal = self.db.execute(
            "SELECT issuer, subject, status FROM identity_principals WHERE principal_id=?",
            (result.principal_id,),
        ).fetchone()
        self.assertEqual(tuple(principal), ("https://issuer.example", "opaque-subject", "active"))
        tenant = self.db.execute(
            "SELECT tenant_type, personal_owner_principal_id, status FROM identity_tenants WHERE tenant_id=?",
            (result.tenant_id,),
        ).fetchone()
        self.assertEqual(tuple(tenant), ("personal", result.principal_id, "active"))
        membership = self.db.execute(
            "SELECT role, status, granted_by_principal_id FROM identity_memberships WHERE membership_id=?",
            (result.membership_id,),
        ).fetchone()
        self.assertEqual(tuple(membership), ("tenant_admin", "active", result.principal_id))
        self.assertNotIn("platform.owner", [result.tenant_role])
        self.assertNotIn("platform.operator", [result.tenant_role])

    def test_first_provisioning_writes_one_credential_free_audit_event(self):
        correlation_id = "00000000-0000-4000-8000-000000000001"
        first = self.resolve()
        row = self.db.execute(
            """SELECT actor_principal_id, tenant_id, action, decision,
                      correlation_id, created_at
               FROM identity_audit_events"""
        ).fetchone()
        self.assertEqual(tuple(row), (
            first.principal_id, first.tenant_id,
            "personal_tenant.provisioned", "allow",
            first.correlation_id, 1_800_000_100,
        ))
        self.assertNotIn("issuer", row.keys())
        self.assertNotIn("subject", row.keys())
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM identity_audit_events"
        ).fetchone()[0], 1)
        second = resolve_verified_identity(
            self.db, issuer="https://issuer.example", subject="opaque-subject",
            now=1_800_000_101, correlation_id=correlation_id,
        )
        self.assertEqual(second.principal_id, first.principal_id)
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM identity_audit_events"
        ).fetchone()[0], 1)

    def test_invalid_correlation_id_is_rejected_before_mutation(self):
        with self.assertRaisesRegex(ValueError, "Correlation ID"):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="subject",
                now=1_800_000_100, correlation_id="not-a-uuid",
            )
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM identity_principals"
        ).fetchone()[0], 0)

    def test_repeated_login_is_idempotent_and_preserves_identifiers(self):
        first = self.resolve()
        second = self.resolve()
        self.assertEqual(first.principal_id, second.principal_id)
        self.assertEqual(first.tenant_id, second.tenant_id)
        self.assertEqual(first.membership_id, second.membership_id)
        self.assertFalse(second.principal_created)
        self.assertFalse(second.personal_tenant_created)
        self.assertFalse(second.membership_created)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_tenants").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_memberships").fetchone()[0], 1)

    def test_same_subject_from_different_issuers_resolves_to_distinct_principals(self):
        first = self.resolve("https://issuer-a.example", "same-subject")
        second = self.resolve("https://issuer-b.example", "same-subject")
        self.assertNotEqual(first.principal_id, second.principal_id)
        self.assertNotEqual(first.tenant_id, second.tenant_id)

    def test_subject_is_opaque_and_case_sensitive(self):
        upper = self.resolve(subject="User")
        lower = self.resolve(subject="user")
        self.assertNotEqual(upper.principal_id, lower.principal_id)

    def test_disabled_or_quarantined_principal_is_not_reactivated(self):
        first = self.resolve()
        self.db.execute(
            "UPDATE identity_principals SET status='disabled' WHERE principal_id=?",
            (first.principal_id,),
        )
        with self.assertRaisesRegex(IdentityResolutionError, "disabled or quarantined"):
            self.resolve()
        self.assertEqual(
            self.db.execute(
                "SELECT status FROM identity_principals WHERE principal_id=?",
                (first.principal_id,),
            ).fetchone()[0],
            "disabled",
        )

    def test_suspended_personal_tenant_is_not_reactivated(self):
        first = self.resolve()
        self.db.execute(
            "UPDATE identity_tenants SET status='suspended' WHERE tenant_id=?",
            (first.tenant_id,),
        )
        with self.assertRaisesRegex(IdentityResolutionError, "suspended or archived"):
            self.resolve()
        self.assertEqual(
            self.db.execute(
                "SELECT status FROM identity_tenants WHERE tenant_id=?",
                (first.tenant_id,),
            ).fetchone()[0],
            "suspended",
        )

    def test_revoked_membership_is_never_silently_reactivated(self):
        first = self.resolve()
        self.db.execute(
            "UPDATE identity_memberships SET status='revoked', revoked_at=123 WHERE membership_id=?",
            (first.membership_id,),
        )
        with self.assertRaisesRegex(IdentityResolutionError, "invited or revoked"):
            self.resolve()
        row = self.db.execute(
            "SELECT status, revoked_at FROM identity_memberships WHERE membership_id=?",
            (first.membership_id,),
        ).fetchone()
        self.assertEqual(tuple(row), ("revoked", 123))

    def test_invited_membership_requires_manual_review(self):
        first = self.resolve()
        self.db.execute(
            "UPDATE identity_memberships SET status='invited' WHERE membership_id=?",
            (first.membership_id,),
        )
        with self.assertRaisesRegex(IdentityResolutionError, "invited or revoked"):
            self.resolve()
        self.assertEqual(
            self.db.execute(
                "SELECT status FROM identity_memberships WHERE membership_id=?",
                (first.membership_id,),
            ).fetchone()[0],
            "invited",
        )

    def test_untrusted_or_non_https_issuer_is_rejected(self):
        for issuer in (
            "http://issuer.example",
            "issuer.example",
            "https://user:password@issuer.example",
            "https://issuer.example?tenant=forged",
            "https://issuer.example#fragment",
            "https://issuer.example:invalid",
            "https://issuer.example:65536",
            "https://issuer .example",
            "https://issuer.example:",
        ):
            with self.subTest(issuer=issuer):
                with self.assertRaises(ValueError):
                    self.resolve(issuer=issuer)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 0)

    def test_missing_schema_is_rejected_without_creating_identity_rows(self):
        other = sqlite3.connect(":memory:", isolation_level=None)
        try:
            with self.assertRaisesRegex(IdentityResolutionError, "schema v1"):
                resolve_verified_identity(
                    other, issuer="https://issuer.example", subject="sub", now=1
                )
            self.assertEqual(
                other.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0],
                0,
            )
        finally:
            other.close()

    def test_nested_transaction_is_rejected(self):
        self.db.execute("BEGIN")
        with self.assertRaisesRegex(IdentityResolutionError, "outside a transaction"):
            self.resolve()
        self.db.rollback()

    def test_invalid_timestamp_and_subject_are_rejected(self):
        with self.assertRaises(ValueError):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="", now=1
            )
        with self.assertRaises(ValueError):
            resolve_verified_identity(
                self.db, issuer="https://issuer.example", subject="sub", now=True
            )
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 0)

    def test_failed_provisioning_rolls_back_new_principal(self):
        def deny_personal_tenant(action, arg1, arg2, database, trigger):
            if action == sqlite3.SQLITE_INSERT and arg1 == "identity_tenants":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        self.db.set_authorizer(deny_personal_tenant)
        with self.assertRaises(sqlite3.DatabaseError):
            self.resolve()
        self.db.set_authorizer(None)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_principals").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_tenants").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM identity_audit_events").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
