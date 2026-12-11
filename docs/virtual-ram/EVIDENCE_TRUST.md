# VRAM Capability Evidence Trust Boundary

Status: implementation foundation. Production trust provisioning and cross-process replay storage remain gated.

## Authority model

| Element | Authority source | Never trust from request |
|---|---|---|
| issuer and collector ID | enrolled trust anchor | client-supplied collector identity |
| signing key and key ID | server-side trust registry | client-supplied signing key |
| tenant, device and platform | key enrollment binding plus route scope | body claims alone |
| capability values and source API | signed collector payload | unsigned typed Python objects |
| actor, role and session | authenticated DCP identity and Gateway | evidence envelope |

## Envelope v1

Canonical JSON contains schema version, key ID, issuer, collector ID and version, tenant ID, device ID, platform and version, nonce, observation timestamp, capability payload and HMAC-SHA256 signature. Signature covers every field except itself. Unknown or missing fields are rejected.

The trust anchor binds one key to one issuer, collector and its version, tenant, device and platform. HMAC requires collector and verifier to protect the same secret; asymmetric signing requires a separately reviewed key custody design.

## Verification gates

1. Exact schema and field allowlist.
2. Known key ID and matching enrollment metadata.
3. Expected tenant, device and platform match.
4. Constant-time HMAC-SHA256 verification over canonical UTF-8 JSON.
5. Timezone-aware timestamp, maximum age and bounded future skew.
6. Bounded process-local nonce replay registry; duplicate nonce and registry exhaustion fail closed.
7. Nested capability fields validated by the existing CapabilityEvidence contract.
8. Only verifier-produced VerifiedCapabilityEvidence may reach the trusted preview entry point.

## Residual limits and integration gates

- Replay registry is process-local. Multi-worker or multi-instance deployments MUST use an atomic shared replay store before accepting remote evidence.
- Trust-anchor storage, enrollment, rotation, revocation and secure provisioning are not implemented here. Integrate only with approved DCP security services; never store keys in repository files, backups, logs or client payloads.
- HMAC is a shared-secret trust model, not a substitute for reviewed device enrollment and key custody.
- A Python object marker is defense in depth inside one process, not a sandbox against arbitrary code execution in that process. Cryptographic verification must remain at authenticated service ingress.
- Tenant/device claims are accepted only when matching server-provisioned key binding and independently authenticated route context. OIDC/Gateway authorization remains a separate gate.
- Missing trust anchor returns blocked/unknown. Constructing an envelope does not enroll a remote collector.
- No host probes or OS writes are included. No ZRAM, swap, pagefile, package, service, kernel, privilege, SSH or Chrome Remote Desktop changes.
