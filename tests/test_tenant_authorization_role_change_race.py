"""Deterministic tenant role-change versus protected-write serialization test."""
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.identity_resolver import resolve_verified_identity
from tools.cloud_gateway.tenant_authorization import TenantAuthorizationDenied
from tools.cloud_gateway.tenant_authorization_service import authorize_verified_tenant_action


ISSUER = "https://issuer.example"
SUBJECT = "oidc-subject-role-race"
NOW = 1


class TenantRoleChangeProtectedWriteRaceTests(unittest.TestCase):
    """Role downgrade is serialized with the transaction that authorizes a write."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "identity.sqlite3"
        self.db = sqlite3.connect(self.path, timeout=5)
        apply_identity_migrations(self.db, now=NOW)
        self.identity = resolve_verified_identity(
            self.db, issuer=ISSUER, subject=SUBJECT, now=NOW + 1
        )
        # A contributor can update tenant projects; a member cannot.
        self.db.execute(
            "UPDATE identity_memberships SET role='contributor' WHERE membership_id=?",
            (self.identity.membership_id,),
        )
        self.db.execute(
            """CREATE TABLE protected_role_documents (
                   document_id TEXT PRIMARY KEY,
                   tenant_id TEXT NOT NULL,
                   actor_principal_id TEXT NOT NULL,
                   body TEXT NOT NULL
               )"""
        )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def test_role_downgrade_waits_for_inflight_write_then_denies_next_update(self):
        # The authorization check and the protected mutation must use the same
        # write transaction. A concurrent downgrade cannot pass its lock until
        # the authorized mutation commits.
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
            """INSERT INTO protected_role_documents(
                   document_id, tenant_id, actor_principal_id, body
               ) VALUES(?,?,?,?)""",
            (
                "role-before-downgrade",
                self.identity.tenant_id,
                principal_id,
                "authorized while contributor",
            ),
        )

        downgrade_attempting = threading.Event()
        lock_contention_confirmed = threading.Event()
        allow_downgrade_retry = threading.Event()

        def downgrade_role():
            # A short, bounded SQLite busy timeout proves that this second
            # connection actually attempted (and was blocked from acquiring)
            # the writer lock held by the protected transaction.
            connection = sqlite3.connect(self.path, timeout=0.1)
            connection.execute("PRAGMA busy_timeout = 100")
            try:
                downgrade_attempting.set()
                try:
                    connection.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError as exc:
                    if "locked" not in str(exc).lower():
                        raise
                    lock_contention_confirmed.set()
                    if not allow_downgrade_retry.wait(timeout=5):
                        raise TimeoutError(
                            "protected write did not release the SQLite writer lock"
                        )
                    connection.execute("BEGIN IMMEDIATE")
                else:
                    raise AssertionError(
                        "role downgrade acquired the writer lock while the "
                        "protected write transaction was still open"
                    )
                cursor = connection.execute(
                    """UPDATE identity_memberships SET role='member'
                       WHERE membership_id=? AND status='active'
                         AND role='contributor'""",
                    (self.identity.membership_id,),
                )
                connection.commit()
                return cursor.rowcount
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=1) as pool:
            downgrade_future = pool.submit(downgrade_role)
            self.assertTrue(downgrade_attempting.wait(timeout=5))
            self.assertTrue(
                lock_contention_confirmed.wait(timeout=5),
                "role downgrade never demonstrated SQLite writer-lock contention",
            )
            self.assertFalse(
                downgrade_future.done(),
                "role downgrade completed before the protected write committed",
            )

            self.db.commit()
            allow_downgrade_retry.set()
            self.assertEqual(downgrade_future.result(timeout=5), 1)

        # A new transaction must resolve the changed role from canonical rows,
        # not reuse the previously authorized contributor context.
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

        role = self.db.execute(
            "SELECT role FROM identity_memberships WHERE membership_id=?",
            (self.identity.membership_id,),
        ).fetchone()[0]
        self.assertEqual(role, "member")
        row = self.db.execute(
            """SELECT tenant_id, actor_principal_id, body
               FROM protected_role_documents
               WHERE document_id=?""",
            ("role-before-downgrade",),
        ).fetchone()
        self.assertEqual(row[0], self.identity.tenant_id)
        self.assertEqual(row[1], self.identity.principal_id)
        self.assertEqual(row[2], "authorized while contributor")


if __name__ == "__main__":
    unittest.main()
