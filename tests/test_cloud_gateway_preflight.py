"""Read-only deployment preflight tests; no network or secrets are used."""
import base64
import unittest

from tools.cloud_gateway.preflight import inspect_environment


SUBSCRIPTION = "00000000-0000-0000-0000-000000000000"


def ssh_public_key():
    key_type = b"ssh-ed25519"
    wire = len(key_type).to_bytes(4, "big") + key_type + (32).to_bytes(4, "big") + b"\x01" * 32
    return "ssh-ed25519 " + base64.b64encode(wire).decode("ascii") + " preflight-test"


def valid_environment():
    return {
        "DCP_GATEWAY_API_TOKEN": "x" * 40,
        "DCP_TRUSTED_PROXY_HMAC_SECRET": "h" * 40,
        "DCP_TRUSTED_PROXY_MODE": "oidc",
        "DCP_OIDC_ISSUER": "https://idp.example.test/",
        "DCP_OIDC_AUDIENCE": "dcp-web",
        "DCP_PUBLIC_ORIGIN": "https://dcp.example.test",
        "DCP_GATEWAY_ALLOWED_REPOSITORIES": "owner/repo",
        "DCP_GATEWAY_OWNER_APPROVED": "true",
        "DCP_AZURE_KEY_VAULT_URL": "https://dcp-vault.vault.azure.net",
        "DCP_GITHUB_APP_ID": "123456",
        "DCP_GITHUB_APP_INSTALLATION_ID": "987654",
        "DCP_GITHUB_APP_PRIVATE_KEY_SECRET_NAME": "github-app-key",
        "DCP_AZURE_SUBSCRIPTION_ID": SUBSCRIPTION,
        "DCP_AZURE_RESOURCE_GROUP": "dcp-runners",
        "DCP_AZURE_LOCATION": "eastus",
        "DCP_AZURE_SUBNET_ID": (
            f"/subscriptions/{SUBSCRIPTION}/resourceGroups/network/providers/"
            "Microsoft.Network/virtualNetworks/dcp-vnet/subnets/runners"
        ),
        "DCP_AZURE_NSG_ID": (
            f"/subscriptions/{SUBSCRIPTION}/resourceGroups/network/providers/"
            "Microsoft.Network/networkSecurityGroups/dcp-runners"
        ),
        "DCP_AZURE_ROUTE_TABLE_ID": (
            f"/subscriptions/{SUBSCRIPTION}/resourceGroups/network/providers/"
            "Microsoft.Network/routeTables/dcp-runners"
        ),
        "DCP_AZURE_FIREWALL_ID": (
            f"/subscriptions/{SUBSCRIPTION}/resourceGroups/network/providers/"
            "Microsoft.Network/azureFirewalls/dcp-egress"
        ),
        "DCP_AZURE_FIREWALL_POLICY_ID": (
            f"/subscriptions/{SUBSCRIPTION}/resourceGroups/network/providers/"
            "Microsoft.Network/firewallPolicies/dcp-egress"
        ),
        "DCP_AZURE_EXPECTED_FIREWALL_IP": "10.20.0.4",
        "DCP_AZURE_REQUIRED_OUTBOUND_FLOWS_JSON": '[{"protocol":"Tcp","port":443,"destination":"13.64.0.0/11"}]',
        "DCP_AZURE_BUDGET_NAME": "dcp-monthly",
        "DCP_AZURE_PROJECTED_RUN_COST_USD": "1.25",
        "DCP_AZURE_LINUX_VM_SIZE": "Standard_D2s_v5",
        "DCP_AZURE_WINDOWS_VM_SIZE": "Standard_D4s_v5",
        "DCP_AZURE_LINUX_IMAGE_PUBLISHER": "Canonical",
        "DCP_AZURE_LINUX_IMAGE_OFFER": "ubuntu-24_04-lts",
        "DCP_AZURE_LINUX_IMAGE_SKU": "server",
        "DCP_AZURE_LINUX_IMAGE_VERSION": "24.04.202501010",
        "DCP_AZURE_WINDOWS_IMAGE_PUBLISHER": "MicrosoftWindowsServer",
        "DCP_AZURE_WINDOWS_IMAGE_OFFER": "WindowsServer",
        "DCP_AZURE_WINDOWS_IMAGE_SKU": "2025-datacenter-g2",
        "DCP_AZURE_WINDOWS_IMAGE_VERSION": "2025.01.15",
        "DCP_RUNNER_VERSION": "2.331.0",
        "DCP_RUNNER_LINUX_SHA256": "a" * 64,
        "DCP_RUNNER_WINDOWS_SHA256": "b" * 64,
        "DCP_AZURE_GUEST_ADMIN_USERNAME": "dcpadmin",
        "DCP_AZURE_LINUX_SSH_PUBLIC_KEY": ssh_public_key(),
        "DCP_ORKA_URL": "https://orka.example.test",
        "DCP_ORKA_NAMESPACE": "dcp-runners",
        "DCP_ORKA_VM_CONFIG": "macos-15-arm64",
        "DCP_ORKA_API_TOKEN_SECRET_NAME": "orka-api-token",
    }


