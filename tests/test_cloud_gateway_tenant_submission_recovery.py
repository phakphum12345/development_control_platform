"""Cross-store restart and expiry tests for durable tenant submission intents."""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from tools.cloud_gateway.authorization_audit_migrations import apply_authorization_audit_migrations
from tools.cloud_gateway.authorization_audit_store import AuthorizationAuditStore
from tools.cloud_gateway.identity_migrations import apply_identity_migrations
from tools.cloud_gateway.job_control import JobStore, JobOwner
from tools.cloud_gateway.job_ownership import tenant_submission_identity
from tools.cloud_gateway.tenant_repository_grant_migrations import (
    apply_tenant_repository_grant_migrations,
)
from tools.cloud_gateway.tenant_repository_grants import (
    TenantRepositoryGrantConflict,
    TenantRepositoryGrantDenied,
    TenantRepositoryGrantStore,
)

NOW = 1_800_000_000
ISSUER = "https://issuer.example"
SUBJECT = "subject-a"
AUDIENCE = "dcp-dashboard"
PRINCIPAL = "11111111-1111-4111-8111-111111111111"
TENANT = "22222222-2222-4222-8222-222222222222"
MEMBERSHIP = "33333333-3333-4333-8333-333333333333"
INSTALLATION_ID = 12345
REPOSITORY_ID = 67890
REPOSITORY = "acme/mobile-app"
COMMIT_SHA = "a" * 40


class TenantSubmissionRecoveryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.identity_path = str(root / "identity.sqlite")
        self.jobs_path = str(root / "jobs.sqlite")
        db = sqlite3.connect(self.identity_path)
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
        self.audit, self.grants, self.jobs = self._open_stores()
        self.grants.grant_repository(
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
        self.owner = JobOwner.tenant(TENANT, PRINCIPAL)
        self.payload = {
            "source_type": "github",
            "repository": REPOSITORY,
            "commit_sha": COMMIT_SHA,
            "target": "test",
        }

    def tearDown(self):
        self.temp.cleanup()

    def _connect_identity(self):
        db = sqlite3.connect(self.identity_path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=5000")
        return db

    def _open_stores(self):
        audit = AuthorizationAuditStore(self._connect_identity)
        grants = TenantRepositoryGrantStore(self._connect_identity, audit)
        jobs = JobStore(self.jobs_path)
        return audit, grants, jobs

    def _reservation(self, key, now):
        digest, job_id = tenant_submission_identity(self.owner, key)
        reservation = self.grants.reserve_submission(
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
            verified_audience=AUDIENCE,
            tenant_id=TENANT,
            installation_id=INSTALLATION_ID,
            repository_id=REPOSITORY_ID,
            action="jobs.submit",
            platform_repository_verified=True,
            now=now,
            lease_seconds=900,
            submission_idempotency_digest=digest,
            submission_job_id=job_id,
        )
        detail = {
            "actor_principal_id": PRINCIPAL,
            "issuer": ISSUER,
            "audience": AUDIENCE,
            "tenant_id": TENANT,
            "action": "jobs.submit",
            "correlation_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
            "grant_id": reservation["grant_id"],
            "grant_version": reservation["grant_version"],
            "repository_id": reservation["repository_id"],
            "installation_id": reservation["installation_id"],
            "reservation_id": reservation["reservation_id"],
            "reservation_expires_at": reservation["expires_at"],
            "submission_intent_id": reservation["submission_intent_id"],
            "submission_intent_expires_at": reservation["submission_intent_expires_at"],
        }
        return reservation, detail, key

    def _create_pending(self, reservation, detail, key):
        row, created = self.jobs.create(
            self.payload,
            key,
            owner=self.owner,
            job_id=reservation["submission_job_id"],
            initial_state="authorization_pending",
            event_detail=detail,
        )
        if not created:
            self.jobs.record_authorization_reservation(row["id"], self.owner, detail)
        return row

    def test_restart_recovers_committed_reservation_before_job_activation(self):
        reservation, detail, key = self._reservation("restart-recovery-01", NOW + 20)
        pending = self._create_pending(reservation, detail, key)
        self.assertEqual(pending["state"], "authorization_pending")
        completed = self.grants.finish_submission(
            reservation_id=reservation["reservation_id"],
            now=NOW + 21,
            completed=True,
            verified_issuer=ISSUER,
            verified_subject=SUBJECT,
        )
        self.assertEqual(completed["status"], "completed")

        # Simulate process restart after canonical acceptance but before the
        # separate JobStore activation transaction.
        self.audit, self.grants, self.jobs = self._open_stores()
        recovered = self.jobs.reconcile_authorization_pending(
            self.grants, now=NOW + 30, limit=10
        )
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["intent_id"], reservation["submission_intent_id"])
        self.assertEqual(recovered[0]["reservation_id"], reservation["reservation_id"])
        self.assertEqual(recovered[0]["job_state"], "queued")
        self.assertEqual(
            self.jobs.get_for_owner(pending["id"], self.owner)["state"], "queued"
        )
        events = self.jobs.events_for_owner(pending["id"], self.owner)
        self.assertEqual(events[-1]["event"], "authorization_accepted")
        self.assertEqual(events[-1]["detail"]["reservation_id"], reservation["reservation_id"])
        self.assertEqual(
            self.grants.reconcile_pending_submission_intents(now=NOW + 31, limit=10), []
        )

    def test_expiry_tombstone_releases_reservation_and_cancels_only_pending_job(self):
        key = "expiry-recovery-01"
        reservation, detail, _ = self._reservation(key, NOW + 20)
        pending = self._create_pending(reservation, detail, key)
        queued, _ = self.jobs.create(
            self.payload, "already-queued-01", owner=self.owner
        )
        expiry = reservation["submission_intent_expires_at"]

        # Re-open both stores as a new process would after a restart.
        self.audit, self.grants, self.jobs = self._open_stores()
        recovered = self.jobs.reconcile_authorization_pending(
            self.grants, now=expiry, limit=10
        )
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["state"], "expired")
        self.assertEqual(recovered[0]["job_state"], "cancelled")
        self.assertEqual(
            self.jobs.get_for_owner(pending["id"], self.owner)["state"], "cancelled"
        )
        self.assertEqual(
            self.jobs.get_for_owner(queued["id"], self.owner)["state"], "queued"
        )

        db = self._connect_identity()
        try:
            intent = db.execute(
                "SELECT state,job_reconciled_at FROM tenant_repository_submission_intents WHERE intent_id=?",
                (reservation["submission_intent_id"],),
            ).fetchone()
            row = db.execute(
                "SELECT status FROM tenant_repository_grant_reservations WHERE reservation_id=?",
                (reservation["reservation_id"],),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(intent["state"], "expired")
        self.assertEqual(intent["job_reconciled_at"], expiry)
        self.assertEqual(row["status"], "released")

        digest, job_id = tenant_submission_identity(self.owner, key)
        with self.assertRaises(TenantRepositoryGrantConflict):
            self.grants.reserve_submission(
                verified_issuer=ISSUER,
                verified_subject=SUBJECT,
                verified_audience=AUDIENCE,
                tenant_id=TENANT,
                installation_id=INSTALLATION_ID,
                repository_id=REPOSITORY_ID,
                action="jobs.submit",
                platform_repository_verified=True,
                now=expiry + 1,
                lease_seconds=900,
                submission_idempotency_digest=digest,
                submission_job_id=job_id,
            )

    def test_concurrent_replay_completion_has_one_winner_and_releases_sibling(self):
        key = "concurrent-intent-01"
        first, first_detail, _ = self._reservation(key, NOW + 20)
        pending = self._create_pending(first, first_detail, key)
        second, second_detail, _ = self._reservation(key, NOW + 21)
        same, created = self.jobs.create(
            self.payload,
            key,
            owner=self.owner,
            job_id=second["submission_job_id"],
            initial_state="authorization_pending",
            event_detail=second_detail,
        )
        self.assertFalse(created)
        self.assertEqual(same["id"], pending["id"])
        self.jobs.record_authorization_reservation(same["id"], self.owner, second_detail)

        barrier = Barrier(2)
        def finish(item, timestamp):
            barrier.wait(timeout=5)
            try:
                result = self.grants.finish_submission(
                    reservation_id=item["reservation_id"],
                    now=timestamp,
                    completed=True,
                    verified_issuer=ISSUER,
                    verified_subject=SUBJECT,
                )
                return result["reservation_id"], result["status"]
            except TenantRepositoryGrantDenied:
                return item["reservation_id"], "denied"

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(finish, first, NOW + 22),
                pool.submit(finish, second, NOW + 22),
            ]
            results = [future.result(timeout=10) for future in futures]
        self.assertEqual(sum(status == "completed" for _, status in results), 1)
        self.assertEqual(sum(status == "denied" for _, status in results), 1)
        db = self._connect_identity()
        try:
            rows = db.execute(
                "SELECT reservation_id,status FROM tenant_repository_grant_reservations WHERE submission_intent_id=?",
                (first["submission_intent_id"],),
            ).fetchall()
            intent = db.execute(
                "SELECT state,accepted_reservation_id FROM tenant_repository_submission_intents WHERE intent_id=?",
                (first["submission_intent_id"],),
            ).fetchone()
        finally:
            db.close()
        statuses = {row["reservation_id"]: row["status"] for row in rows}
        winner_id = intent["accepted_reservation_id"]
        self.assertEqual(intent["state"], "accepted")
        self.assertEqual(statuses[winner_id], "completed")
        loser_id = second["reservation_id"] if winner_id == first["reservation_id"] else first["reservation_id"]
        self.assertEqual(statuses[loser_id], "released")

if __name__ == "__main__":
    unittest.main()
