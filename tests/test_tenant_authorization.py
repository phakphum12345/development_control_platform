"""Adversarial tests for fail-closed tenant-scoped authorization."""
import unittest

from tools.cloud_gateway.tenant_authorization import (
    ROLE_ACTIONS,
    TenantAuthorizationContext,
    TenantAuthorizationDenied,
    authorize_tenant_action,
)


class TenantAuthorizationTests(unittest.TestCase):
    def context(self, **changes):
        values = {
            "principal_id": "principal-a",
            "principal_status": "active",
            "tenant_id": "tenant-a",
            "tenant_status": "active",
            "membership_role": "member",
            "membership_status": "active",
        }
        values.update(changes)
        return TenantAuthorizationContext(**values)

    def authorize(self, context=None, **kwargs):
        return authorize_tenant_action(
            context or self.context(),
            action=kwargs.pop("action", "project.read"),
            resource_tenant_id=kwargs.pop("resource_tenant_id", "tenant-a"),
            **kwargs,
        )

    def test_each_role_has_only_explicitly_declared_actions(self):
        for role, actions in ROLE_ACTIONS.items():
            with self.subTest(role=role):
                context = self.context(membership_role=role)
                for action in actions:
                    extra = {}
                    if action in {"jobs.cancel", "jobs.retry"} and role in {"member", "contributor"}:
                        extra["resource_owner_principal_id"] = "principal-a"
                    self.authorize(context, action=action, **extra)
                self.assertNotIn("platform.owner", actions)
                self.assertNotIn("platform.operator", actions)
                self.assertNotIn("cloud.provision", actions)

    def test_unknown_role_and_unknown_action_fail_closed(self):
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(self.context(membership_role="owner"))
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(action="platform.owner")

    def test_malformed_role_and_action_types_fail_closed(self):
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(self.context(membership_role=[]))
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(action=[])

    def test_tenant_selector_must_match_resolved_context(self):
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(resource_tenant_id="tenant-b")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(resource_tenant_id="")

    def test_inactive_principal_tenant_or_membership_is_denied(self):
        for changes in (
            {"principal_status": "disabled"},
            {"principal_status": "quarantined"},
            {"tenant_status": "suspended"},
            {"tenant_status": "archived"},
            {"membership_status": "invited"},
            {"membership_status": "revoked"},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(TenantAuthorizationDenied):
                    self.authorize(self.context(**changes))

    def test_private_resource_is_owner_only_even_for_tenant_admin(self):
        admin = self.context(membership_role="tenant_admin")
        self.authorize(
            admin, resource_visibility="private",
            resource_owner_principal_id="principal-a",
        )
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(
                admin, resource_visibility="private",
                resource_owner_principal_id="principal-b",
            )
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(
                admin, resource_visibility="private",
                resource_owner_principal_id=None,
            )

    def test_tenant_shared_resource_uses_membership_action_matrix(self):
        self.authorize(self.context(membership_role="viewer"), action="project.read")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(self.context(membership_role="viewer"), action="project.update")
        self.authorize(self.context(membership_role="contributor"), action="project.update")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(self.context(membership_role="contributor"), action="project.delete")

    def test_member_can_submit_but_cannot_manage_members_or_delete_projects(self):
        self.authorize(action="jobs.submit")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(action="workspace.members.manage")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(action="project.delete")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(action="artifacts.delete")

    def test_member_and_contributor_can_cancel_only_their_own_jobs(self):
        self.authorize(
            action="jobs.cancel",
            resource_owner_principal_id="principal-a",
        )
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(
                action="jobs.cancel",
                resource_owner_principal_id="principal-b",
            )
        contributor = self.context(membership_role="contributor")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(
                contributor, action="jobs.cancel",
                resource_owner_principal_id="principal-b",
            )
        maintainer = self.context(membership_role="maintainer")
        self.authorize(
            maintainer, action="jobs.cancel",
            resource_owner_principal_id="principal-b",
        )

    def test_tenant_admin_cannot_cross_tenant_or_read_another_private_resource(self):
        admin = self.context(membership_role="tenant_admin")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(admin, resource_tenant_id="other-tenant")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(
                admin, resource_visibility="private",
                resource_owner_principal_id="other-principal",
            )

    def test_unknown_visibility_and_missing_resource_tenant_are_denied(self):
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(resource_visibility="public")
        with self.assertRaises(TenantAuthorizationDenied):
            self.authorize(resource_tenant_id=None)

    def test_context_cannot_be_forged_from_plain_mapping(self):
        with self.assertRaises(TenantAuthorizationDenied):
            authorize_tenant_action(
                {
                    "principal_id": "principal-a",
                    "principal_status": "active",
                    "tenant_id": "tenant-a",
                    "tenant_status": "active",
                    "membership_role": "tenant_admin",
                    "membership_status": "active",
                },
                action="workspace.members.manage",
                resource_tenant_id="tenant-a",
            )


if __name__ == "__main__":
    unittest.main()
