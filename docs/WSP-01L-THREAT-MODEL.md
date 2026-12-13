# WSP-01L — DCP Tenant and Control-Plane Threat Model

**Status:** DESIGN / IN_PROGRESS — no security acceptance claim  
**Original design baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`  
**Current reconciliation:** `main@c3da7d84ec448ee23d5e72de0836a40ba06e9a4b` (2026-12-11) — design only; not implementation or security acceptance evidence  
**Applies to:** identity, tenant selection, Gateway, stores, runners, jobs, artifacts, infrastructure, document workflow and cross-repository service calls.

## 1. Security objectives

- Prevent one principal or tenant from reading, changing, deleting, cancelling, exporting, or inferring another tenant's private data.
- Prevent privilege escalation from ordinary account/member to tenant administrator, operator, owner or platform administrator.
- Ensure a worker can access only the job and artifacts authorized by a current lease.
- Preserve integrity and provenance of source snapshots, jobs, events, logs, artifacts and audit records.
- Keep untrusted project code, imported documents, plugins, provider responses and user-controlled identifiers outside trusted instruction/control channels.
- Preserve local-first and fail-closed behavior when identity, policy, storage, lease or provider state is unavailable.

## 2. Trust boundaries

| Boundary | Untrusted input / actor | Required control |
|---|---|---|
| Browser / mobile client → Gateway | tenant IDs, resource IDs, filters, cursors, request bodies, cookies | Verified session, CSRF/origin controls, server-side tenant membership and capability checks |
| OIDC provider → identity resolver | issuer metadata, tokens, claims, key rotation, subject | Exact issuer/audience, signature and time validation, nonce/state/PKCE, stable issuer+subject mapping |
| Gateway → data stores | route parameters, async callbacks, stale identity context | Tenant-scoped repository APIs and authorization in the same transaction as protected operation |
| Gateway → worker | job payload, lease token, artifact handles | Worker identity, short-lived lease, job/tenant binding, expiry and generation checks |
| Worker → artifact store | upload metadata, filenames, content, claimed job/tenant | Lease validation, opaque server-generated object key, size/type limits, digest verification |
| Document workflow → project data | project IDs, grants, proposals, document contents | Canonical project tenant owner, actor authorization, content validation and audit |
| DCP → external application/service | service tokens, callbacks, event payloads | Explicit service identity, audience, scope, versioned contracts and replay protection |
| Build/runtime → host OS | repository source, dependencies, scripts, environment, network | Explicit trust/approval, fixed argv, sandbox boundary; unsupported isolation remains blocked |
| CI/release → repository/artifact | dependencies, workflow changes, build outputs | Least-privilege workflow permissions, pinned actions, provenance and artifact integrity |

## 3. Threat register

| ID | Threat | Impact | Required mitigations | Acceptance evidence |
|---|---|---|---|---|
| T-01 | Tenant ID spoofing or selector substitution | Cross-tenant disclosure/mutation | Tenant ID is selector only; resolve active membership server-side for every operation | HTTP tests substitute tenant and resource IDs |
| T-02 | Insecure direct object reference | Jobs/artifacts/projects exposed by guessed IDs | Tenant-scoped lookup at storage boundary; non-disclosing errors | Two-tenant ID substitution tests for get/list/update/delete/download |
| T-03 | List, count, cursor or search leakage | Private metadata disclosure | Apply tenant predicate before pagination, aggregation and filtering | Cross-tenant pagination/count/search tests |
| T-04 | Stale membership after revocation | Revoked user continues protected action | Membership check in protected transaction; define revocation serialization point | Concurrent revoke-vs-write/read tests |
| T-05 | Worker confused deputy | Worker accesses another tenant's job | Worker principal has no global tenant authority; validate active job lease for each operation | Forged/mismatched/expired/reassigned lease tests |
| T-06 | Lease TOCTOU / replay | Stale worker completes or uploads after reassignment | Lease generation/token, expiry, atomic compare-and-set, idempotency | Expiry/reassignment race tests |
| T-07 | Artifact ownership/path confusion | Unauthorized download or filesystem escape | Server-generated opaque keys, strict job→tenant join, digest check, path-safe storage | Cross-tenant download and traversal/tamper tests |
| T-08 | Orphaned or ambiguous legacy ownership | Data silently assigned to wrong account | Authoritative-only backfill; quarantine; no default tenant | Orphan/conflict migration fixtures and reconciliation report |
| T-09 | OIDC issuer/subject confusion | Account takeover or identity collision | Exact issuer+subject tuple, strict issuer/audience/signature/time validation | Negative issuer/audience/key/subject tests |
| T-10 | Role or tenant-admin self-escalation | Privilege escalation | Server-side role grant, separation of duties, immutable audit | Self-grant and cross-tenant admin tests |
| T-11 | Session fixation/replay/revocation gap | Unauthorized session reuse | Hashed session identifiers, rotation, expiry, revocation, CSRF and origin checks | Replay/logout/expiry/CSRF tests |
| T-12 | Internal service confused deputy | Cross-application data access | Audience-bound service identity, explicit scope and domain API ownership | Wrong-audience/scope and replay tests |
| T-13 | Event/log side-channel | Data leakage through stream, error, trace or cleanup | Parent ownership join, payload redaction, tenant-aware subscriptions | Event/log/trace negative tests |
| T-14 | Untrusted build or plugin execution | Host compromise or secret exfiltration | Inert import, approval gates, isolated execution; no unsupported sandbox claim | Hostile fixture and real platform acceptance |
| T-15 | Secret leakage | Credential compromise | Secret redaction, short-lived scoped credentials, no secrets in job env/artifacts | Canary-secret tests and log/artifact scans |
| T-16 | Audit tampering or omission | Loss of accountability | Append-only or tamper-evident audit, actor/action/resource/correlation metadata | Mutation denial, sequence and integrity tests |
| T-17 | Migration interruption or partial rollout | Data loss or mixed authorization state | Idempotent migration ledger, checksums, checkpoints, backups, fail-closed transition | Kill/restart/resume and restore drills |
| T-18 | Resource exhaustion / tenant starvation | Availability degradation | Per-tenant quotas, bounded payloads, rate limits, fair scheduling | Load, quota bypass and noisy-neighbor tests |
| T-19 | CI supply-chain compromise | Malicious code or artifact release | Least-privilege workflows, pinned dependencies/actions, SBOM and provenance | Workflow permission audit and artifact attestation |
| T-20 | Fail-open on dependency outage | Unauthorized access during outage | Identity/policy/storage/lease unavailability denies protected action | Fault injection for unavailable dependencies |

## 4. Abuse cases that must be tested

1. Tenant B replaces every Tenant A resource ID in URL, body, query, cursor, event subscription, artifact handle and document project reference.
2. A revoked member races a write, cancellation, download, export, role change and session refresh.
3. A worker presents a valid lease token for the wrong job, wrong tenant, old generation, expired lease or already reassigned job.
4. A worker attempts to enumerate jobs, workers, logs, artifacts or infrastructure without an active lease.
5. A caller reuses an idempotency key across tenants or changes its request body after the first result.
6. A partially migrated store contains NULL, orphan, duplicate, conflicting and malformed owner references.
7. A document grant is revoked while a proposal or write is in flight.
8. An external service sends a replayed event, wrong audience, stale token or forged tenant claim.
9. An imported repository attempts path traversal, symlink escape, environment/secret discovery or unapproved network access.
10. A failure in identity, policy, DB, lease or audit infrastructure attempts to trigger a permissive fallback.

## 5. Risk treatment and launch blockers

- **Critical / High:** must be fixed and re-tested before multi-tenant exposure.
- **Medium:** must have an owner, mitigation, deadline and explicit acceptance authority.
- **Low:** may be accepted only with documented rationale and monitoring.
- Unknown ownership, stale lease acceptance, unscoped private reads/writes, and fail-open authorization are release blockers.
- Target-host OS isolation cannot be inferred from CI or a design document. Keep Terminal Templates disabled until the relevant host acceptance is complete.
- Cloud provisioning and paid provider actions remain disabled; threat-model work does not authorize enabling them.

## 6. Evidence and review requirements

Each threat must map to:
- source module and protected operation;
- security requirement and policy decision;
- automated unit/integration/HTTP/race test;
- exact-head CI result;
- target-host or operational evidence where required;
- finding severity, disposition, owner and residual risk.

This model is a living register. Update it when new routes, stores, workers, integrations, trust boundaries or threat intelligence are discovered. Do not mark a threat mitigated solely because a document or test stub exists.