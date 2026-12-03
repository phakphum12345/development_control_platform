# WSP-01O — Secrets and Key Management Lifecycle

**Status:** DESIGN / IN_PROGRESS — no secret-store migration, key rotation, or production control is claimed  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Security goals

- Keep credentials out of source, logs, artifacts, client-visible state and untrusted build environments.
- Use short-lived, audience-bound and least-privilege credentials.
- Separate identity/session secrets, service credentials, provider credentials, signing keys and data-encryption keys.
- Make rotation, revocation, recovery and incident response explicit and testable.
- Fail closed when required key material or secret authority is unavailable.

## 2. Secret classes and ownership

| Class | Examples | Authority / storage boundary | Minimum controls |
|---|---|---|---|
| User authentication | OIDC tokens, refresh tokens, session secrets | Identity/session subsystem | Never log; hash opaque session IDs at rest; rotate and revoke |
| Service identity | DCP-to-app/service credentials | Dedicated service identity owner | Audience and scope restriction; short expiry; revocation |
| Provider credentials | AI/provider API tokens | Provider configuration boundary | Never pass into project runtime; explicit provider selection; redaction |
| GitHub credentials | App private key, installation tokens | GitHub integration boundary | Private key isolated; installation token short-lived and repository-scoped |
| Signing keys | Release/artifact signing keys | Release authority | Non-exportable where possible; access approval; audit and rotation |
| Encryption keys | DB/file encryption keys | Data protection boundary | Envelope encryption where supported; versioned key IDs; backup/recovery plan |
| Local owner secrets | Local owner credentials and recovery material | Local protected store | Preserve existing data; no broad reset or plaintext export |

## 3. Lifecycle

1. **Create:** document owner, purpose, scope, audience, storage, expiry and rotation interval before provisioning.
2. **Store:** use the platform's approved secret store or protected OS facility; never embed values in source or config committed to Git.
3. **Use:** inject only into the component that needs the credential; do not pass secrets into arbitrary build processes, command templates, project environments or artifacts.
4. **Redact:** remove values from stdout/stderr, exceptions, traces, telemetry, crash reports and audit payloads before persistence.
5. **Rotate:** support overlap windows only when safe; version key references and verify consumers have moved before retiring old material.
6. **Revoke:** invalidate tokens, sessions and credentials promptly; propagate revocation to caches and background jobs.
7. **Recover:** document backup custody and restoration without printing or exporting plaintext keys.
8. **Destroy:** retire material only after dependency and retention checks; record metadata-only evidence.

## 4. Token and key requirements

- Tokens must have explicit issuer, audience, subject, scope, issue/expiry times and unique identifier where applicable.
- Reject wrong-audience, expired, not-yet-valid, revoked and malformed tokens.
- Use cryptographic randomness and approved algorithms; prohibit home-grown cryptography.
- Store password-equivalent or bearer session secrets only as salted hashes when the verification flow permits.
- Key IDs and versions are metadata, not secrets. Never log key material.
- Rotation must not silently broaden access or extend authorization beyond the original scope.
- Signing and encryption keys must have distinct purposes and access policies.

## 5. Project execution boundary

- Provider and GitHub credentials must not be inherited by project build/test processes.
- Environment allowlists must be explicit; deny by default.
- Redaction must cover common encodings and structured error paths, but scanning is defense-in-depth, not permission to inject secrets.
- Untrusted project code must never receive DCP Gateway credentials, owner passwords, installation tokens, signing keys or DB credentials.
- A local process environment is not a secure secret boundary unless the OS isolation acceptance proves it.

## 6. Required tests

- Canary secrets do not appear in logs, traces, artifacts, error responses or audit events.
- Wrong audience, issuer, scope, expiry and revoked tokens are denied.
- Rotation overlap and retirement behave deterministically across restart.
- Revocation invalidates active and cached credentials within the documented bound.
- Project processes receive only allowlisted non-secret environment variables.
- Secret-store outage fails closed for protected operations.
- Key backup/restore is rehearsed without exposing plaintext material.

## 7. Operational acceptance

Before production use, record secret owner, storage backend, key custody, access policy, rotation cadence, revocation propagation, incident contacts, backup/restore evidence and exact SHA. This document does not authorize GitHub Secrets changes, provider activation, or cloud provisioning.