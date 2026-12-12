"""Durable OIDC edge-session storage and authorization binding tests."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.cloud_gateway.edge_session_migrations import (
    EdgeSessionMigrationError, apply_edge_session_migrations,
)
from tools.cloud_gateway.edge_session_store import EdgeSessionStore, EdgeSessionUnavailable
from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.identity_resolver import resolve_verified_identity
from tools.cloud_gateway.identity_store import open_identity_database

ISSUER = "https://identity.example.test/"
AUDIENCE = "dcp-dashboard"
SUBJECT = "immutable-oidc-subject-123"
NOW = 1_800_000_000


class EdgeSessionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = str(Path(self.temp.name) / "identity.sqlite3")
        db = sqlite3.connect(self.database, isolation_level=None)
        try:
            apply_identity_migrations(db, now=NOW)
            apply_edge_session_migrations(db, now=NOW)
        finally:
            db.close()
        self.connection_factory = lambda: open_identity_database(self.database)
        self.store = EdgeSessionStore(
            self.connection_factory, "edge-session-test", session_ttl=3600,
        )
        with self.connection_factory() as identity_db:
            self.identity = resolve_verified_identity(
                identity_db, issuer=ISSUER, subject=SUBJECT, now=NOW,
            )

    def tearDown(self):
        self.temp.cleanup()

    def create(self, role="member"):
        return self.store.create_session(
            issuer=ISSUER, audience=AUDIENCE, subject=SUBJECT,
            platform_role=role, principal_id=self.identity.principal_id,
            tenant_id=self.identity.tenant_id,
            membership_id=self.identity.membership_id, now=NOW,
        )

    def test_persists_issuer_audience_subject_and_canonical_identity(self):
        session_id, created = self.create("owner")
        loaded = self.store.get_session(session_id, ISSUER, AUDIENCE, SUBJECT, NOW + 1)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["principal_id"], self.identity.principal_id)
        self.assertEqual(loaded["tenant_id"], self.identity.tenant_id)
        self.assertEqual(loaded["membership_id"], self.identity.membership_id)
        self.assertEqual(loaded["platform_role"], "owner")
        self.assertEqual(loaded["tenant_role"], "tenant_admin")
        self.assertEqual(created["expires_at"], NOW + 3600)

    def test_issuer_audience_and_subject_mismatches_are_denied(self):
        session_id, _ = self.create()
        self.assertIsNone(self.store.get_session(session_id, "https://other.example/", AUDIENCE, SUBJECT, NOW + 1))
        self.assertIsNone(self.store.get_session(session_id, ISSUER, "other-audience", SUBJECT, NOW + 1))
        self.assertIsNone(self.store.get_session(session_id, ISSUER, AUDIENCE, "other-subject", NOW + 1))

    def test_expiry_and_revocation_are_enforced(self):
        session_id, _ = self.create()
        self.assertIsNone(self.store.get_session(session_id, ISSUER, AUDIENCE, SUBJECT, NOW + 3600))
        self.assertTrue(self.store.revoke_session(
            session_id, issuer=ISSUER, audience=AUDIENCE, now=NOW + 2,
        ))
        self.assertIsNone(self.store.get_session(session_id, ISSUER, AUDIENCE, SUBJECT, NOW + 3))
        self.assertFalse(self.store.revoke_session(
            session_id, issuer=ISSUER, audience=AUDIENCE, now=NOW + 4,
        ))

    def test_membership_revocation_is_observed_without_session_cache(self):
        session_id, _ = self.create()
        with self.connection_factory() as db:
            db.execute(
                "UPDATE identity_memberships SET status='revoked',revoked_at=? WHERE membership_id=?",
                (NOW + 2, self.identity.membership_id),
            )
        self.assertIsNone(self.store.get_session(session_id, ISSUER, AUDIENCE, SUBJECT, NOW + 3))

    def test_canonical_binding_mismatch_cannot_create_session(self):
        with self.assertRaises(EdgeSessionUnavailable):
            self.store.create_session(
                issuer=ISSUER, audience=AUDIENCE, subject=SUBJECT,
                platform_role="owner", principal_id=self.identity.principal_id,
                tenant_id="not-the-canonical-tenant",
                membership_id=self.identity.membership_id, now=NOW,
            )

    def test_canonical_principal_must_match_exact_verified_issuer_and_subject(self):
        with self.connection_factory() as db:
            other = resolve_verified_identity(
                db, issuer=ISSUER, subject="different-verified-subject", now=NOW + 1,
            )
        with self.assertRaises(EdgeSessionUnavailable):
            self.store.create_session(
                issuer=ISSUER, audience=AUDIENCE, subject=SUBJECT,
                platform_role="owner", principal_id=other.principal_id,
                tenant_id=other.tenant_id, membership_id=other.membership_id,
                now=NOW + 2,
            )

    def test_unmigrated_database_is_not_modified_or_auto_migrated(self):
        missing_schema = str(Path(self.temp.name) / "not-migrated.sqlite3")
        db = sqlite3.connect(missing_schema, isolation_level=None)
        try:
            apply_identity_migrations(db, now=NOW)
        finally:
            db.close()
        with self.assertRaises(EdgeSessionUnavailable):
            EdgeSessionStore(
                lambda: open_identity_database(missing_schema),
                "edge-session-test",
            )
        with sqlite3.connect(missing_schema) as check:
            names = {row[0] for row in check.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
        self.assertNotIn("dcp_edge_sessions", names)
        self.assertNotIn("dcp_edge_session_schema_migrations", names)

    def test_unversioned_edge_session_table_is_not_adopted(self):
        db = sqlite3.connect(self.database, isolation_level=None)
        try:
            db.execute("DROP TABLE dcp_edge_sessions")
            db.execute("DROP TABLE dcp_edge_session_schema_migrations")
            db.execute("CREATE TABLE dcp_edge_sessions(session_hash TEXT PRIMARY KEY)")
            with self.assertRaises(EdgeSessionMigrationError):
                apply_edge_session_migrations(db, now=NOW + 1)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
