# WSP-01G — Resource Ownership Enforcement

**Status:** DESIGN / IN_PROGRESS — current ownership gaps remain until source implementation is audited  
**Baseline:** `main@a9407522c8ad9a92411868d9c431d93a94bf1e0e`

## 1. Canonical ownership rule

Every private resource root has exactly one immutable tenant owner. Platform-owned resources must use an explicit owner-kind discriminator. NULL is not a shared-resource marker. Child resources inherit ownership only through a verified parent relation or a consistency-enforced composite key.

## 2. Ownership and enforcement matrix

| Resource | Canonical owner | Required storage enforcement |
|---|---|---|
| Tenant / membership | Tenant ID + principal ID | Unique membership; current status and role |
| Runner registration | Tenant ID or explicit platform owner-kind | Scoped get/list/mutate and idempotency |
| Job | Immutable tenant ID | Tenant predicate on all repository methods |
| Job event/log | Parent job tenant | Parent join or composite FK; no orphan read |
| Artifact | Parent job tenant | Job binding, lease-bound upload, scoped open/download |
| Worker registry | Platform-owned inventory unless explicitly tenant-enrolled | Platform-only inventory; no standing tenant authority |
| Lease | Job tenant + worker + generation | Fenced, expiring and job-specific |
| Infrastructure resource | Tenant ID or explicit platform owner-kind | Tenant-scoped lifecycle and audit |
| OIDC session | Principal ID derived from issuer+subject; exact issuer, client audience and environment namespace | Tenant resolved per request; session is not tenant authority |
| Document project/workflow | Project tenant | Project/grant/proposal authorization |
| Local project/workspace | Tenant and principal owner | Opaque IDs; approved root and path containment |

## 3. Repository API rules

- Require tenant context as an explicit typed argument for tenant-owned operations.
- Avoid global `get_by_id` methods for private resource classes.
- Make list/count/search methods tenant-first; never query globally and filter in memory.
- Use composite uniqueness/foreign keys where denormalized ownership is stored.
- Enforce immutable owner fields after creation except through a reviewed transfer workflow.
- Make background cleanup, retry, scheduler, export and event handlers use the same scoped APIs.
- Return non-disclosing errors for cross-tenant IDs.
- Record audit decisions for privileged and sensitive mutations.

## 4. Platform-owned and shared resources

Shared infrastructure, global worker inventory and platform configuration require explicit ownership classification, privileged read/write policy, and audit. Sharing a resource with a tenant is an explicit grant; it does not change canonical ownership. Tenant admins cannot grant platform ownership or global capabilities.

## 5. Acceptance

Search for every unscoped repository method and call site; either remove it, constrain it to platform-only code, or justify it with an explicit owner-kind and authorization proof. Test all resource types with two tenants, including list/count/pagination, child resources, background operations and stale worker leases.