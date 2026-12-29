# DCP Universal Automation Center

**Document set:** 1.0.0-draft  
**Repository:** `phakphum12345/development_control_platform`  
**Parent program:** [Issue #230](https://github.com/phakphum12345/development_control_platform/issues/230)  
**Related product:** [Virtual RAM Manager #298](https://github.com/phakphum12345/development_control_platform/issues/298)  
**Authority:** DCP owns shared identity, authorization, policy, audit, job lifecycle and integration contracts.  
**Status:** Architecture and requirements proposal; not proof of implementation or authorization to connect accounts, execute jobs, enroll runners or mutate hosts.

## Purpose

Define one extensible DCP control plane that lets an authorized user choose **Local**, **GitHub**, or **Hybrid** execution per task and connect external websites/services through explicit account authorization and versioned plugins. It is designed to reuse existing DCP Gateway, identity, tenant-scoped stores, job lifecycle, audit, Dashboard and CEEP controls rather than introduce competing subsystems.

The Universal Automation Center is a DCP product surface and orchestration policy layer. It is not a new repository-wide execution authority, a replacement for GitHub, a generic browser credential scraper, or a second VRAM Core.

## Detailed table of contents

- [Current-main source and reuse inventory (2026-12-19)](CURRENT_MAIN_INVENTORY_2026-12-19.md) — exact baseline SHA, reusable DCP components, source/test anchors, missing UAC capabilities and acceptance blockers.
- [Cross-repository reuse and integration map (2026-12-30)](CROSS_REPOSITORY_REUSE_MAP_2026-12-30.md) — source-pinned reuse map for DCP, Research OS, Universal Platform and VCCC; existing issue/PR links, authority boundaries and dependency gates.

1. [Product requirements](PRODUCT_REQUIREMENTS.md)
   - Goals, non-goals, personas, user journeys
   - Functional requirements and measurable acceptance
   - Reliability, accessibility, performance and compatibility requirements
2. [Architecture and ownership](ARCHITECTURE.md)
   - Control plane, execution plane, adapters and trust boundaries
   - Source-of-truth and data ownership matrix
   - Component reuse and no-duplicate-core decisions
3. [Runtime modes](RUNTIME_MODES.md)
   - Local Agent, GitHub Actions and Hybrid execution
   - Capability discovery, scheduling and runtime selection
   - Offline, disconnected and degraded operation
4. [Plugin framework](PLUGIN_FRAMEWORK.md)
   - Plugin manifest, lifecycle, adapter interface and versioning
   - OpenAPI import, webhook/event handling and sandboxing
   - Capability, egress, data and permission declarations
5. [Account authorization and secret management](ACCOUNT_AUTH_AND_SECRETS.md)
   - OAuth authorization-code flow with PKCE where supported
   - GitHub App, delegated user access, API-key exceptions
   - Token storage, refresh, revocation, rotation and audit
6. [API contracts](API_CONTRACTS.md)
   - Versioned endpoints, request/response semantics
   - Authentication, tenant scope, idempotency and errors
   - Webhook signatures, pagination and rate limits
7. [Orchestration and continuity](ORCHESTRATION_AND_CONTINUITY.md)
   - Job state machine, dependency graph and leases
   - Checkpoints, retries, cancellation and recovery
   - CEEP integration and evidence preservation
8. [UI/UX specification](UI_UX_SPEC.md)
   - Automation Center information architecture
   - Runtime selector, Plugin Center and account connections
   - Job monitoring, approval queue and evidence views
9. [Security and threat model](SECURITY_THREAT_MODEL.md)
   - Assets, trust boundaries, threats and controls
   - SSRF, OAuth, token leakage, tenant isolation and worker risks
   - Safety gates and incident response
10. [Test and acceptance strategy](TEST_ACCEPTANCE.md)
    - Unit, contract, integration, adversarial and E2E coverage
    - Cross-platform and browser acceptance
    - Release and non-acceptance conditions
11. [VRAM integration boundary](VRAM_INTEGRATION.md)
    - How the Automation Center discovers and presents VRAM
    - Core ownership, Local Agent boundary and no host mutation
12. [Provider and standards reference](PROVIDER_REFERENCE.md)
    - Official API and identity documentation
    - GitHub, GitLab, Google, Microsoft, Atlassian and generic OpenAPI
    - Standards, security guidance and source freshness rules
13. [Roadmap and traceability](ROADMAP_TRACEABILITY.md)
    - Existing DCP issue dependencies
    - Proposed work packages and sequencing
    - Requirement-to-document-to-test mapping
14. [Decision log](#decision-log)
15. [Glossary](#glossary)

## Core decisions

- **One DCP control plane:** identity, tenant authority, authorization, policy, audit, job state and evidence remain owned by their existing DCP components.
- **Runtime is selectable:** Local, GitHub and Hybrid are explicit execution targets; no implicit fallback to a more privileged runtime.
- **Plugins are adapters:** a plugin can call an external API only for declared capabilities and granted scopes.
- **User authorization is delegated:** connect through provider-supported OAuth or equivalent consent. Do not collect website passwords, browser cookies or session exports.
- **Fail closed:** unknown permissions, identity, provider metadata, capability evidence or runtime health block the relevant action.
- **Preview before side effects:** discovery and plan generation are read-only; write operations require policy and approval gates.
- **Evidence is first-class:** every job binds its actor, tenant, runtime, plugin versions, input/output digests, approvals, run IDs and exact source revisions.
- **No host execution from cloud:** the control plane never executes OS commands on a user's computer. Local work is performed only by a separately authenticated, scoped Local Agent.
- **VRAM remains separate:** the Automation Center is a client of VRAM contracts; it does not own memory policy or host-memory execution.

## Current delivery boundary

The source-backed UAC-00 inventory is recorded in [Current-Main Source and Reuse Inventory](CURRENT_MAIN_INVENTORY_2026-12-19.md). It is an implementation starting point, not proof that the listed runtime capabilities are accepted.

This document set specifies the target architecture and acceptance requirements. It does not assert that Local Agent, OAuth providers, arbitrary website plugins, Hybrid artifact transfer or the UI are already implemented. Existing DCP code and open PRs must be re-inspected before implementation. Existing VRAM issues #302–#304 remain independently tracked.

## Decision log

| ID | Decision | Reason |
|---|---|---|
| UAC-ADR-001 | DCP remains the sole control plane | Prevent duplicate identity, policy, audit and job authority |
| UAC-ADR-002 | Local/GitHub/Hybrid are per-job runtime modes | Make execution location explicit and reviewable |
| UAC-ADR-003 | Provider APIs use user-authorized connections | Least privilege and user ownership |
| UAC-ADR-004 | OpenAPI import is declarative, not executable trust | API descriptions are untrusted input |
| UAC-ADR-005 | Local Agent is outbound-connected and scoped | Avoid exposing user machines to public inbound access |
| UAC-ADR-006 | VRAM is integrated as a separate DCP domain | Preserve the VRAM Core ownership established by #298 |

## Glossary

- **Control plane:** DCP services that authenticate, authorize, plan, schedule and audit work.
- **Execution plane:** Local Agent, GitHub Actions or another explicitly accepted worker.
- **Runtime:** selected execution environment for a job.
- **Plugin:** versioned adapter for an external provider or service.
- **Connection:** user-authorized provider identity and associated encrypted credentials.
- **Capability:** a named operation a plugin or runtime declares and must be granted.
- **Lease:** time-bounded worker authority for one job attempt.
- **Evidence:** immutable or integrity-protected records proving what ran and against which inputs.
- **Hybrid job:** a dependency graph with explicitly declared steps across multiple runtimes.
