"""Tests for the explicit, append-only authorization audit ledger."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.cloud_gateway.authorization_audit_migrations import (
    apply_authorization_audit_migrations,
    validate_authorization_audit_schema,
)
from tools.cloud_gateway.authorization_audit_store import (
    AuthorizationAuditStore,
    AuthorizationAuditUnavailable,
)
from tools.cloud_gateway.identity_migrations import apply_identity_migrations


class AuthorizationAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "identity.sqlite")
        db = sqlite3.connect(self.path)
        try:
            apply_identity_migrations(db, now=1_800_000_000)
            db.execute(
                """INSERT INTO identity_principals
                   (principal_id,issuer,subject,status,created_at,updated_at)
                   VALUES(?,?,?,'active',?,?)""",
                ("11111111-1111-4111-8111-111111111111", "https://issuer.example", "subject-a",
                 1_800_000_000, 1_800_000_000),
            )
            db.execute(
                """INSERT INTO identity_tenants
                   (tenant_id,tenant_type,display_name,status,personal_owner_principal_id,created_at)
                   VALUES(?,'personal','Tenant A','active',?,?)""",
                ("22222222-2222-4222-8222-222222222222",
                 "11111111-1111-4111-8111-111111111111", 1_800_000_000),
            )
            db.execute(
                """INSERT INTO identity_memberships
                   (membership_id,tenant_id,principal_id,role,status,created_at)
                   VALUES(?,?,?,'tenant_admin','active',?)""",
                ("33333333-3333-4333-8333-333333333333",
                 "22222222-2222-4222-8222-222222222222",
                 "11111111-1111-4111-8111-111111111111", 1_800_000_000),
            )
            db.commit()
            apply_authorization_audit_migrations(db, now=1_800_000_001)
        finally:
            db.close()
        self.factory = self.connect
        self.store = AuthorizationAuditStore(self.factory)

    def tearDown(self):
        self.temp.cleanup()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def event(self, **overrides):
        values = {
            "actor_kind": "principal",
            "actor_principal_id": "11111111-1111-4111-8111-111111111111",
            "tenant_scope": "tenant",
            "tenant_id": "22222222-2222-4222-8222-222222222222",
            "issuer": "https://issuer.example",
            "audience": "dcp-dashboard",
            "resource_kind": "artifact",
            "resource_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "action": "artifacts.read",
            "decision": "allow",
            "reason_code": "capability.granted",
            "route_template": "/api/artifacts/{artifact_id}/download",
            "http_method": "GET",
            "policy_version": "dcp-authz-v1",
            "request_id": "44444444-4444-4444-8444-444444444444",
            "correlation_id": "55555555-5555-4555-8555-555555555555",
            "occurred_at": 1_800_000_002,
            "details": {"http_status": 200, "membership_role": "tenant_admin",
                        "resource_owner_verified": True, "capability": "artifacts.read"},
        }
        values.update(overrides)
        return values

    def test_explicit_migration_is_validated_and_idempotent(self):
        db = self.connect()
        try:
            self.assertIsNone(validate_authorization_audit_schema(db))
            self.assertEqual(apply_authorization_audit_migrations(db, now=1_800_000_003), 1)
        finally:
            db.close()

    def test_missing_audit_migration_fails_closed_without_creating_schema(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "identity.sqlite")
            db = sqlite3.connect(path)
            apply_identity_migrations(db, now=1_800_000_000)
            db.close()
            def factory():
                connection = sqlite3.connect(path)
                connection.row_factory = sqlite3.Row
                return connection
            with self.assertRaises(AuthorizationAuditUnavailable):
                AuthorizationAuditStore(factory)
            check = sqlite3.connect(path)
            try:
                self.assertIsNone(check.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='authorization_audit_events'"
                ).fetchone())
            finally:
                check.close()

    def test_allow_and_deny_decisions_are_durable_and_tenant_scoped(self):
        allowed = self.store.append_decision(**self.event())
        denied = self.store.append_decision(**self.event(
            decision="deny", reason_code="resource.not_found",
            resource_id="bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            request_id="66666666-6666-4666-8666-666666666666",
            correlation_id="77777777-7777-4777-8777-777777777777",
            details={"http_status": 404, "membership_role": "tenant_admin",
                     "resource_owner_verified": False, "capability": "artifacts.read"},
        ))
        rows = self.store.list_for_tenant("22222222-2222-4222-8222-222222222222")
        self.assertEqual([row["event_id"] for row in rows], [denied["event_id"], allowed["event_id"]])
        self.assertEqual([row["decision"] for row in rows], ["deny", "allow"])
        self.assertEqual(rows[0]["details"]["http_status"], 404)
        self.assertEqual(self.store.verify_chain(), denied["event_hash"])

    def test_append_decision_can_join_caller_transaction(self):
        first = self.event(
            request_id="88888888-8888-4888-8888-888888888888",
            correlation_id="99999999-9999-4999-8999-999999999999",
        )
        db = self.connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            self.store.append_decision(**first, connection=db)
            self.assertTrue(db.in_transaction)
            # The uncommitted audit row is not visible to another connection.
            self.assertEqual(self.store.list_for_tenant(
                "22222222-2222-4222-8222-222222222222", limit=10
            ), [])
            db.rollback()
        finally:
            db.close()
        self.assertEqual(self.store.list_for_tenant(
            "22222222-2222-4222-8222-222222222222", limit=10
        ), [])

        second = self.event(
            request_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            correlation_id="bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        )
        db = self.connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            self.store.append_decision(**second, connection=db)
            self.assertTrue(db.in_transaction)
            db.commit()
        finally:
            db.close()
        rows = self.store.list_for_tenant(
            "22222222-2222-4222-8222-222222222222", limit=10
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["request_id"], second["request_id"])

    def test_platform_and_anonymous_denials_are_attributable_without_forged_tenant(self):
        anonymous = self.store.append_decision(
            actor_kind="anonymous", tenant_scope="unresolved",
            resource_kind="artifact", action="artifacts.read", decision="deny",
            reason_code="session.required", route_template="/api/artifacts/{artifact_id}/download",
            http_method="GET", policy_version="dcp-authz-v1",
            details={"http_status": 401},
        )
        self.assertEqual(anonymous["actor_kind"], "anonymous")
        self.assertIsNone(anonymous["tenant_id"])
        platform = self.store.append_decision(
            actor_kind="service", actor_id="dcp-gateway", tenant_scope="platform",
            resource_kind="infrastructure", action="infrastructure.read", decision="allow",
            reason_code="platform.owner", route_template="/api/infrastructure",
            http_method="GET", policy_version="dcp-authz-v1", details={"http_status": 200},
        )
        self.assertEqual(platform["tenant_scope"], "platform")
        self.assertIsNone(platform["tenant_id"])

    def test_hash_chain_detects_direct_database_tampering(self):
        self.store.append_decision(**self.event())
        db = self.connect()
        try:
            db.execute("DROP TRIGGER authorization_audit_no_update")
            db.execute(
                "UPDATE authorization_audit_events SET reason_code='tampered' WHERE sequence=1"
            )
            db.execute("""
                CREATE TRIGGER authorization_audit_no_update
                BEFORE UPDATE ON authorization_audit_events
                BEGIN SELECT RAISE(ABORT, 'authorization audit events are append-only'); END
            """)
        finally:
            db.close()
        with self.assertRaises(AuthorizationAuditUnavailable):
            self.store.verify_chain()
        with self.assertRaises(AuthorizationAuditUnavailable):
            self.store.append_decision(**self.event(
                request_id="88888888-8888-4888-8888-888888888888",
                correlation_id="99999999-9999-4999-8999-999999999999",
            ))

    def test_append_only_triggers_reject_update_and_delete(self):
        self.store.append_decision(**self.event())
        db = self.connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE authorization_audit_events SET reason_code='x' WHERE sequence=1")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM authorization_audit_events WHERE sequence=1")
        finally:
            db.close()

    def test_invalid_actor_scope_and_unbounded_details_are_rejected(self):
        with self.assertRaises(ValueError):
            self.store.append_decision(**self.event(
                actor_kind="anonymous",
                actor_principal_id="11111111-1111-4111-8111-111111111111",
            ))
        with self.assertRaises(ValueError):
            self.store.append_decision(**self.event(tenant_scope="platform"))
        with self.assertRaises(ValueError):
            self.store.append_decision(**self.event(details={"raw_authorization": "secret"}))
        with self.assertRaises(ValueError):
            self.store.append_decision(**self.event(
                route_template="/api/artifacts/{artifact_id}/download?token=x"
            ))

    def test_worker_denial_accepts_v1_runner_route_and_tenant_scope(self):
        event = self.store.append_decision(
            actor_kind="worker",
            actor_id="tenant-upload-runner",
            tenant_scope="tenant",
            tenant_id="22222222-2222-4222-8222-222222222222",
            resource_kind="job",
            resource_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            action="runner.artifact_upload",
            decision="deny",
            reason_code="tenant.execution_grant_required",
            route_template="/v1/runner/{job_id}/artifacts",
            http_method="POST",
            policy_version="dcp-authz-v1",
            details={
                "http_status": 409,
                "resource_owner_verified": False,
                "capability": "runner.artifact_upload",
            },
        )
        self.assertEqual(event["actor_kind"], "worker")
        self.assertEqual(event["actor_id"], "tenant-upload-runner")
        self.assertEqual(event["tenant_scope"], "tenant")
        self.assertEqual(event["tenant_id"], "22222222-2222-4222-8222-222222222222")
        self.assertEqual(event["route_template"], "/v1/runner/{job_id}/artifacts")
        self.assertEqual(
            self.store.list_for_tenant("22222222-2222-4222-8222-222222222222")[0]["event_id"],
            event["event_id"],
        )

    def test_tenant_cursor_is_bounded_and_other_tenant_is_not_visible(self):
        self.store.append_decision(**self.event())
        self.store.append_decision(**self.event(
            request_id="aaaaaaaa-0000-4000-8000-000000000001",
            correlation_id="aaaaaaaa-0000-4000-8000-000000000002",
        ))
        self.assertEqual(len(self.store.list_for_tenant(
            "22222222-2222-4222-8222-222222222222", limit=1)), 1)
        self.assertEqual(self.store.list_for_tenant(
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"), [])


if __name__ == "__main__":
    unittest.main()
