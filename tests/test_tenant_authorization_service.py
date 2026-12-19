"""Adversarial tests for DB-backed tenant authorization and revocation."""
import sqlite3
import threading
import unittest

from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.identity_resolver import resolve_verified_identity
from tools.cloud_gateway.tenant_authorization import TenantAuthorizationDenied
from tools.cloud_gateway.tenant_authorization_service import authorize_verified_tenant_action


ISSUER = "https://issuer.example"
SUBJECT = "oidc-subject-a"


class TenantAuthorizationServiceTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        apply_identity_migrations(self.db, now=1)
        self.identity = resolve_verified_identity(
            self.db, issuer=ISSUER, subject=SUBJECT, now=2
        )

    def tearDown(self):
        self.db.close()

    def begin(self):
        self.db.execute("BEGIN")

    def authorize(self, **changes):
        values = {
            "verified_issuer": ISSUER,
            "verified_subject": SUBJECT,
            "tenant_id": self.identity.tenant_id,
            "action": "project.read",
            "resource_tenant_id": self.identity.tenant_id,
        }
        values.update(changes)
        return authorize_verified_tenant_action(self.db, **values)

    def test_active_membership_is_resolved_from_database(self):
        self.begin()
        self.assertEqual(self.authorize(), self.identity.principal_id)
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()

    def test_requires_existing_caller_transaction(self):
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize()

    def test_unknown_identity_and_wrong_tenant_are_denied(self):
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(verified_subject="attacker-controlled-subject")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(tenant_id="other-tenant", resource_tenant_id="other-tenant")
        self.db.rollback()

    def test_resource_tenant_must_match_database_membership(self):
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(resource_tenant_id="other-tenant")
        self.db.rollback()

    def test_revoked_membership_is_denied_on_next_transaction(self):
        self.db.execute(
            "UPDATE identity_memberships SET status='revoked', revoked_at=3 WHERE membership_id=?",
            (self.identity.membership_id,),
        )
        self.db.commit()
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize()
        self.db.rollback()

    def test_invited_membership_is_denied(self):
        self.db.execute(
            "UPDATE identity_memberships SET status='invited' WHERE membership_id=?",
            (self.identity.membership_id,),
        )
        self.db.commit()
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize()
        self.db.rollback()

    def test_disabled_principal_is_denied(self):
        self.db.execute(
            "UPDATE identity_principals SET status='disabled' WHERE principal_id=?",
            (self.identity.principal_id,),
        )
        self.db.commit()
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize()
        self.db.rollback()

    def test_suspended_tenant_is_denied(self):
        self.db.execute(
            "UPDATE identity_tenants SET status='suspended' WHERE tenant_id=?",
            (self.identity.tenant_id,),
        )
        self.db.commit()
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize()
        self.db.rollback()

    def test_member_cannot_manage_members_or_delete_projects(self):
        self.db.execute(
            "UPDATE identity_memberships SET role='member' WHERE membership_id=?",
            (self.identity.membership_id,),
        )
        self.db.commit()
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(action="workspace.members.manage")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(action="project.delete")
        self.db.rollback()

    def test_private_resource_requires_exact_owner_even_for_tenant_admin(self):
        self.begin()
        self.assertEqual(
            self.authorize(
                resource_visibility="private",
                resource_owner_principal_id=self.identity.principal_id,
            ),
            self.identity.principal_id,
        )
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(
                resource_visibility="private",
                resource_owner_principal_id="different-principal",
            )
        self.db.rollback()

    def test_unknown_visibility_fails_closed(self):
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(resource_visibility="public")
        self.db.rollback()

    def test_database_failure_fails_closed(self):
        self.db.execute("DROP TABLE identity_memberships")
        self.db.commit()
        self.begin()
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize()
        self.db.rollback()




class TenantAuthorizationRevocationRaceTests(unittest.TestCase):
    """A protected write and membership revoke serialize on independent DB connections."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "identity.sqlite3"
        self.db = sqlite3.connect(self.path, timeout=5)
        apply_identity_migrations(self.db, now=1)
        self.identity = resolve_verified_identity(
            self.db, issuer=ISSUER, subject=SUBJECT, now=2
        )
        self.db.execute(
            "CREATE TABLE protected_documents (document_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, body TEXT NOT NULL)"
        )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def test_membership_revoke_waits_for_inflight_authorized_write_then_denies_next_write(self):
        from concurrent.futures import ThreadPoolExecutor

        # The protected operation and authorization share one write transaction.
        self.db.execute("BEGIN IMMEDIATE")
        principal_id = authorize_verified_tenant_action(
            self.db,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
            tenant_id=self.identity.tenant_id,
            action="project.update",
            resource_tenant_id=self.identity.tenant_id,
        )
        self.db.execute(
            "INSERT INTO protected_documents(document_id,tenant_id,body) VALUES(?,?,?)",
            ("doc-before-revoke", self.identity.tenant_id, "authorized write"),
        )

        revoke_attempting = threading.Event()

        revoke_statement_started = threading.Event()

        def revoke_membership():
            connection = sqlite3.connect(self.path, timeout=5)
            try:
                connection.set_trace_callback(
                    lambda statement: revoke_statement_started.set()
                    if statement.strip().upper() == "BEGIN IMMEDIATE" else None
                )
                revoke_attempting.set()
                connection.execute("BEGIN IMMEDIATE")
                cursor = connection.execute(
                    "UPDATE identity_memberships SET status='revoked', revoked_at=3 WHERE membership_id=? AND status='active'",
                    (self.identity.membership_id,),
                )
                connection.commit()
                return cursor.rowcount
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=1) as pool:
            revoke_future = pool.submit(revoke_membership)
            self.assertTrue(revoke_attempting.wait(timeout=5))
            self.assertTrue(revoke_statement_started.wait(timeout=5))
            # SQLite has entered BEGIN IMMEDIATE but must wait for the first
            # transaction's writer lock to be released.
            self.assertFalse(
                revoke_future.done(),
                "membership revoke completed before the protected write committed",
            )

            # Once the protected transaction commits, the pending revoke must
            # finish on its own connection without an application-level retry.
            self.db.commit()
            self.assertEqual(revoke_future.result(timeout=5), 1)

        # A fresh protected transaction after revoke must observe the new state.
        self.db.execute("BEGIN")
        with self.assertRaises(TenantAuthorizationDenied):
            authorize_verified_tenant_action(
                self.db,
                verified_issuer=ISSUER,
                verified_subject=SUBJECT,
                tenant_id=self.identity.tenant_id,
                action="project.update",
                resource_tenant_id=self.identity.tenant_id,
            )
        self.db.rollback()

        row = self.db.execute(
            "SELECT body FROM protected_documents WHERE document_id=?",
            ("doc-before-revoke",),
        ).fetchone()
        self.assertEqual(row[0], "authorized write")


if __name__ == "__main__":
    unittest.main()