class GatewayPreflightTests(unittest.TestCase):
    def test_empty_environment_is_unknown_and_provisioning_stays_disabled(self):
        result = inspect_environment({})
        self.assertEqual(result["overall"], "UNKNOWN")
        self.assertFalse(result["provisioning_enabled"])
        self.assertTrue(any(item["status"] == "SKIPPED" for item in result["checks"]))

    def test_never_echoes_secret_values(self):
        marker = "DO-NOT-LEAK-THIS-SECRET-VALUE"
        result = inspect_environment({
            "DCP_GATEWAY_API_TOKEN": marker,
            "DCP_TRUSTED_PROXY_HMAC_SECRET": marker,
        })
        self.assertNotIn(marker, str(result))

    def test_syntax_checks_pass_but_live_gates_remain_unknown(self):
        result = inspect_environment(valid_environment())
        checks = {item["check"]: item for item in result["checks"]}
        for name in (
            "gateway_api_token", "trusted_proxy", "owner_approval",
            "repository_allowlist", "github_app_configuration",
            "azure_configuration_presence", "azure_guest_profile_configuration",
            "azure_network_configuration", "azure_effective_network_configuration", "azure_extra_egress_domains", "azure_managed_identity_configuration",
            "azure_provider_opt_in", "orka_configuration_presence",
        ):
            self.assertEqual(checks[name]["status"], "PASS", name)
        self.assertEqual(checks["azure_network_policy"]["status"], "UNKNOWN")
        self.assertEqual(checks["azure_guest_profile"]["status"], "UNKNOWN")
        self.assertEqual(checks["orka_budget_source"]["status"], "UNKNOWN")
        self.assertEqual(checks["orka_user_data_bootstrap"]["status"], "UNKNOWN")
        self.assertEqual(checks["live_provider_acceptance"]["status"], "SKIPPED")
        self.assertEqual(result["overall"], "UNKNOWN")

    def test_enabled_provisioning_is_a_hard_failure_before_live_acceptance(self):
        env = valid_environment()
        env["DCP_GATEWAY_PROVISIONING_ENABLED"] = "true"
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["provisioning_disabled_by_default"]["status"], "FAIL")
        self.assertEqual(result["overall"], "FAIL")

    def test_invalid_allowlist_and_non_https_origin_do_not_pass(self):
        env = valid_environment()
        env["DCP_GATEWAY_ALLOWED_REPOSITORIES"] = "owner/repo,not-a-repo"
        env["DCP_PUBLIC_ORIGIN"] = "http://dcp.example.test"
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["repository_allowlist"]["status"], "FAIL")
        self.assertEqual(checks["trusted_proxy"]["status"], "FAIL")
        self.assertEqual(result["overall"], "FAIL")





    def test_malformed_oidc_issuer_or_public_origin_port_fails_preflight(self):
        env = valid_environment()
        env["DCP_OIDC_ISSUER"] = "https://idp.example.test:invalid/"
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["trusted_proxy"]["status"], "FAIL")

        env = valid_environment()
        env["DCP_PUBLIC_ORIGIN"] = "https://dcp.example.test:65536"
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["trusted_proxy"]["status"], "FAIL")
        for issuer in (
            "https://identity.example.test/path\n",
            "https://identity.example.test/path\t",
            "https://identity-é.example/",
        ):
            env = valid_environment()
            env["DCP_OIDC_ISSUER"] = issuer
            checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
            self.assertEqual(checks["trusted_proxy"]["status"], "FAIL")
        for audience in ("api-audience\n", "api-audience\t", "api-audience\x00", "api-audience-é"):
            env = valid_environment()
            env["DCP_OIDC_AUDIENCE"] = audience
            checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
            self.assertEqual(checks["trusted_proxy"]["status"], "FAIL")

    def test_latest_vm_image_version_is_rejected(self):
        env = valid_environment()
        env["DCP_AZURE_LINUX_IMAGE_VERSION"] = "latest"
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["azure_configuration_presence"]["status"], "FAIL")

    def test_global_provisioning_cannot_be_enabled_without_provider_opt_in(self):
        env = valid_environment()
        env["DCP_GATEWAY_PROVISIONING_ENABLED"] = "true"
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["azure_provider_opt_in"]["status"], "FAIL")
        self.assertEqual(checks["provisioning_disabled_by_default"]["status"], "FAIL")

    def test_invalid_extra_egress_domain_fails_preflight(self):
        env = valid_environment()
        env["DCP_AZURE_EGRESS_EXTRA_FQDNS"] = "*.com"
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["azure_extra_egress_domains"]["status"], "FAIL")
        self.assertEqual(checks["azure_configuration_presence"]["status"], "FAIL")

    def test_invalid_firewall_or_route_table_resource_ids_fail_preflight(self):
        env = valid_environment()
        env["DCP_AZURE_FIREWALL_POLICY_ID"] = "/subscriptions/other/resourceGroups/network/providers/Microsoft.Network/firewallPolicies/p"
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["azure_network_configuration"]["status"], "FAIL")
        self.assertEqual(checks["azure_configuration_presence"]["status"], "FAIL")

    def test_network_controls_must_be_outside_runner_resource_group(self):
        env = valid_environment()
        env["DCP_AZURE_ROUTE_TABLE_ID"] = (
            f"/subscriptions/{SUBSCRIPTION}/resourceGroups/dcp-runners/providers/"
            "Microsoft.Network/routeTables/runner-rt"
        )
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["azure_network_configuration"]["status"], "FAIL")

    def test_invalid_azure_guest_profile_fails_syntax_preflight(self):
        env = valid_environment()
        env["DCP_AZURE_LINUX_SSH_PUBLIC_KEY"] = "ssh-rsa AAAA"
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["azure_guest_profile_configuration"]["status"], "FAIL")
        self.assertEqual(checks["azure_configuration_presence"]["status"], "FAIL")
        self.assertEqual(result["overall"], "FAIL")

    def test_invalid_azure_ids_checksums_and_github_app_ids_fail(self):
        env = valid_environment()
        env["DCP_AZURE_SUBNET_ID"] = "/subscriptions/other/resourceGroups/net/providers/Microsoft.Network/virtualNetworks/vnet/subnets/runners"
        env["DCP_RUNNER_LINUX_SHA256"] = "not-a-checksum"
        env["DCP_GITHUB_APP_ID"] = "app-id"
        result = inspect_environment(env)
        checks = {item["check"]: item for item in result["checks"]}
        self.assertEqual(checks["azure_configuration_presence"]["status"], "FAIL")
        self.assertEqual(checks["github_app_configuration"]["status"], "FAIL")
        self.assertEqual(result["overall"], "FAIL")


    def test_effective_network_preflight_rejects_public_firewall_and_unbounded_flows(self):
        env = valid_environment()
        env["DCP_AZURE_EXPECTED_FIREWALL_IP"] = "8.8.8.8"
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["azure_effective_network_configuration"]["status"], "FAIL")
        self.assertEqual(checks["azure_configuration_presence"]["status"], "FAIL")

        env = valid_environment()
        env["DCP_AZURE_REQUIRED_OUTBOUND_FLOWS_JSON"] = '[{"protocol":"Tcp","port":443,"destination":"0.0.0.0/0"}]'
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["azure_effective_network_configuration"]["status"], "FAIL")

        env = valid_environment()
        env["DCP_AZURE_REQUIRED_OUTBOUND_FLOWS_JSON"] = '[{"protocol":"Tcp","port":443,"destination":"13.64.0.0/11"},{"protocol":"Tcp","port":443,"destination":"13.64.0.0/11"}]'
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["azure_effective_network_configuration"]["status"], "FAIL")
    def test_managed_identity_preflight_requires_trusted_endpoint_or_explicit_imds(self):
        env = valid_environment()
        env["DCP_AZURE_PROVIDER_ENABLED"] = "true"
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["azure_managed_identity_configuration"]["status"], "FAIL")
        self.assertEqual(checks["azure_provider_opt_in"]["status"], "FAIL")

        env["DCP_AZURE_USE_IMDS"] = "true"
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["azure_managed_identity_configuration"]["status"], "PASS")

        env.pop("DCP_AZURE_USE_IMDS")
        env["IDENTITY_ENDPOINT"] = "http://user:pass@localhost:41741/msi/token"
        env["IDENTITY_HEADER"] = "local-header"
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["azure_managed_identity_configuration"]["status"], "FAIL")

        env["IDENTITY_ENDPOINT"] = "http://127.0.0.1:41741/msi/token"
        checks = {item["check"]: item for item in inspect_environment(env)["checks"]}
        self.assertEqual(checks["azure_managed_identity_configuration"]["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
