"""Tests for explicit tenant-to-GitHub-repository grants."""
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.tenant_repository_grant_migrations import (
    apply_tenant_repository_grant_migrations,
    validate_tenant_repository_grant_schema,
)
from tools.cloud_gateway.tenant_repository_grant_store import (
    TenantRepositoryGrantConflict,
    TenantRepositoryGrantStore,
    TenantRepositoryGrantUnavailable,
)


class TenantRepositoryGrantStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "identity.sqlite")
        db = sqlite3.connect(self.path)
        try:
            apply_identity_migrations(db, now=1_800_000_000)
            principals = [
                ("11111111-1111-4111-8111-111111111111", "owner@example.test"),
                ("22222222-2222-4222-8222-222222222222", "member-a@example.test"),
                ("33333333-3333-4333-8333-333333333333", "member-b@example.test"),
            ]
            for principal_id, subject in principals:
                db.execute(
                    """INSERT INTO identity_principals
                       (principal_id,issuer,subject,status,created_at,updated_at)
                       VALUES(?,'https://issuer.example',?,'active',?,?)""",
                    (principal_id, subject, 1_800_000_000, 1_800_000_000),
                )
            db.executemany(
                """INSERT INTO identity_tenants
                   (tenant_id,tenant_type,display_name,status,personal_owner_principal_id,created_at)
                   VALUES(?,'organization',?, 'active',NULL,?)""",
                [
                    ("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "Tenant A", 1_800_000_000),
                    ("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "Tenant B", 1_800_000_000),
                ],
            )
            db.executemany(
                """INSERT INTO identity_memberships
                   (membership_id,tenant_id,principal_id,role,status,granted_by_principal_id,created_at)
                   VALUES(?,?,?,'member','active',?,?)""",
                [
                    ("cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                     "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                     "22222222-2222-4222-8222-222222222222",
                     "11111111-1111-4111-8111-111111111111", 1_800_000_000),
                    ("dddddddd-dddd-4ddd-8ddd-dddddddddddd",
                     "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                     "33333333-3333-4333-8333-333333333333",
                     "11111111-1111-4111-8111-111111111111", 1_800_000_000),
                ],
            )
            db.commit()
            apply_tenant_repository_grant_migrations(db, now=1_800_000_001)
        finally:
            db.close()
        self.store = TenantRepositoryGrantStore(self.connect)
        self.owner = "11111111-1111-4111-8111-111111111111"
        self.tenant_a = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        self.tenant_b = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        self.member_a = {
            "identity_version": 2, "role": "member", "issuer": "https://issuer.example",
            "audience": "dcp-dashboard", "subject": "member-a@example.test",
            "principal_id": "22222222-2222-4222-8222-222222222222",
            "tenant_id": self.tenant_a, "membership_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
            "tenant_role": "member",
        }
        self.member_b = {
            **self.member_a, "subject": "member-b@example.test",
            "principal_id": "33333333-3333-4333-8333-333333333333",
            "tenant_id": self.tenant_b, "membership_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        }

    def tearDown(self):
        self.temp.cleanup()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def grant(self, tenant_id=None, repository="octo/private", installation_id=77):
        return self.store.grant(
            tenant_id=tenant_id or self.tenant_a,
            repository=repository,
            installation_id=installation_id,
            actor_principal_id=self.owner,
            actor_platform_role="owner",
            now=1_800_000_002,
        )

    def test_explicit_migration_is_validated_and_idempotent(self):
        db = self.connect()
        try:
            self.assertIsNone(validate_tenant_repository_grant_schema(db))
            self.assertEqual(apply_tenant_repository_grant_migrations(db, now=1_800_000_003), 1)
        finally:
            db.close()

    def test_missing_migration_fails_closed_without_creating_schema(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "identity.sqlite")
            db = sqlite3.connect(path)
            apply_identity_migrations(db, now=1_800_000_000)
            db.close()
            def factory():
                connection = sqlite3.connect(path)
                connection.row_factory = sqlite3.Row
                return connection
            with self.assertRaises(TenantRepositoryGrantUnavailable):
                TenantRepositoryGrantStore(factory)
            check = sqlite3.connect(path)
            try:
                self.assertIsNone(check.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tenant_repository_grant_events'"
                ).fetchone())
            finally:
                check.close()

    def test_grant_is_tenant_and_installation_scoped(self):
        event = self.grant()
        self.assertEqual(event["action"], "grant")
        self.assertTrue(self.store.is_granted(self.member_a, "Octo/Private", 77))
        self.assertFalse(self.store.is_granted(self.member_b, "octo/private", 77))
        self.assertFalse(self.store.is_granted(self.member_a, "octo/private", 78))
        self.assertEqual(
            self.store.list_active_for_tenant(self.tenant_a, installation_id=77)[0]["grant_id"],
            event["grant_id"],
        )
        self.assertEqual(self.store.list_active_for_tenant(self.tenant_b, installation_id=77), [])

    def test_grant_requires_platform_owner_and_current_active_tenant_actor(self):
        with self.assertRaises(TenantRepositoryGrantConflict):
            self.store.grant(
                tenant_id=self.tenant_a, repository="octo/private", installation_id=77,
                actor_principal_id=self.owner, actor_platform_role="member", now=100,
            )
        with self.assertRaises(TenantRepositoryGrantConflict):
            self.store.grant(
                tenant_id=self.tenant_a, repository="octo/private", installation_id=77,
                actor_principal_id="99999999-9999-4999-8999-999999999999",
                actor_platform_role="owner", now=100,
            )

    def test_viewer_and_revoked_membership_cannot_use_an_active_grant(self):
        self.grant()
        viewer = dict(self.member_a, tenant_role="viewer")
        self.assertFalse(self.store.is_granted(viewer, "octo/private", 77))
        db = self.connect()
        try:
            db.execute(
                "UPDATE identity_memberships SET status='revoked',revoked_at=? WHERE membership_id=?",
                (1_800_000_004, self.member_a["membership_id"]),
            )
        finally:
            db.close()
        self.assertFalse(self.store.is_granted(self.member_a, "octo/private", 77))

    def test_revocation_is_append_only_and_immediately_removes_authority(self):
        grant = self.grant()
        revoked = self.store.revoke(
            tenant_id=self.tenant_a, grant_id=grant["grant_id"], installation_id=77,
            actor_principal_id=self.owner, actor_platform_role="owner", now=1_800_000_003,
        )
        self.assertEqual(revoked["action"], "revoke")
        self.assertFalse(self.store.is_granted(self.member_a, "octo/private", 77))
        with self.assertRaises(TenantRepositoryGrantConflict):
            self.store.revoke(
                tenant_id=self.tenant_a, grant_id=grant["grant_id"], installation_id=77,
                actor_principal_id=self.owner, actor_platform_role="owner", now=1_800_000_004,
            )

    def test_duplicate_grant_conflicts_and_case_is_canonicalized(self):
        self.grant(repository="Octo/Private")
        with self.assertRaises(TenantRepositoryGrantConflict):
            self.grant(repository="octo/private")
    
    def test_hash_chain_detects_direct_database_tampering_and_triggers_reject_mutation(self):
        self.grant()
        db = self.connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE tenant_repository_grant_events SET repository='octo/changed'")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM tenant_repository_grant_events")
            db.execute("DROP TRIGGER tenant_repository_grant_no_update")
            db.execute("UPDATE tenant_repository_grant_events SET repository='octo/changed'")
            db.execute("""
                CREATE TRIGGER tenant_repository_grant_no_update
                BEFORE UPDATE ON tenant_repository_grant_events
                BEGIN SELECT RAISE(ABORT, 'tenant repository grant events are append-only'); END
            """)
        finally:
            db.close()
        with self.assertRaises(TenantRepositoryGrantUnavailable):
            self.store.verify_chain()

    def test_concurrent_duplicate_grants_are_serialized(self):
        barrier = threading.Barrier(8)
        outcomes = []
        lock = threading.Lock()
        def worker():
            barrier.wait()
            try:
                result = self.grant()
                value = ("success", result["grant_id"])
            except TenantRepositoryGrantConflict:
                value = ("conflict", None)
            with lock:
                outcomes.append(value)
        threads = [threading.Thread(target=worker) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertEqual(sum(kind == "success" for kind, _ in outcomes), 1)
        self.assertEqual(sum(kind == "conflict" for kind, _ in outcomes), 7)


if __name__ == "__main__":
    unittest.main()
