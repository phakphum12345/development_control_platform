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


## Collector key lifecycle requirements (deployment integration)

1. Enrollment is performed only by an authenticated DCP control-plane workflow after device ownership and tenant membership are independently verified. A collector cannot self-enroll by submitting its own issuer, device ID or key.
2. Generate at least 256 bits of key material with an approved cryptographic random generator inside the trusted enrollment boundary. Deliver it through a protected enrollment channel; never place it in source control, configuration backups, logs, tickets or ordinary API responses.
3. Bind each key ID to one issuer, collector ID and version, tenant, device and platform. The server-side trust registry is authoritative; the envelope only proves possession of the enrolled key.
4. Rotate by enrolling a new key ID, validating the new collector version, and applying a bounded overlap policy. Remove the old key after successful cutover. Do not silently reuse key IDs.
5. Revoke by removing the key from the authoritative trust registry and invalidating associated replay/session state. Revocation propagation must be atomic or bounded and measured across every verifier instance.
6. Store trust anchors in an approved secret-management service with access audit, least privilege, backup/restore controls and an incident response procedure. The current Python module accepts an in-memory mapping only and does not implement this deployment lifecycle.
7. A multi-worker deployment must use a shared atomic replay store keyed by key ID and nonce, with expiry aligned to the maximum evidence age. The current process-local replay cache is test/foundation-only.


## In-process evidence object integrity — follow-up

VerifiedCapabilityEvidence carries a digest of the canonical capability payload that was authenticated at ingress. The preview boundary recomputes this digest before trusting the object. This detects mutation of nested dictionaries inside the otherwise frozen CapabilityEvidence dataclass between verification and preview. The marker remains defense in depth only; it is not a Python sandbox. Cryptographic verification remains mandatory at the authenticated ingress, and remote/multi-worker collectors remain gated on the separately approved trust-anchor lifecycle and atomic shared replay store.


## Read-only discovery data minimization

Linux discovery may inspect /proc/swaps filenames and /sys/block/zram*/disksize device paths internally to classify telemetry. Those host identifiers are not part of the exported capability evidence. The public evidence contains only aggregate entry/device counts and byte totals; it never returns swapfile paths, block-device names, mount labels, usernames or per-entry inventory. This keeps the compatibility planner's required signal while reducing host topology disclosure.

This does not establish SSD backing or SSD health. Disk-backed swap remains UNKNOWN for SSD attribution (backing_medium: not-verified), and SSD health remains UNKNOWN until an approved non-privileged evidence source exists. Discovery tests use injected readers and callbacks. They must assert that no process creation or filesystem mutation API is invoked; hosted tests are not named-host acceptance.
