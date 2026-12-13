"""Redacted, read-only deployment preflight for the DCP Cloud Gateway.

This command validates configuration syntax and reports deployment-only gates as
UNKNOWN/SKIPPED. It never reads secret values, contacts cloud APIs, starts
services, or provisions infrastructure.
"""
from __future__ import annotations

import ipaddress
import json
import math
import os
import re
from collections.abc import Mapping
from urllib.parse import urlparse

from .azure_guest_profile import AzureGuestProfileError, AzureGuestProfileFactory
from .azure_egress import _valid_fqdn_pattern



def _managed_identity_configuration_valid(values: Mapping[str, str]) -> bool:
    use_imds = values.get("DCP_AZURE_USE_IMDS", "false")
    if not isinstance(use_imds, str) or use_imds.lower() not in ("true", "false"):
        return False
    endpoint = values.get("IDENTITY_ENDPOINT", "")
    identity_header = values.get("IDENTITY_HEADER", "")
    endpoint_valid = False
    if endpoint or identity_header:
        if not isinstance(endpoint, str) or not isinstance(identity_header, str) or not identity_header or len(identity_header) > 4096 or "\r" in identity_header or "\n" in identity_header:
            return False
        try:
            parsed = urlparse(endpoint)
            _ = parsed.port
            endpoint_valid = (
                parsed.scheme == "http"
                and parsed.hostname in ("localhost", "127.0.0.1", "::1")
                and parsed.username is None and parsed.password is None
                and parsed.fragment == "" and parsed.query == ""
                and parsed.path.startswith("/")
            )
        except (TypeError, ValueError):
            endpoint_valid = False
    elif use_imds.lower() == "true":
        endpoint_valid = True
    client_id = values.get("AZURE_CLIENT_ID", "")
    client_id_valid = (
        isinstance(client_id, str)
        and (not client_id or (len(client_id) <= 256
            and "\r" not in client_id and "\n" not in client_id))
    )
    return endpoint_valid and client_id_valid

def _present(env: Mapping[str, str], name: str) -> bool:
    value = env.get(name, "")
    return isinstance(value, str) and bool(value.strip())


def _https_issuer(value: str) -> bool:
    if (
        not isinstance(value, str) or not 1 <= len(value) <= 2048 or not value.isascii()
        or not all(33 <= ord(char) <= 126 for char in value)
    ):
        return False
    try:
        parsed = urlparse(value)
        _ = parsed.port
    except (TypeError, ValueError):
        return False
    return (
        parsed.scheme.lower() == "https" and bool(parsed.hostname)
        and not any(char.isspace() for char in parsed.netloc)
        and not parsed.netloc.endswith(":")
        and parsed.username is None and parsed.password is None
        and not parsed.query and not parsed.fragment
    )


def _https_origin(value: str) -> bool:
    try:
        parsed = urlparse(value)
        # Accessing .port also validates malformed port syntax.
        _ = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and not parsed.username
        and not parsed.password
        and parsed.path in ("", "/")
        and not parsed.query
        and not parsed.fragment
    )


def _valid_amount(value: str) -> bool:
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(amount) and amount > 0


def _resource_id(value: str, subscription: str, kind: str) -> bool:
    if kind == "subnet":
        suffix = r"/providers/Microsoft\.Network/virtualNetworks/[^/]+/subnets/[^/]+"
    elif kind == "nsg":
        suffix = r"/providers/Microsoft\.Network/networkSecurityGroups/[^/]+"
    elif kind == "route_table":
        suffix = r"/providers/Microsoft\.Network/routeTables/[^/]+"
    elif kind == "firewall":
        suffix = r"/providers/Microsoft\.Network/azureFirewalls/[^/]+"
    elif kind == "firewall_policy":
        suffix = r"/providers/Microsoft\.Network/firewallPolicies/[^/]+"
    else:
        return False
    pattern = (
        r"^/subscriptions/" + re.escape(subscription)
        + r"/resourceGroups/[A-Za-z0-9_.()-]{1,90}" + suffix + r"$"
    )
    return bool(re.fullmatch(pattern, value, re.IGNORECASE))


