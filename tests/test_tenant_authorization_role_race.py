"""Deterministic concurrency tests for tenant role changes vs protected writes."""
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from pathlib import Path

from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.identity_resolver import resolve_verified_identity
from tools.cloud_gateway.tenant_authorization import TenantAuthorizationDenied
from tools.cloud_gateway.tenant_authorization_service import authorize_verified_tenant_action


ISSUER = "https://issuer.example"
SUBJECT = "oidc-role-race-subject"


class TenantRoleChangeRaceTests(unittest.TestCase):
    """A role downgrade serializes behind an already-authorized protected write."""

    def setUp(self):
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

    def test_role_downgrade_waits_for_inflight_write_then_denies_next_mutation(self):
        # The write and its live membership authorization share one writer transaction.
        self.db.execute("BEGIN IMMEDIATE")
        principal_id = authorize_verified_tenant_action(
            self.db,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
            tenant_id=self.identity.tenant_id,
            action="project.update",
            resource_tenant_id=self.identity.tenant_id,
        )
        self.assertEqual(principal_id, self.identity.principal_id)
        self.db.execute(
            "INSERT INTO protected_documents(document_id,tenant_id,body) VALUES(?,?,?)",
            ("doc-before-role-change", self.identity.tenant_id, "authorized before downgrade"),
        )

        role_change_attempting = threading.Event()

        def attempt_downgrade_while_write_is_open():
            # A short SQLite busy timeout makes lock contention observable rather
            # than treating a merely-unscheduled worker as proof of serialization.
            connection = sqlite3.connect(self.path, timeout=0.2)
            try:
                role_change_attempting.set()
                connection.execute("BEGIN IMMEDIATE")
                cursor = connection.execute(
                    "UPDATE identity_memberships SET role='viewer' WHERE membership_id=? AND status='active' AND role='tenant_admin'",
                    (self.identity.membership_id,),
                )
                connection.commit()
                return cursor.rowcount
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=1) as pool:
            change_future = pool.submit(attempt_downgrade_while_write_is_open)
            self.assertTrue(role_change_attempting.wait(timeout=5))
            # The worker must actually hit SQLite's lock timeout while the
            # authorized protected write still owns the writer transaction.
            with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                change_future.result(timeout=3)

        self.db.commit()
        # Once the protected write commits, the same role change can proceed.
        with sqlite3.connect(self.path, timeout=5) as connection:
            cursor = connection.execute(
                "UPDATE identity_memberships SET role='viewer' WHERE membership_id=? AND status='active' AND role='tenant_admin'",
                (self.identity.membership_id,),
            )
            connection.commit()
        self.assertEqual(cursor.rowcount, 1)

        role = self.db.execute(
            "SELECT role FROM identity_memberships WHERE membership_id=?",
            (self.identity.membership_id,),
        ).fetchone()[0]
        self.assertEqual(role, "viewer")

        # A fresh transaction must resolve the downgraded role and deny mutation.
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
            ("doc-before-role-change",),
        ).fetchone()
        self.assertEqual(row[0], "authorized before downgrade")


if __name__ == "__main__":
    unittest.main()
