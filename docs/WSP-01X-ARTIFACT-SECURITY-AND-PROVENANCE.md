# WSP-01X — Artifact Security and Provenance

**Status:** DESIGN / IN_PROGRESS — current SHA-256 checks are not full provenance or tenant authorization acceptance  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Goals

Ensure every artifact is attributable to an authorized job and tenant, integrity-checked, safely stored and downloaded only by authorized actors. Separate content integrity (hash matches) from authenticity (who produced it and under what policy) and authorization (who may access it).

## 2. Artifact record

Conceptual metadata:
- opaque artifact ID and server-generated storage key;
- immutable job ID and canonical tenant owner;
- producer worker/service identity and lease generation;
- artifact type, bounded media type, byte length and creation time;
- SHA-256 digest and integrity verification state;
- source repository/ref/commit or input snapshot digest;
- build/test toolchain and policy versions;
- provenance/attestation reference where implemented;
- retention/expiry and quarantine state.

The storage key must not be derived from client-controlled paths or filenames.

## 3. Upload requirements

- Authenticate worker/service and validate active job lease at the write boundary.
- Resolve tenant from the job record; ignore caller-supplied tenant as authority.
- Enforce size, type, encoding, path and archive traversal limits.
- Stream content through bounded hashing; reject digest mismatch.
- Store to a temporary opaque object key and atomically finalize metadata after integrity and ownership checks.
- Reject uploads from expired, reassigned or revoked lease generations.
- Do not expose internal paths, bucket names, host paths or credentials.

## 4. Download and sharing

- Authenticate caller and verify current tenant membership or explicit resource-sharing grant.
- Resolve artifact→job→tenant ownership before opening bytes.
- Apply authorization to HEAD, range, metadata, preview, download and export routes.
- Use short-lived download capabilities only when necessary; bind them to artifact, tenant, actor, expiry and permitted method.
- Revoke links on membership/resource revocation where policy requires.
- Use consistent non-disclosing responses for cross-tenant IDs.

## 5. Provenance and integrity

- Record source identity, immutable commit/snapshot digest, job attempt, worker identity, lease generation, toolchain versions and policy version.
- Verify downloaded bytes against stored digest; test tampering and truncated streams.
- Add signed attestations only with a defined signing authority, protected key custody and verification procedure.
- Do not claim provenance from a SHA-256 digest alone; a hash proves byte equality, not producer authenticity.
- Preserve provenance across retry and parent/child job lineage.

## 6. Required tests

- Cross-tenant artifact metadata, HEAD, range, preview and download are denied.
- Worker upload with wrong/expired/reassigned lease is denied.
- Client-controlled filename/path cannot escape storage root.
- Oversized, malformed, traversal and tampered archives are rejected.
- Digest mismatch, truncation and storage corruption are detected.
- Artifact metadata cannot be rebound to another job or tenant.
- Revocation races with download and upload are serialized.
- Audit records identify producer and policy without storing secrets.

## 7. Acceptance

Require source-to-artifact provenance, authorization tests for every read/write route, tamper tests, retention/deletion tests, signing verification if signatures are used, and exact-head/target-environment evidence. Existing hash verification tests are useful but do not prove full multi-tenant isolation or signed provenance.