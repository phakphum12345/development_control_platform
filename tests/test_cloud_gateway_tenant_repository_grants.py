"""Synthetic SQLite tests for tenant repository grant lifecycle and fencing."""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from pathlib import Path

from tools.cloud_gateway.authorization_audit_migrations import apply_authorization_audit_migrations
from tools.cloud_gateway.authorization_audit_store import AuthorizationAuditStore, AuthorizationAuditUnavailable
from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.tenant_repository_grant_migrations import (
    MIGRATION_TABLE,
    _CHECKSUM_V1,
    _CHECKSUM_V2,
    _CHECKSUM_V3,
    _LEDGER_SQL,
    _MIGRATION_V1_STATEMENTS,
    _MIGRATION_V2_STATEMENTS,
    TenantRepositoryGrantMigrationError,
    apply_tenant_repository_grant_migrations,
    validate_tenant_repository_grant_schema,
)
from tools.cloud_gateway.tenant_repository_grants import (
    TenantRepositoryGrantConflict,
    TenantRepositoryGrantDenied,
    TenantRepositoryGrantError,
    TenantRepositoryGrantStore,
)


NOW = 1_800_000_000
ISSUER = "https://issuer.example"
AUDIENCE = "dcp-dashboard"
SUBJECT = "subject-a"
PRINCIPAL = "11111111-1111-4111-8111-111111111111"
TENANT = "22222222-2222-4222-8222-222222222222"
MEMBERSHIP = "33333333-3333-4333-8333-333333333333"
INSTALLATION_ID = 12345
REPOSITORY_ID = 67890
REPOSITORY = "acme/mobile-app"


class TenantRepositoryGrantStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "identity.sqlite")
        db = sqlite3.connect(self.path)
        try:
            apply_identity_migrations(db, now=NOW)
            db.execute(
                """INSERT INTO identity_principals
                   (principal_id,issuer,subject,status,created_at,updated_at)
                   VALUES(?,?,?,'active',?,?)""",
                (PRINCIPAL, ISSUER, SUBJECT, NOW, NOW),
            )
            db.execute(
                """INSERT INTO identity_tenants
                   (tenant_id,tenant_type,display_name,status,personal_owner_principal_id,created_at)
                   VALUES(?,'personal','Tenant A','active',?,?)""",
                (TENANT, PRINCIPAL, NOW),
            )
            db.execute(
                """INSERT INTO identity_memberships
                   (membership_id,tenant_id,principal_id,role,status,created_at)
                   VALUES(?,?,?,'tenant_admin','active',?)""",
                (MEMBERSHIP, TENANT, PRINCIPAL, NOW),
            )
            db.commit()
            apply_authorization_audit_migrations(db, now=NOW + 1)
            apply_tenant_repository_grant_migrations(db, now=NOW + 2)
        finally:
            db.close()
        self.audit = AuthorizationAuditStore(self.connect)
        self.store = TenantRepositoryGrantStore(self.connect, self.audit)

    def tearDown(self):
        self.temp.cleanup()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=5000")
        return db

    def grant(self, **changes):
        values = {
            "verified_issuer": ISSUER,
            "verified_subject": SUBJECT,
            "verified_audience": AUDIENCE,
            "tenant_id": TENANT,
            "installation_id": INSTALLATION_ID,
            "repository_id": REPOSITORY_ID,
            "repository_full_name": REPOSITORY,
            "actions": ["jobs.submit"],
            "platform_repository_verified": True,
            "now": NOW + 10,
        }
        values.update(changes)
        return self.store.grant_repository(**values)

    def reserve(self, **changes):
        values = {
            "verified_issuer": ISSUER,
            "verified_subject": SUBJECT,
            "verified_audience": AUDIENCE,
            "tenant_id": TENANT,
            "installation_id": INSTALLATION_ID,
            "repository_id": REPOSITORY_ID,
            "action": "jobs.submit",
            "platform_repository_verified": True,
            "now": NOW + 20,
        }
        values.update(changes)
        return self.store.reserve_submission(**values)

    def revoke(self, grant_id, **changes):
        values = {
            "verified_issuer": ISSUER,
            "verified_subject": SUBJECT,
            "verified_audience": AUDIENCE,
            "tenant_id": TENANT,
            "grant_id": grant_id,
            "reason": "tenant_admin_requested",
            "now": NOW + 30,
        }
        values.update(changes)
        return self.store.revoke_repository(**values)

    def test_explicit_grant_migration_is_validated_and_idempotent(self):
        db = self.connect()
        try:
            self.assertEqual(validate_tenant_repository_grant_schema(db), 3)
            self.assertEqual(
                apply_tenant_repository_grant_migrations(db, now=NOW + 3), 3
            )
            self.assertEqual(validate_tenant_repository_grant_schema(db), 3)
        finally:
            db.close()

    def test_explicit_v1_extension_is_upgraded_additively_to_v3(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "identity.sqlite")
            db = sqlite3.connect(path)
            try:
                apply_identity_migrations(db, now=NOW)
                apply_authorization_audit_migrations(db, now=NOW + 1)
                db.execute(_LEDGER_SQL)
                for statement in _MIGRATION_V1_STATEMENTS:
                    db.execute(statement)
                db.execute(
                    f"INSERT INTO {MIGRATION_TABLE}(version,checksum,applied_at) VALUES(1,?,?)",
                    (_CHECKSUM_V1, NOW + 2),
                )
                db.commit()
                self.assertEqual(
                    validate_tenant_repository_grant_schema(db, require_latest=False), 1
                )
                with self.assertRaises(TenantRepositoryGrantMigrationError):
                    validate_tenant_repository_grant_schema(db)
                self.assertEqual(
                    apply_tenant_repository_grant_migrations(db, now=NOW + 3), 3
                )
                self.assertEqual(validate_tenant_repository_grant_schema(db), 3)
                columns = {
                    row[1] for row in db.execute(
                        "PRAGMA table_info(tenant_repository_grant_reservations)"
                    )
                }
                self.assertTrue({
                    "reserved_by_principal_id", "reserved_issuer", "reserved_audience",
                    "submission_intent_id",
                }.issubset(columns))
                self.assertEqual(
                    db.execute(
                        f"SELECT version,checksum FROM {MIGRATION_TABLE} ORDER BY version"
                    ).fetchall(),
                    [
                        (1, _CHECKSUM_V1),
                        (2, _CHECKSUM_V2),
                        (3, _CHECKSUM_V3),
                    ],
                )
            finally:
                db.close()

    def test_explicit_v2_extension_is_upgraded_additively_to_v3(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "identity.sqlite")
            db = sqlite3.connect(path)
            try:
                apply_identity_migrations(db, now=NOW)
                apply_authorization_audit_migrations(db, now=NOW + 1)
                db.execute(_LEDGER_SQL)
                for statement in _MIGRATION_V1_STATEMENTS:
                    db.execute(statement)
                db.execute(
                    f"INSERT INTO {MIGRATION_TABLE}(version,checksum,applied_at) VALUES(1,?,?)",
                    (_CHECKSUM_V1, NOW + 2),
                )
                for statement in _MIGRATION_V2_STATEMENTS:
                    db.execute(statement)
                db.execute(
                    f"INSERT INTO {MIGRATION_TABLE}(version,checksum,applied_at) VALUES(2,?,?)",
                    (_CHECKSUM_V2, NOW + 3),
                )
                db.execute(
                    """INSERT INTO identity_principals
                       (principal_id,issuer,subject,status,created_at,updated_at)
                       VALUES(?,?,?,'active',?,?)""",
                    (PRINCIPAL, ISSUER, SUBJECT, NOW, NOW),
                )
                db.execute(
                    """INSERT INTO identity_tenants
                       (tenant_id,tenant_type,display_name,status,personal_owner_principal_id,created_at)
                       VALUES(?,'personal','Tenant A','active',?,?)""",
                    (TENANT, PRINCIPAL, NOW),
                )
                db.execute(
                    """INSERT INTO identity_memberships
                       (membership_id,tenant_id,principal_id,role,status,created_at)
                       VALUES(?,?,?,'tenant_admin','active',?)""",
                    (MEMBERSHIP, TENANT, PRINCIPAL, NOW),
                )
                db.execute(
                    """INSERT INTO tenant_repository_grants
                       (grant_id,tenant_id,installation_id,repository_id,repository_full_name,
                        actions_json,status,grant_version,granted_by_principal_id,created_at)
                       VALUES(?,?,?,?,?,'["jobs.submit"]','active',1,?,?)""",
                    ("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", TENANT, INSTALLATION_ID,
                     REPOSITORY_ID, REPOSITORY, PRINCIPAL, NOW + 10),
                )
                db.execute(
                    """INSERT INTO tenant_repository_grant_reservations
                       (reservation_id,grant_id,tenant_id,installation_id,repository_id,
                        action,grant_version,created_at,expires_at,status,finished_at,
                        reserved_by_principal_id,reserved_issuer,reserved_audience)
                       VALUES(?,?,?,?,?,'jobs.submit',1,?,?,'reserved',NULL,?,?,?)""",
                    ("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                     "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", TENANT,
                     INSTALLATION_ID, REPOSITORY_ID, NOW + 20, NOW + 320,
                     PRINCIPAL, ISSUER, AUDIENCE),
                )
                db.commit()
                self.assertEqual(
                    validate_tenant_repository_grant_schema(db, require_latest=False), 2
                )
                with self.assertRaises(TenantRepositoryGrantMigrationError):
                    validate_tenant_repository_grant_schema(db)
                self.assertEqual(
                    apply_tenant_repository_grant_migrations(db, now=NOW + 4), 3
                )
                self.assertEqual(validate_tenant_repository_grant_schema(db), 3)
                objects = {
                    (row[0], row[1]) for row in db.execute(
                        "SELECT type,name FROM sqlite_master WHERE type IN ('table','index')"
                    )
                }
                self.assertIn(("table", "tenant_repository_submission_intents"), objects)
                self.assertIn(("index", "tenant_repository_submission_intents_expiry"), objects)
                self.assertIn(("index", "tenant_repository_grant_reservations_intent"), objects)
                old_grant = db.execute(
                    "SELECT grant_id,tenant_id,repository_id,status FROM tenant_repository_grants"
                ).fetchone()
                old_reservation = db.execute(
                    """SELECT reservation_id,grant_id,status,submission_intent_id
                       FROM tenant_repository_grant_reservations"""
                ).fetchone()
                self.assertEqual(tuple(old_grant), (
                    "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", TENANT, REPOSITORY_ID, "active"
                ))
                self.assertEqual(tuple(old_reservation), (
                    "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                    "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                    "reserved",
                    None,
                ))
            finally:
                db.close()

    def test_missing_grant_migration_fails_closed_without_creating_tables(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "identity.sqlite")
            db = sqlite3.connect(path)
            apply_identity_migrations(db, now=NOW)
            apply_authorization_audit_migrations(db, now=NOW + 1)
            db.close()

            def factory():
                connection = sqlite3.connect(path, timeout=5, isolation_level=None)
                connection.row_factory = sqlite3.Row
                return connection

            audit = AuthorizationAuditStore(factory)
            with self.assertRaises(TenantRepositoryGrantError):
                TenantRepositoryGrantStore(factory, audit)
            check = sqlite3.connect(path)
            try:
                self.assertIsNone(check.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tenant_repository_grants'"
                ).fetchone())
            finally:
                check.close()

    def test_tenant_admin_can_grant_and_read_exact_repository_identity(self):
        grant = self.grant()
        self.assertEqual(grant["tenant_id"], TENANT)
        self.assertEqual(grant["installation_id"], INSTALLATION_ID)
        self.assertEqual(grant["repository_id"], REPOSITORY_ID)
        self.assertEqual(grant["repository_full_name"], REPOSITORY)
        self.assertEqual(grant["actions"], ["jobs.submit"])
        self.assertEqual(grant["status"], "active")
        self.assertEqual(grant["grant_version"], 1)
        listed = self.store.list_for_tenant(
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
            verified_audience=AUDIENCE,
            tenant_id=TENANT,
            now=NOW + 11,
        )
        self.assertEqual([row["grant_id"] for row in listed], [grant["grant_id"]])
        events = self.audit.list_for_tenant(TENANT, limit=10)
        self.assertEqual(
            [event["action"] for event in events],
            ["repositories.read", "repositories.grant"],
        )

    def test_grant_creation_is_idempotent_for_the_same_scope(self):
        first = self.grant()
        second = self.grant()
        self.assertEqual(second["grant_id"], first["grant_id"])
        self.assertEqual(second["grant_version"], first["grant_version"])
        db = self.connect()
        try:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM tenant_repository_grants WHERE status='active'"
            ).fetchone()[0], 1)
        finally:
            db.close()
        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["reason_code"], "grant.already_active")

    def test_member_cannot_grant_and_denial_is_durable(self):
        db = self.connect()
        db.execute(
            "UPDATE identity_memberships SET role='member' WHERE membership_id=?",
            (MEMBERSHIP,),
        )
        db.close()
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.grant()
        check = self.connect()
        try:
            self.assertEqual(check.execute(
                "SELECT COUNT(*) FROM tenant_repository_grants"
            ).fetchone()[0], 0)
        finally:
            check.close()
        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "capability.denied")

    def test_platform_installation_access_alone_does_not_create_a_tenant_grant(self):
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.grant(platform_repository_verified=False)
        db = self.connect()
        try:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM tenant_repository_grants"
            ).fetchone()[0], 0)
        finally:
            db.close()
        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "platform.repository_unavailable")

    def test_submission_requires_exact_tenant_installation_and_repository_grant(self):
        self.grant()
        reservation = self.reserve()
        self.assertEqual(reservation["grant_id"], self.store.list_for_tenant(
            verified_issuer=ISSUER, verified_subject=SUBJECT,
            verified_audience=AUDIENCE, tenant_id=TENANT, now=NOW + 21
        )[0]["grant_id"])
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.reserve(installation_id=INSTALLATION_ID + 1)
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.reserve(repository_id=REPOSITORY_ID + 1)
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.reserve(tenant_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        self.store.finish_submission(
            reservation_id=reservation["reservation_id"],
            now=NOW + 22, completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )

    def test_repository_rename_keeps_immutable_repository_id_binding(self):
        self.grant(repository_full_name="acme/renamed-mobile-app")
        reservation = self.reserve()
        self.assertEqual(reservation["repository_id"], REPOSITORY_ID)
        self.assertEqual(reservation["installation_id"], INSTALLATION_ID)
        self.store.finish_submission(
            reservation_id=reservation["reservation_id"],
            now=NOW + 22, completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )

    def test_revoke_is_serialized_behind_an_active_submission_reservation(self):
        grant = self.grant()
        reservation = self.reserve()
        with self.assertRaises(TenantRepositoryGrantConflict):
            self.revoke(grant["grant_id"])
        self.assertEqual(
            self.audit.list_for_tenant(TENANT, limit=1)[0]["reason_code"],
            "grant.reservation_active",
        )
        self.store.finish_submission(
            reservation_id=reservation["reservation_id"],
            now=NOW + 25, completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        revoked = self.revoke(grant["grant_id"], now=NOW + 31)
        self.assertEqual(revoked["status"], "revoked")
        self.assertEqual(revoked["grant_version"], 2)
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.reserve(now=NOW + 32)

    def test_revoke_operation_is_idempotent(self):
        grant = self.grant()
        first = self.revoke(grant["grant_id"])
        second = self.revoke(grant["grant_id"], now=NOW + 31)
        self.assertEqual(first["status"], "revoked")
        self.assertEqual(second["status"], "revoked")
        self.assertEqual(first["grant_version"], second["grant_version"])
        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["reason_code"], "grant.already_revoked")

    def test_revoke_vs_submission_reservation_race_is_serialized(self):
        grant = self.grant()
        barrier = Barrier(2)

        def reserve():
            barrier.wait(timeout=5)
            try:
                return ("reserved", self.reserve(now=NOW + 40))
            except TenantRepositoryGrantDenied:
                return ("denied", None)

        def revoke():
            barrier.wait(timeout=5)
            try:
                return ("revoked", self.revoke(grant["grant_id"], now=NOW + 40))
            except TenantRepositoryGrantConflict:
                return ("conflict", None)

        with ThreadPoolExecutor(max_workers=2) as pool:
            reserve_future = pool.submit(reserve)
            revoke_future = pool.submit(revoke)
            reserve_result = reserve_future.result(timeout=10)
            revoke_result = revoke_future.result(timeout=10)

        self.assertIn(reserve_result[0], {"reserved", "denied"})
        self.assertIn(revoke_result[0], {"revoked", "conflict"})
        db = self.connect()
        try:
            current = db.execute(
                "SELECT status FROM tenant_repository_grants WHERE grant_id=?",
                (grant["grant_id"],),
            ).fetchone()
            active_reservations = db.execute(
                """SELECT COUNT(*) FROM tenant_repository_grant_reservations
                   WHERE grant_id=? AND status='reserved' AND expires_at>?""",
                (grant["grant_id"], NOW + 40),
            ).fetchone()[0]
        finally:
            db.close()

        if reserve_result[0] == "reserved":
            self.assertEqual(revoke_result[0], "conflict")
            self.assertEqual(current["status"], "active")
            self.assertEqual(active_reservations, 1)
        else:
            self.assertEqual(revoke_result[0], "revoked")
            self.assertEqual(current["status"], "revoked")
            self.assertEqual(active_reservations, 0)

    def test_grant_persists_across_store_reconstruction(self):
        grant = self.grant()
        reopened = TenantRepositoryGrantStore(self.connect, self.audit)
        listed = reopened.list_for_tenant(
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
            verified_audience=AUDIENCE,
            tenant_id=TENANT,
            now=NOW + 11,
        )
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["grant_id"], grant["grant_id"])
        self.assertEqual(listed[0]["grant_version"], grant["grant_version"])

    def test_expired_grant_and_expired_reservation_fail_closed(self):
        grant = self.grant(expires_at=NOW + 15)
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.reserve(now=NOW + 20)
        self.assertEqual(grant["status"], "active")
        new_grant = self.grant(now=NOW + 21, expires_at=NOW + 100)
        reservation = self.reserve(now=NOW + 22)
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.store.finish_submission(
                reservation_id=reservation["reservation_id"],
                now=reservation["expires_at"] + 1,
                completed=True,
                verified_issuer=ISSUER,
                verified_subject=SUBJECT,
            )
        revoked = self.revoke(new_grant["grant_id"], now=reservation["expires_at"] + 2)
        self.assertEqual(revoked["status"], "revoked")

    def test_audit_store_outage_rolls_back_grant_mutation(self):
        class BrokenAudit:
            def append_decision(self, **kwargs):
                raise AuthorizationAuditUnavailable("simulated audit failure")

        broken = TenantRepositoryGrantStore(self.connect, BrokenAudit())
        with self.assertRaises(AuthorizationAuditUnavailable):
            broken.grant_repository(
                verified_issuer=ISSUER,
                verified_subject=SUBJECT,
                verified_audience=AUDIENCE,
                tenant_id=TENANT,
                installation_id=INSTALLATION_ID,
                repository_id=REPOSITORY_ID,
                repository_full_name=REPOSITORY,
                actions=["jobs.submit"],
                platform_repository_verified=True,
                now=NOW + 10,
            )
        db = self.connect()
        try:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM tenant_repository_grants"
            ).fetchone()[0], 0)
        finally:
            db.close()

    def test_wrong_installation_and_repository_name_are_rejected_at_grant_boundary(self):
        with self.assertRaises(ValueError):
            self.grant(installation_id=0)
        with self.assertRaises(ValueError):
            self.grant(repository_id=True)
        with self.assertRaises(ValueError):
            self.grant(repository_full_name="../repo")
        with self.assertRaises(ValueError):
            self.grant(actions=["jobs.submit", "terminal.execute"])



    def test_first_accepted_submission_releases_all_sibling_reservations(self):
        self.grant()
        digest = "c" * 64
        job_id = "66666666-6666-4666-8666-666666666666"
        first = self.reserve(
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
        )
        sibling = self.reserve(
            now=NOW + 21,
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
        )
        self.assertNotEqual(first["reservation_id"], sibling["reservation_id"])
        accepted = self.store.finish_submission(
            reservation_id=sibling["reservation_id"],
            now=NOW + 22,
            completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        self.assertEqual(accepted["status"], "completed")
        db = self.connect()
        try:
            rows = db.execute(
                """SELECT reservation_id,status,finished_at
                   FROM tenant_repository_grant_reservations
                   WHERE submission_intent_id=? ORDER BY reservation_id""",
                (first["submission_intent_id"],),
            ).fetchall()
            intent = db.execute(
                """SELECT state,accepted_reservation_id
                   FROM tenant_repository_submission_intents WHERE intent_id=?""",
                (first["submission_intent_id"],),
            ).fetchone()
        finally:
            db.close()
        statuses = {row["reservation_id"]: row["status"] for row in rows}
        self.assertEqual(statuses[first["reservation_id"]], "released")
        self.assertEqual(statuses[sibling["reservation_id"]], "completed")
        self.assertEqual(intent["state"], "accepted")
        self.assertEqual(intent["accepted_reservation_id"], sibling["reservation_id"])
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.store.finish_submission(
                reservation_id=first["reservation_id"],
                now=NOW + 23,
                completed=True,
                verified_issuer=ISSUER,
                verified_subject=SUBJECT,
            )
        superseded = self.audit.list_for_tenant(TENANT, limit=10)
        self.assertTrue(any(
            event["reason_code"] == "reservation.superseded_by_acceptance"
            for event in superseded
        ))

    def test_submission_intent_reuses_job_identity_and_records_first_acceptance(self):
        self.grant()
        digest = "a" * 64
        job_id = "44444444-4444-4444-8444-444444444444"
        first = self.reserve(
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
        )
        replay = self.reserve(
            now=NOW + 21,
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
        )
        self.assertEqual(first["submission_intent_id"], replay["submission_intent_id"])
        self.assertEqual(first["submission_job_id"], job_id)
        self.assertEqual(replay["submission_job_id"], job_id)
        self.assertNotEqual(first["reservation_id"], replay["reservation_id"])

        accepted = self.store.finish_submission(
            reservation_id=replay["reservation_id"],
            now=NOW + 22,
            completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        self.assertEqual(accepted["status"], "completed")
        # The winning completion releases any sibling reservation in the
        # same canonical transaction; a late sibling cannot become accepted.
        with self.assertRaises(TenantRepositoryGrantDenied):
            self.store.finish_submission(
                reservation_id=first["reservation_id"],
                now=NOW + 23,
                completed=True,
                verified_issuer=ISSUER,
                verified_subject=SUBJECT,
            )
        db = self.connect()
        try:
            intent = db.execute(
                "SELECT state,job_id,accepted_reservation_id,job_reconciled_at "
                "FROM tenant_repository_submission_intents WHERE intent_id=?",
                (first["submission_intent_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(intent["state"], "accepted")
        self.assertEqual(intent["job_id"], job_id)
        self.assertEqual(intent["accepted_reservation_id"], replay["reservation_id"])
        self.assertIsNone(intent["job_reconciled_at"])

        recovery = self.store.reconcile_pending_submission_intents(now=NOW + 24)
        self.assertEqual(len(recovery), 1)
        self.assertEqual(recovery[0]["state"], "accepted")
        self.assertEqual(recovery[0]["job_id"], job_id)
        self.assertEqual(recovery[0]["reservation_id"], replay["reservation_id"])
        self.store.mark_submission_intent_reconciled(
            intent_id=first["submission_intent_id"], now=NOW + 25
        )
        self.assertEqual(
            self.store.reconcile_pending_submission_intents(now=NOW + 26), []
        )

    def test_accepted_submission_replay_does_not_create_a_reservation_or_block_revoke(self):
        grant = self.grant()
        digest = "d" * 64
        job_id = "77777777-7777-4777-8777-777777777777"
        first = self.reserve(
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
        )
        accepted = self.store.finish_submission(
            reservation_id=first["reservation_id"],
            now=NOW + 22,
            completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        self.assertEqual(accepted["status"], "completed")
        self.store.mark_submission_intent_reconciled(
            intent_id=first["submission_intent_id"], now=NOW + 23
        )

        replay = self.reserve(
            now=NOW + 24,
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
        )
        self.assertTrue(replay["already_accepted"])
        self.assertEqual(replay["reservation_id"], first["reservation_id"])
        self.assertEqual(replay["status"], "completed")
        db = self.connect()
        try:
            rows = db.execute(
                "SELECT reservation_id,status FROM tenant_repository_grant_reservations WHERE submission_intent_id=?",
                (first["submission_intent_id"],),
            ).fetchall()
        finally:
            db.close()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["reservation_id"], first["reservation_id"])
        self.assertEqual(rows[0]["status"], "completed")

        revoked = self.revoke(grant["grant_id"], now=NOW + 25)
        self.assertEqual(revoked["status"], "revoked")
        self.assertTrue(any(
            event["reason_code"] == "idempotency.accepted_replay"
            for event in self.audit.list_for_tenant(TENANT, limit=10)
        ))

    def test_accepted_submission_replay_racing_revoke_never_renews_revocation_fence(self):
        grant = self.grant()
        digest = "e" * 64
        job_id = "88888888-8888-4888-8888-888888888888"
        first = self.reserve(
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
        )
        self.store.finish_submission(
            reservation_id=first["reservation_id"],
            now=NOW + 22,
            completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        self.store.mark_submission_intent_reconciled(
            intent_id=first["submission_intent_id"], now=NOW + 23
        )
        barrier = Barrier(2)

        def replay():
            barrier.wait(timeout=5)
            try:
                return ("accepted", self.reserve(
                    now=NOW + 24,
                    submission_idempotency_digest=digest,
                    submission_job_id=job_id,
                ))
            except TenantRepositoryGrantDenied:
                return ("denied", None)

        def revoke():
            barrier.wait(timeout=5)
            try:
                return ("revoked", self.revoke(grant["grant_id"], now=NOW + 24))
            except TenantRepositoryGrantConflict:
                return ("conflict", None)

        with ThreadPoolExecutor(max_workers=2) as pool:
            replay_future = pool.submit(replay)
            revoke_future = pool.submit(revoke)
            replay_result = replay_future.result(timeout=10)
            revoke_result = revoke_future.result(timeout=10)
        self.assertIn(replay_result[0], {"accepted", "denied"})
        self.assertEqual(revoke_result[0], "revoked")
        db = self.connect()
        try:
            count = db.execute(
                "SELECT COUNT(*) FROM tenant_repository_grant_reservations WHERE submission_intent_id=?",
                (first["submission_intent_id"],),
            ).fetchone()[0]
        finally:
            db.close()
        self.assertEqual(count, 1)

    def test_expired_submission_intent_tombstone_blocks_late_idempotent_replay(self):
        self.grant()
        digest = "b" * 64
        job_id = "55555555-5555-4555-8555-555555555555"
        reservation = self.reserve(
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
            lease_seconds=300,
        )
        intent_expiry = reservation["submission_intent_expires_at"]
        recovered = self.store.reconcile_pending_submission_intents(now=intent_expiry)
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["state"], "expired")
        self.assertEqual(recovered[0]["job_id"], job_id)
        repeated = self.store.reconcile_pending_submission_intents(now=intent_expiry + 1)
        self.assertEqual(repeated, recovered)

        db = self.connect()
        try:
            row = db.execute(
                "SELECT status,finished_at FROM tenant_repository_grant_reservations WHERE reservation_id=?",
                (reservation["reservation_id"],),
            ).fetchone()
            intent = db.execute(
                "SELECT state,finished_at,job_reconciled_at FROM tenant_repository_submission_intents WHERE intent_id=?",
                (reservation["submission_intent_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row["status"], "released")
        self.assertEqual(row["finished_at"], intent_expiry)
        self.assertEqual(intent["state"], "expired")
        self.assertIsNotNone(intent["finished_at"])
        self.assertIsNone(intent["job_reconciled_at"])

        self.store.mark_submission_intent_reconciled(
            intent_id=reservation["submission_intent_id"], now=intent_expiry + 2
        )
        with self.assertRaises(TenantRepositoryGrantConflict):
            self.reserve(
                now=intent_expiry + 3,
                submission_idempotency_digest=digest,
                submission_job_id=job_id,
            )
        db = self.connect()
        try:
            row = db.execute(
                "SELECT COUNT(*) FROM tenant_repository_grant_reservations WHERE submission_intent_id=?",
                (reservation["submission_intent_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row[0], 1)
        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["reason_code"], "idempotency.pending_expired")

    def test_finish_submission_rechecks_membership_after_reservation(self):
        self.grant()
        reservation = self.reserve()

        db = self.connect()
        try:
            db.execute(
                "UPDATE identity_memberships SET status='revoked',revoked_at=? WHERE membership_id=?",
                (NOW + 20, MEMBERSHIP,),
            )
        finally:
            db.close()

        with self.assertRaises(TenantRepositoryGrantDenied):
            self.store.finish_submission(
                reservation_id=reservation["reservation_id"],
                now=NOW + 21,
                completed=True,
                verified_issuer=ISSUER,
                verified_subject=SUBJECT,
            )

        db = self.connect()
        try:
            row = db.execute(
                "SELECT status,finished_at FROM tenant_repository_grant_reservations WHERE reservation_id=?",
                (reservation["reservation_id"],),
            ).fetchone()
            active = db.execute(
                """SELECT COUNT(*) FROM tenant_repository_grant_reservations
                   WHERE grant_id=? AND status='reserved' AND expires_at>?""",
                (reservation["grant_id"], NOW + 21),
            ).fetchone()[0]
        finally:
            db.close()
        self.assertEqual(row["status"], "released")
        self.assertEqual(row["finished_at"], NOW + 21)
        self.assertEqual(active, 0)

        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["action"], "jobs.submit.reservation_finish")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(
            event["reason_code"],
            "reservation.membership_revoked_or_role_changed",
        )
        self.assertEqual(event["details"]["http_status"], 503)
        self.assertEqual(event["actor_principal_id"], PRINCIPAL)

    def test_membership_revocation_winning_submission_finish_race_fences_completion(self):
        self.grant()
        reservation = self.reserve()
        revocation_locked = Event()
        allow_revocation_commit = Event()
        finish_attempting = Event()

        def revoke_membership():
            db = self.connect()
            try:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "UPDATE identity_memberships SET status='revoked',revoked_at=? WHERE membership_id=?",
                    (NOW + 20, MEMBERSHIP,),
                )
                revocation_locked.set()
                if not finish_attempting.wait(timeout=5):
                    raise TimeoutError("submission finish did not start")
                if not allow_revocation_commit.wait(timeout=5):
                    raise TimeoutError("test did not release membership revocation")
                db.commit()
            finally:
                db.close()

        def finish():
            finish_attempting.set()
            try:
                return self.store.finish_submission(
                    reservation_id=reservation["reservation_id"],
                    now=NOW + 21,
                    completed=True,
                    verified_issuer=ISSUER,
                    verified_subject=SUBJECT,
                )
            except TenantRepositoryGrantDenied:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            revoke_future = pool.submit(revoke_membership)
            self.assertTrue(revocation_locked.wait(timeout=5))
            finish_future = pool.submit(finish)
            self.assertTrue(finish_attempting.wait(timeout=5))
            allow_revocation_commit.set()
            revoke_future.result(timeout=10)
            result = finish_future.result(timeout=10)

        self.assertIsNone(result)
        db = self.connect()
        try:
            row = db.execute(
                "SELECT status,finished_at FROM tenant_repository_grant_reservations WHERE reservation_id=?",
                (reservation["reservation_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row["status"], "released")
        self.assertEqual(row["finished_at"], NOW + 21)
        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(
            event["reason_code"],
            "reservation.membership_revoked_or_role_changed",
        )

    def test_reservation_completion_and_release_are_audited_with_the_verified_actor(self):
        self.grant()
        completed = self.reserve()
        completed_row = self.store.finish_submission(
            reservation_id=completed["reservation_id"],
            now=NOW + 21,
            completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        self.assertEqual(completed_row["status"], "completed")
        self.assertEqual(completed_row["reserved_by_principal_id"], PRINCIPAL)
        self.assertEqual(completed_row["reserved_issuer"], ISSUER)
        self.assertEqual(completed_row["reserved_audience"], AUDIENCE)
        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["action"], "jobs.submit.reservation_finish")
        self.assertEqual(event["decision"], "allow")
        self.assertEqual(event["reason_code"], "reservation.completed")
        self.assertEqual(event["actor_principal_id"], PRINCIPAL)

        # A separately reserved request that is abandoned records a durable release.
        released = self.reserve(now=NOW + 22)
        released_row = self.store.finish_submission(
            reservation_id=released["reservation_id"],
            now=NOW + 23,
            completed=False,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        self.assertEqual(released_row["status"], "released")
        event = self.audit.list_for_tenant(TENANT, limit=1)[0]
        self.assertEqual(event["action"], "jobs.submit.reservation_finish")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "reservation.released")
        self.assertEqual(event["actor_principal_id"], PRINCIPAL)

    def test_reservation_finish_audit_outage_rolls_back_completion_and_release(self):
        self.grant()
        reservation = self.reserve()
        original = self.audit.append_decision
        self.audit.append_decision = lambda **kwargs: (_ for _ in ()).throw(
            AuthorizationAuditUnavailable("simulated reservation audit outage")
        )
        try:
            with self.assertRaises(AuthorizationAuditUnavailable):
                self.store.finish_submission(
                    reservation_id=reservation["reservation_id"],
                    now=NOW + 21,
                    completed=True,
                    verified_issuer=ISSUER,
                    verified_subject=SUBJECT,
                )
        finally:
            self.audit.append_decision = original

        db = self.connect()
        try:
            row = db.execute(
                "SELECT status,finished_at FROM tenant_repository_grant_reservations WHERE reservation_id=?",
                (reservation["reservation_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row["status"], "reserved")
        self.assertIsNone(row["finished_at"])

    def test_reservation_actor_provenance_and_version_fencing_survive_store_reconstruction(self):
        grant = self.grant()
        reservation = self.reserve()
        reopened = TenantRepositoryGrantStore(self.connect, self.audit)
        db = self.connect()
        try:
            row = db.execute(
                "SELECT reserved_by_principal_id,reserved_issuer,reserved_audience,grant_version "
                "FROM tenant_repository_grant_reservations WHERE reservation_id=?",
                (reservation["reservation_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row["reserved_by_principal_id"], PRINCIPAL)
        self.assertEqual(row["reserved_issuer"], ISSUER)
        self.assertEqual(row["reserved_audience"], AUDIENCE)
        self.assertEqual(row["grant_version"], grant["grant_version"])

        with self.assertRaises(TenantRepositoryGrantConflict):
            reopened.revoke_repository(
                verified_issuer=ISSUER,
                verified_subject=SUBJECT,
                verified_audience=AUDIENCE,
                tenant_id=TENANT,
                grant_id=grant["grant_id"],
                reason="tenant_admin_requested",
                now=NOW + 22,
            )
        completed = reopened.finish_submission(
            reservation_id=reservation["reservation_id"],
            now=NOW + 23,
            completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        self.assertEqual(completed["status"], "completed")
        revoked = reopened.revoke_repository(
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
            verified_audience=AUDIENCE,
            tenant_id=TENANT,
            grant_id=grant["grant_id"],
            reason="tenant_admin_requested",
            now=NOW + 24,
        )
        self.assertEqual(revoked["status"], "revoked")
        self.assertEqual(revoked["grant_version"], grant["grant_version"] + 1)


if __name__ == "__main__":
    unittest.main()
