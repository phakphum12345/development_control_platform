"""Adversarial tests for DB-backed tenant authorization and revocation."""
import sqlite3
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


if __name__ == "__main__":
    unittest.main()
