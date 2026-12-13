# UI/UX Specification — Repository and Automation Center

## 1. Information architecture

Add one DCP Dashboard section: **Automation Center**. Use the existing Dashboard shell, navigation and route conventions; do not replace the Dashboard or create a separate identity/session system.

Suggested subviews:
1. Overview
2. Runtime Manager
3. Plugin Catalog
4. Installed Plugins
5. Account Connections
6. Job Builder
7. Job Queue and History
8. Approval Center
9. Evidence and Audit
10. Settings and Policies

## 2. Overview

Display:
- selected default runtime (not an implicit execution target);
- registered Local Agents and last-seen/health;
- GitHub connection and authorized repository summary;
- installed plugin count and trust/quarantine state;
- queued/running/blocked/failed jobs;
- pending approvals;
- provider outages and rate-limit warnings;
- latest verified evidence and last successful checkpoint.

Every count is scoped to the caller's authorized tenant. Empty, stale and unavailable data must be visibly distinct.

## 3. Runtime selector

Controls:
- Local
- GitHub
- Hybrid

For each option display required capabilities, availability, trust/health, permissions, cost/latency considerations and blockers. Selecting a runtime does not register a device, connect an account, authorize a workflow or start a job.

Hybrid mode opens a DAG editor with per-step runtime selection and explicit artifact edges. Do not represent a Hybrid job as an uninspectable toggle.

## 4. Plugin Center

Catalog cards show:
- provider/plugin name and publisher;
- version and compatibility;
- verification/trust status;
- requested scopes and data access;
- read/write/delete/admin capability labels;
- last reviewed/update date;
- permissions, rate limits and known warnings;
- install/configure/enable state.

Custom OpenAPI import shows a validation report and quarantines all imported operations until reviewed. A user must explicitly select allowed operations; dangerous methods are never auto-enabled.

## 5. Account Connections

Show provider identity, account label, connection owner, granted scopes, expiry, last health check and status. Provide Connect, Reauthorize, Test, Rotate (where applicable) and Disconnect actions. Never display token values or full authorization headers. Explain when provider-side revocation is unsupported or failed.

## 6. Job Builder and preview

Require:
- job name/goal;
- runtime mode;
- steps and dependencies;
- provider/plugin/connection selection;
- inputs and output schemas;
- artifact classification/transfer;
- timeout, retry and cancellation behavior;
- approval level.

Before submit, show a deterministic preview: planned actions, target accounts/resources, data movement, permissions, cost/quota, side effects, warnings, blockers and exact approvals required.

## 7. Job status

Show state, step graph, runtime, attempt, lease expiry, provider run link, checkpoint freshness, cancellation status and evidence. Use distinct labels for QUEUED, RUNNING, BLOCKED, FAILED, CANCEL_REQUESTED, CANCELLED, SUCCEEDED, UNKNOWN and QUARANTINED. Do not show a green success state until evidence verification passes.

## 8. Approval Center

Show requestor, tenant, action, provider/account, resource scope, risk, exact plan digest, expiration and evidence. Approval is bound to that plan digest; any plan change invalidates approval. Where independent approval is required, the initiating actor cannot approve their own request.

## 9. Evidence and audit

Display immutable references and digest verification status for:
- plan and config revisions;
- source repository/ref/SHA;
- plugin and adapter versions;
- provider run IDs;
- input/output artifact digests;
- approvals and policy decisions;
- check results and timestamps;
- cancellation and cleanup evidence.

Sensitive payloads are redacted or inaccessible according to policy. Audit is mandatory even if an optional audit-view preference is disabled.

## 10. Accessibility and responsive behavior

- All controls keyboard accessible with visible focus.
- Semantic headings, labels and table headers.
- Screen-reader announcements for async job state changes.
- No status communicated by color alone.
- Responsive layout for desktop/tablet/mobile.
- Confirm destructive/disconnecting actions and clearly identify irreversible provider-side effects.
- Preserve user input on recoverable network errors without replaying a state-changing request.

## 11. Empty and error states

Explain the next safe action for no Local Agent, no connected provider, missing scope, stale connection, quarantined plugin, unavailable runtime, rate limit, stale checkpoint and insufficient approval. Never present missing data as zero or success.
