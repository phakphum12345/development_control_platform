# DCP Documentation Index
- [ARCHITECTURE AND DEPENDENCY MAP](DCP-ARCHITECTURE-AND-DEPENDENCY-MAP.md) — current-main inventory and acceptance evidence.
- [TEST AND ACCEPTANCE MATRIX](DCP-TEST-AND-ACCEPTANCE-MATRIX.md) — current-main inventory and acceptance evidence.
- [REQUIREMENTS TRACEABILITY](DCP-REQUIREMENTS-TRACEABILITY.md) — requirements mapped to source/tests/workflows.
- [IMPLEMENTATION STATUS](DCP-IMPLEMENTATION-STATUS.md) — source-backed status summary.
- [REPOSITORY INVENTORY](DCP-REPOSITORY-INVENTORY.md) — repository structure and component inventory.
- [DCP Master Engineering and Acceptance Plan](DCP-MASTER-ENGINEERING-AND-ACCEPTANCE-PLAN.md) — master dependency map, workstream register, acceptance gates, evidence requirements and change-control rules.
- [WSP-01L Threat Model](WSP-01L-THREAT-MODEL.md) — tenant/control-plane trust boundaries, threat register and adversarial abuse cases.
- [WSP-01M Authorization and Privilege Matrix](WSP-01M-AUTHORIZATION-AND-PRIVILEGE-MATRIX.md) — least-privilege roles, capabilities, route enforcement and revocation semantics.
- [WSP-01N Audit and Security Event Contract](WSP-01N-AUDIT-AND-SECURITY-EVENTS.md) — event envelope, integrity, privacy, delivery and audit acceptance.

## Existing architecture and operating documents
- [DCP-CEEP v1.0 Protocol](DCP-CEEP-PROTOCOL.md) — mandatory execution, evidence, resilience, reporting, continuity and merge gates.
- [DCP Security and Safety Policy](DCP-SECURITY-AND-SAFETY-POLICY.md) — local-first defaults, execution safety and infrastructure restrictions.
- [Unified Backend Multi-Account Architecture](UNIFIED-BACKEND-MULTI-ACCOUNT-ARCHITECTURE.md) — all-account access and separate application-domain ownership.
- [DCP Acceptance Test Plan](DCP-ACCEPTANCE-TEST-PLAN.md) — product, runtime and release acceptance.
- [DCP Remaining Work Inventory](DCP-REMAINING-WORK-INVENTORY.md) — historical source-driven work package inventory; reconcile against current main before relying on status.
- [DCP WP-01B Gateway/Proxy Route Crosswalk](DCP-WP01B-GATEWAY-PROXY-ROUTE-CROSSWALK.md) — route families and security test matrix.
- [WSP-01D Resource Ownership Inventory](WSP-01D-RESOURCE-OWNERSHIP-INVENTORY.md) — pending identity-chain resource inventory and tenant migration plan (PR #224; not yet in main).

## Maintenance rule

Every Work Package must update the relevant implementation, requirements, test and acceptance documentation. Preserve historical audit records; append dated, exact-SHA checkpoints rather than rewriting old evidence. If a document conflicts with source code or a newer exact-SHA checkpoint, mark the older statement stale and reconcile it through a reviewed change.
