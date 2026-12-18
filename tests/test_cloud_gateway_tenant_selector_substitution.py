"""Adversarial OIDC tenant/principal/worker selector substitution tests.

The fixture reuses the existing ephemeral Gateway + durable OIDC session test
harness. Requests use synthetic tenants and never contact an external provider.
"""
import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tests.test_cloud_gateway_proxy_authorization import ProxyReadAuthorizationTests


class OIDCTenantSelectorSubstitutionTests(unittest.TestCase):
    # Reuse only the existing test fixture methods, not its inherited test cases.
    ISSUER = ProxyReadAuthorizationTests.ISSUER
    AUDIENCE = ProxyReadAuthorizationTests.AUDIENCE
    setUp = ProxyReadAuthorizationTests.setUp
    tearDown = ProxyReadAuthorizationTests.tearDown
    headers = ProxyReadAuthorizationTests.headers

    def _forged_scope_headers(self, method, path):
        # ProxyIdentityVerifier signs urlparse(handler.path).path, excluding the query string.
        signed_path = path.split("?", 1)[0]
        headers = self.headers(method, signed_path, "member")
        headers.update({
            "X-DCP-Tenant": self.other_tenant_id,
            "X-DCP-Tenant-ID": self.other_tenant_id,
            "X-DCP-Principal": self.other_principal_id,
            "X-DCP-Principal-ID": self.other_principal_id,
            "X-DCP-Actor-Principal-ID": self.other_principal_id,
            "X-DCP-Worker-ID": "attacker-controlled-worker",
        })
        return headers

    def test_job_collection_ignores_forged_scope_headers_and_query_selectors(self):
        path = (
            "/api/jobs?tenant_id=" + self.other_tenant_id
            + "&principal_id=" + self.other_principal_id
            + "&owner_tenant_id=" + self.other_tenant_id
            + "&worker_id=attacker-controlled-worker&limit=50"
        )
        before_count = len(self.jobs.list_recent())
        request = Request(
            self.base + path,
            headers=self._forged_scope_headers("GET", path),
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            payload = json.loads(response.read())

        self.assertEqual(
            [row["id"] for row in payload["jobs"]],
            [self.owned_job["id"]],
        )
        self.assertNotIn(
            self.foreign_job["id"],
            [row["id"] for row in payload["jobs"]],
        )
        self.assertEqual(len(self.jobs.list_recent()), before_count)

        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "principal")
        self.assertEqual(event["actor_principal_id"], self.principal_id)
        self.assertEqual(event["tenant_id"], self.tenant_id)
        self.assertEqual(event["resource_kind"], "job_collection")
        self.assertEqual(event["action"], "jobs.read")
        self.assertEqual(event["decision"], "allow")
        self.assertTrue(event["details"]["resource_owner_verified"])

    def test_foreign_job_logs_ignore_forged_owner_and_scope_selectors(self):
        path = (
            "/api/jobs/" + self.foreign_job["id"] + "/logs"
            + "?tenant_id=" + self.other_tenant_id
            + "&principal_id=" + self.other_principal_id
            + "&owner_tenant_id=" + self.other_tenant_id
            + "&worker_id=attacker-controlled-worker"
        )
        child_reads = []
        original = self.jobs.logs_for_owner

        def observe_child_read(*args, **kwargs):
            child_reads.append((args, kwargs))
            return original(*args, **kwargs)

        self.jobs.logs_for_owner = observe_child_read
        request = Request(
            self.base + path,
            headers=self._forged_scope_headers("GET", path),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
            self.assertEqual(
                json.loads(caught.exception.read())["error"],
                "job not found",
            )
        finally:
            caught.exception.close()

        self.assertEqual(child_reads, [])
        self.assertEqual(self.jobs.get(self.foreign_job["id"])["state"], "queued")
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "principal")
        self.assertEqual(event["actor_principal_id"], self.principal_id)
        self.assertEqual(event["tenant_id"], self.tenant_id)
        self.assertEqual(event["resource_kind"], "job")
        self.assertEqual(event["resource_id"], self.foreign_job["id"])
        self.assertEqual(event["action"], "jobs.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "resource.not_found_or_denied")
        self.assertFalse(event["details"]["resource_owner_verified"])

    def test_foreign_job_events_ignore_forged_owner_and_scope_selectors(self):
        path = (
            "/api/jobs/" + self.foreign_job["id"] + "/events"
            + "?tenant_id=" + self.other_tenant_id
            + "&principal_id=" + self.other_principal_id
            + "&owner_tenant_id=" + self.other_tenant_id
            + "&worker_id=owned-worker"
        )
        child_reads = []
        original = self.jobs.events_for_owner

        def observe_child_read(*args, **kwargs):
            child_reads.append((args, kwargs))
            return original(*args, **kwargs)

        self.jobs.events_for_owner = observe_child_read
        request = Request(
            self.base + path,
            headers=self._forged_scope_headers("GET", path),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
            self.assertEqual(
                json.loads(caught.exception.read())["error"],
                "job not found",
            )
        finally:
            caught.exception.close()

        self.assertEqual(child_reads, [])
        self.assertEqual(self.jobs.get(self.foreign_job["id"])["state"], "queued")
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "principal")
        self.assertEqual(event["actor_principal_id"], self.principal_id)
        self.assertEqual(event["tenant_id"], self.tenant_id)
        self.assertEqual(event["resource_kind"], "job")
        self.assertEqual(event["resource_id"], self.foreign_job["id"])
        self.assertEqual(event["action"], "jobs.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "resource.not_found_or_denied")
        self.assertFalse(event["details"]["resource_owner_verified"])


    def test_foreign_job_detail_ignores_forged_owner_and_scope_selectors(self):
        path = (
            "/api/jobs/" + self.foreign_job["id"]
            + "?tenant_id=" + self.other_tenant_id
            + "&principal_id=" + self.other_principal_id
            + "&owner_tenant_id=" + self.other_tenant_id
            + "&worker_id=attacker-controlled-worker"
        )
        request = Request(
            self.base + path,
            headers=self._forged_scope_headers("GET", path),
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        try:
            self.assertEqual(caught.exception.code, 404)
            self.assertEqual(
                json.loads(caught.exception.read())["error"],
                "job not found",
            )
        finally:
            caught.exception.close()

        self.assertEqual(self.jobs.get(self.foreign_job["id"])["state"], "queued")
        event = self.service.authorization_audit_store.events[-1]
        self.assertEqual(event["actor_kind"], "principal")
        self.assertEqual(event["actor_principal_id"], self.principal_id)
        self.assertEqual(event["tenant_id"], self.tenant_id)
        self.assertEqual(event["resource_kind"], "job")
        self.assertEqual(event["resource_id"], self.foreign_job["id"])
        self.assertEqual(event["action"], "jobs.read")
        self.assertEqual(event["decision"], "deny")
        self.assertEqual(event["reason_code"], "resource.not_found_or_denied")
        self.assertFalse(event["details"]["resource_owner_verified"])



if __name__ == "__main__":
    unittest.main()
