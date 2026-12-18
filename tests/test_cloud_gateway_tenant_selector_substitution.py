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



    def test_foreign_job_previews_ignore_forged_owner_and_scope_selectors(self):
        runtime_id = "abababab-abab-4bab-8bab-abababababab"

        class FakePreviews:
            def __init__(self):
                self.list_calls = []
                self.status_calls = []
                self.content_calls = []

            def list_for_job(self, job_id):
                self.list_calls.append(job_id)
                return [{"runtime_id": runtime_id, "job_id": job_id}]

            def status(self, requested_runtime_id, job_id):
                self.status_calls.append((requested_runtime_id, job_id))
                return {"runtime_id": requested_runtime_id, "job_id": job_id}

            def get_content(self, requested_runtime_id, job_id, relative_path):
                self.content_calls.append((requested_runtime_id, job_id, relative_path))
                return 200, "text/html", b"foreign preview"

        fake = FakePreviews()
        self.service.preview_manager = fake
        original_state = self.jobs.get(self.foreign_job["id"])["state"]
        base = "/api/jobs/" + self.foreign_job["id"] + "/previews"
        forged_query = (
            "?tenant_id=" + self.other_tenant_id
            + "&principal_id=" + self.other_principal_id
            + "&owner_tenant_id=" + self.other_tenant_id
            + "&worker_id=attacker-controlled-worker"
        )
        paths = [
            base + forged_query,
            base + "/" + runtime_id + forged_query,
            base + "/" + runtime_id + "/content/index.html" + forged_query,
        ]

        for path in paths:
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
                    "preview not found",
                )
            finally:
                caught.exception.close()

        self.assertEqual(fake.list_calls, [])
        self.assertEqual(fake.status_calls, [])
        self.assertEqual(fake.content_calls, [])
        self.assertEqual(self.jobs.get(self.foreign_job["id"])["state"], original_state)
        denies = self.service.authorization_audit_store.events[-3:]
        self.assertEqual([e["action"] for e in denies], ["previews.read"] * 3)
        self.assertEqual([e["decision"] for e in denies], ["deny"] * 3)
        self.assertEqual([e["reason_code"] for e in denies], [
            "resource.not_found_or_denied",
            "resource.not_found_or_denied",
            "resource.not_found_or_denied",
        ])
        self.assertTrue(all(e["actor_principal_id"] == self.principal_id for e in denies))
        self.assertTrue(all(e["tenant_id"] == self.tenant_id for e in denies))
        self.assertTrue(all(e["resource_kind"] == "job" for e in denies))
        self.assertTrue(all(e["resource_id"] == self.foreign_job["id"] for e in denies))
        self.assertTrue(all(not e["details"]["resource_owner_verified"] for e in denies))



if __name__ == "__main__":
    unittest.main()