def inspect_environment(env: Mapping[str, str] | None = None) -> dict:
    """Return status-only evidence; configured values are never included."""
    values = os.environ if env is None else env
    checks: list[dict[str, str]] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"check": name, "status": status, "detail": detail})

    token_present = _present(values, "DCP_GATEWAY_API_TOKEN")
    add("gateway_api_token", "PASS" if token_present else "UNKNOWN",
        "Server-to-server bearer token is configured" if token_present
        else "DCP_GATEWAY_API_TOKEN is missing")

    proxy_secret = values.get("DCP_TRUSTED_PROXY_HMAC_SECRET", "")
    proxy_origin = values.get("DCP_PUBLIC_ORIGIN", "")
    proxy_mode = values.get("DCP_TRUSTED_PROXY_MODE", "")
    oidc_issuer = values.get("DCP_OIDC_ISSUER", "")
    oidc_audience = values.get("DCP_OIDC_AUDIENCE", "")
    issuer_ok = _https_issuer(oidc_issuer)
    audience_ok = (
        isinstance(oidc_audience, str) and 1 <= len(oidc_audience) <= 2048
        and oidc_audience.isascii()
        and all(33 <= ord(char) <= 126 for char in oidc_audience)
    )
    proxy_ok = (
        isinstance(proxy_secret, str) and len(proxy_secret) >= 32
        and _https_origin(proxy_origin) and proxy_mode == "oidc"
        and issuer_ok and audience_ok
    )
    add("trusted_proxy", "PASS" if proxy_ok else ("UNKNOWN" if not proxy_secret or not proxy_origin else "FAIL"),
        "OIDC v2 HMAC, exact issuer/audience and HTTPS origin are syntactically valid" if proxy_ok
        else "Requires OIDC mode, 32+ character HMAC, HTTPS origin, HTTPS issuer and non-empty audience")

    enabled = values.get("DCP_GATEWAY_PROVISIONING_ENABLED", "false").lower() == "true"
    approved = values.get("DCP_GATEWAY_OWNER_APPROVED", "false").lower() == "true"
    add("provisioning_disabled_by_default", "FAIL" if enabled else "PASS",
        "Provisioning is enabled before live acceptance; this preflight blocks readiness"
        if enabled else "Provisioning remains disabled")

    add("owner_approval", "PASS" if approved else "UNKNOWN",
        "Owner approval flag is enabled" if approved else "Owner approval is absent")

    repositories = tuple(x.strip() for x in values.get("DCP_GATEWAY_ALLOWED_REPOSITORIES", "").split(",") if x.strip())
    allowlist_ok = bool(repositories) and len(set(repositories)) == len(repositories) and all(
        re.fullmatch(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", item)
        for item in repositories
    )
    add("repository_allowlist", "PASS" if allowlist_ok else ("UNKNOWN" if not repositories else "FAIL"),
        "A unique, syntactically valid owner/repository allowlist is configured"
        if allowlist_ok else "A non-empty unique owner/repository allowlist is required")

    github_names = (
        "DCP_AZURE_KEY_VAULT_URL", "DCP_GITHUB_APP_ID",
        "DCP_GITHUB_APP_INSTALLATION_ID", "DCP_GITHUB_APP_PRIVATE_KEY_SECRET_NAME",
    )
    github_present = all(_present(values, name) for name in github_names)
    vault_url = values.get("DCP_AZURE_KEY_VAULT_URL", "")
    try:
        vault_host = urlparse(vault_url).hostname or ""
    except ValueError:
        vault_host = ""
    github_valid = (
        github_present
        and _https_origin(vault_url)
        and len(vault_host.split(".")) == 4
        and vault_host.endswith(".vault.azure.net")
        and bool(re.fullmatch(r"[0-9]{1,20}", values.get("DCP_GITHUB_APP_ID", "")))
        and bool(re.fullmatch(r"[0-9]{1,20}", values.get("DCP_GITHUB_APP_INSTALLATION_ID", "")))
        and bool(re.fullmatch(r"[A-Za-z0-9-]{1,127}", values.get("DCP_GITHUB_APP_PRIVATE_KEY_SECRET_NAME", "")))
    )
    add("github_app_configuration", "PASS" if github_valid else ("UNKNOWN" if not github_present else "FAIL"),
        "GitHub App identifiers and Key Vault reference are syntactically valid"
        if github_valid else "Requires numeric App/installation IDs, an Azure Key Vault HTTPS origin, and a valid secret name")

    azure_names = (
        "DCP_AZURE_SUBSCRIPTION_ID", "DCP_AZURE_RESOURCE_GROUP",
        "DCP_AZURE_LOCATION", "DCP_AZURE_SUBNET_ID", "DCP_AZURE_NSG_ID",
        "DCP_AZURE_ROUTE_TABLE_ID", "DCP_AZURE_FIREWALL_ID",
        "DCP_AZURE_FIREWALL_POLICY_ID", "DCP_AZURE_EXPECTED_FIREWALL_IP",
        "DCP_AZURE_REQUIRED_OUTBOUND_FLOWS_JSON", "DCP_AZURE_BUDGET_NAME", "DCP_AZURE_PROJECTED_RUN_COST_USD",
        "DCP_AZURE_LINUX_VM_SIZE", "DCP_AZURE_WINDOWS_VM_SIZE",
        "DCP_AZURE_LINUX_IMAGE_PUBLISHER", "DCP_AZURE_LINUX_IMAGE_OFFER",
        "DCP_AZURE_LINUX_IMAGE_SKU", "DCP_AZURE_LINUX_IMAGE_VERSION",
        "DCP_AZURE_WINDOWS_IMAGE_PUBLISHER", "DCP_AZURE_WINDOWS_IMAGE_OFFER",
        "DCP_AZURE_WINDOWS_IMAGE_SKU", "DCP_AZURE_WINDOWS_IMAGE_VERSION",
        "DCP_RUNNER_VERSION", "DCP_RUNNER_LINUX_SHA256", "DCP_RUNNER_WINDOWS_SHA256",
        "DCP_AZURE_GUEST_ADMIN_USERNAME", "DCP_AZURE_LINUX_SSH_PUBLIC_KEY",
    )
    azure_present = all(_present(values, name) for name in azure_names)
    guest_profile_present = all(_present(values, name) for name in (
        "DCP_AZURE_GUEST_ADMIN_USERNAME", "DCP_AZURE_LINUX_SSH_PUBLIC_KEY",
    ))
    try:
        AzureGuestProfileFactory.from_environment(values)
        guest_profile_valid = True
    except AzureGuestProfileError:
        guest_profile_valid = False
    add(
        "azure_guest_profile_configuration",
        "PASS" if guest_profile_valid else ("UNKNOWN" if not guest_profile_present else "FAIL"),
        "Linux Ed25519 key and guest administrator username are syntactically valid"
        if guest_profile_valid else "A valid guest administrator username and SSH Ed25519 public key are required",
    )
    subscription = values.get("DCP_AZURE_SUBSCRIPTION_ID", "")
    runner_resource_group = values.get("DCP_AZURE_RESOURCE_GROUP", "")
    network_resource_ids_valid = (
        bool(re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", subscription))
        and _resource_id(values.get("DCP_AZURE_SUBNET_ID", ""), subscription, "subnet")
        and _resource_id(values.get("DCP_AZURE_NSG_ID", ""), subscription, "nsg")
        and _resource_id(values.get("DCP_AZURE_ROUTE_TABLE_ID", ""), subscription, "route_table")
        and _resource_id(values.get("DCP_AZURE_FIREWALL_ID", ""), subscription, "firewall")
        and _resource_id(values.get("DCP_AZURE_FIREWALL_POLICY_ID", ""), subscription, "firewall_policy")
        and all(
            re.search(r"/resourceGroups/([^/]+)/", values.get(name, ""), re.I).group(1).lower()
            != runner_resource_group.lower()
            for name in (
                "DCP_AZURE_SUBNET_ID", "DCP_AZURE_NSG_ID", "DCP_AZURE_ROUTE_TABLE_ID",
                "DCP_AZURE_FIREWALL_ID", "DCP_AZURE_FIREWALL_POLICY_ID",
            )
        )
    )
    network_ids_present = all(_present(values, name) for name in (
        "DCP_AZURE_SUBNET_ID", "DCP_AZURE_NSG_ID", "DCP_AZURE_ROUTE_TABLE_ID",
        "DCP_AZURE_FIREWALL_ID", "DCP_AZURE_FIREWALL_POLICY_ID",
    ))
    add(
        "azure_network_configuration",
        "PASS" if network_resource_ids_valid else ("UNKNOWN" if not network_ids_present else "FAIL"),
        "Subnet, NSG, route table, firewall and firewall policy IDs are valid and isolated from the runner resource group"
        if network_resource_ids_valid else "Separate, valid Azure network resource IDs are required; configured values are not echoed",
    )
    expected_firewall_ip = values.get("DCP_AZURE_EXPECTED_FIREWALL_IP", "")
    try:
        firewall_address = ipaddress.ip_address(expected_firewall_ip)
        firewall_ip_valid = (
            firewall_address.version == 4 and firewall_address.is_private
            and not (firewall_address.is_loopback or firewall_address.is_link_local
                     or firewall_address.is_multicast or firewall_address.is_unspecified
                     or firewall_address.is_reserved)
        )
    except (TypeError, ValueError):
        firewall_ip_valid = False
    flows_present = _present(values, "DCP_AZURE_REQUIRED_OUTBOUND_FLOWS_JSON")
    flows_valid = False
    try:
        flows = json.loads(values.get("DCP_AZURE_REQUIRED_OUTBOUND_FLOWS_JSON", ""))
        if isinstance(flows, list) and 1 <= len(flows) <= 64:
            seen_flows = set()
            flows_valid = True
            for flow in flows:
                if not isinstance(flow, dict) or set(flow) != {"protocol", "port", "destination"}:
                    flows_valid = False
                    break
                protocol, port, destination = flow["protocol"], flow["port"], flow["destination"]
                if protocol not in ("Tcp", "Udp") or isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535 or not isinstance(destination, str):
                    flows_valid = False
                    break
                network = ipaddress.ip_network(destination, strict=False)
                if network.version != 4 or network.prefixlen == 0 or not network.is_global or network.is_multicast or network.is_unspecified:
                    flows_valid = False
                    break
                key = (protocol, port, str(network))
                if key in seen_flows:
                    flows_valid = False
                    break
                seen_flows.add(key)
    except (TypeError, ValueError, json.JSONDecodeError):
        flows_valid = False
    effective_network_present = _present(values, "DCP_AZURE_EXPECTED_FIREWALL_IP") and flows_present
    effective_network_valid = firewall_ip_valid and flows_valid
    add(
        "azure_effective_network_configuration",
        "PASS" if effective_network_valid else ("UNKNOWN" if not effective_network_present else "FAIL"),
        "Private firewall IPv4 and a bounded, unique TCP/UDP CIDR/port allowlist are syntactically valid"
        if effective_network_valid else "Requires a private IPv4 firewall next hop and 1..64 unique bounded TCP/UDP CIDR/port flows",
    )
    extra_fqdns = tuple(
        item.strip() for item in values.get("DCP_AZURE_EGRESS_EXTRA_FQDNS", "").split(",")
        if item.strip()
    )
    extra_fqdns_valid = len(set(extra_fqdns)) == len(extra_fqdns) and all(
        _valid_fqdn_pattern(item) for item in extra_fqdns
    )
    add(
        "azure_extra_egress_domains",
        "PASS" if extra_fqdns_valid else "FAIL",
        "Optional extra workflow egress domains are syntactically valid"
        if extra_fqdns_valid else "Additional workflow egress domains must be unique exact FQDNs or explicit subdomain wildcards",
    )

    azure_valid = (
        azure_present
        and bool(re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", subscription))
        and bool(re.fullmatch(r"[A-Za-z0-9_.()-]{1,90}", values.get("DCP_AZURE_RESOURCE_GROUP", "")))
        and bool(re.fullmatch(r"[a-z0-9]+", values.get("DCP_AZURE_LOCATION", "")))
        and network_resource_ids_valid
        and effective_network_valid
        and bool(re.fullmatch(r"[A-Za-z0-9_.-]{1,63}", values.get("DCP_AZURE_BUDGET_NAME", "")))
        and _valid_amount(values.get("DCP_AZURE_PROJECTED_RUN_COST_USD", ""))
        and all(re.fullmatch(r"[A-Za-z0-9_]+", values.get(name, "")) for name in
                ("DCP_AZURE_LINUX_VM_SIZE", "DCP_AZURE_WINDOWS_VM_SIZE"))
        and all(
            re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", values.get(name, ""))
            and values.get(name, "").lower() != "latest"
            for name in (
                "DCP_AZURE_LINUX_IMAGE_PUBLISHER", "DCP_AZURE_LINUX_IMAGE_OFFER",
                "DCP_AZURE_LINUX_IMAGE_SKU", "DCP_AZURE_LINUX_IMAGE_VERSION",
                "DCP_AZURE_WINDOWS_IMAGE_PUBLISHER", "DCP_AZURE_WINDOWS_IMAGE_OFFER",
                "DCP_AZURE_WINDOWS_IMAGE_SKU", "DCP_AZURE_WINDOWS_IMAGE_VERSION",
            )
        )
        and bool(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", values.get("DCP_RUNNER_VERSION", "")))
        and all(re.fullmatch(r"[a-fA-F0-9]{64}", values.get(name, "")) for name in
                ("DCP_RUNNER_LINUX_SHA256", "DCP_RUNNER_WINDOWS_SHA256"))
        and guest_profile_valid
        and extra_fqdns_valid
    )
    add("azure_configuration_presence", "PASS" if azure_valid else ("UNKNOWN" if not azure_present else "FAIL"),
        "Azure resource IDs, budget projection, VM sizes, and pinned runner artifacts are syntactically valid"
        if azure_valid else "Azure configuration is missing or contains invalid identifiers/values; values are not echoed")
    add("azure_network_policy", "UNKNOWN",
        "Live ARM inspection must verify subnet/NSG/UDR, Firewall FQDN policy, DNS proxy, and each created NIC effective NSG/default route before VM creation")
    provider_enabled_raw = values.get("DCP_AZURE_PROVIDER_ENABLED", "false").strip().lower()
    provider_enabled_valid = provider_enabled_raw in ("true", "false")
    provider_enabled = provider_enabled_raw == "true"
    managed_identity_valid = _managed_identity_configuration_valid(values)
    add(
        "azure_managed_identity_configuration",
        "PASS" if (provider_enabled_valid and not provider_enabled) or managed_identity_valid else "FAIL",
        "Azure provider is disabled or a trusted local identity endpoint/explicit IMDS mode is configured"
        if (provider_enabled_valid and not provider_enabled) or managed_identity_valid
        else "Azure provider opt-in requires a trusted local identity endpoint with header or DCP_AZURE_USE_IMDS=true",
    )
    provider_opt_in_ok = (
        provider_enabled_valid
        and (not provider_enabled or (azure_valid and github_valid and managed_identity_valid))
        and not (enabled and not provider_enabled)
    )
    add(
        "azure_provider_opt_in",
        "PASS" if provider_opt_in_ok else "FAIL",
        "Azure provider remains explicitly disabled or has complete configuration and GitHub App identity"
        if provider_opt_in_ok else "Azure provider opt-in is invalid, incomplete, or inconsistent with the global provisioning gate",
    )
    add("azure_guest_profile", "UNKNOWN",
        "Guest login profile and protected bootstrap require deployment-specific verification")

    orka_names = ("DCP_ORKA_URL", "DCP_ORKA_NAMESPACE", "DCP_ORKA_VM_CONFIG", "DCP_ORKA_API_TOKEN_SECRET_NAME")
    orka_present = all(_present(values, name) for name in orka_names)
    orka_url = values.get("DCP_ORKA_URL", "")
    try:
        orka_host = urlparse(orka_url).hostname or ""
    except ValueError:
        orka_host = ""
    orka_valid = (
        orka_present and _https_origin(orka_url)
        and bool(orka_host)
        and bool(re.fullmatch(r"[a-z0-9]([-a-z0-9]*[a-z0-9])?", values.get("DCP_ORKA_NAMESPACE", "")))
        and bool(re.fullmatch(r"[A-Za-z0-9_.-]{1,63}", values.get("DCP_ORKA_VM_CONFIG", "")))
        and bool(re.fullmatch(r"[A-Za-z0-9-]{1,127}", values.get("DCP_ORKA_API_TOKEN_SECRET_NAME", "")))
    )
    add("orka_configuration_presence", "PASS" if orka_valid else ("UNKNOWN" if not orka_present else "FAIL"),
        "Orka HTTPS endpoint, namespace, VM config, and Key Vault secret reference are syntactically valid"
        if orka_valid else "Orka configuration is missing or invalid; values are not echoed")
    add("orka_budget_source", "UNKNOWN",
        "An authoritative Orka-specific budget reader and freshness policy are not implemented")
    add("orka_user_data_bootstrap", "UNKNOWN",
        "Protected macOS runner User Data bootstrap and registration verification are not implemented")

    add("live_provider_acceptance", "SKIPPED",
        "This read-only preflight never contacts Azure, Orka, GitHub, or creates resources")

    statuses = [item["status"] for item in checks]
    overall = "FAIL" if "FAIL" in statuses else (
        "UNKNOWN" if any(status in ("UNKNOWN", "SKIPPED") for status in statuses) else "PASS"
    )
    return {"overall": overall, "provisioning_enabled": enabled, "checks": checks}


def main() -> int:
    result = inspect_environment()
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["overall"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
