# WSP-02-05 — Local Project Registry owner binding contract

**Status:** DESIGN / IMPLEMENTATION GATE — no tenant adoption, migration, or runtime authorization is accepted by this document.
**Baseline:** `main@75b6a8b1d90251c2969e3899a78396e8673fae73`
**Issue:** #513 (parent #233 / #230)
**Safety:** Existing OIDC v2 Local Project routes remain fail-closed before registry access. This contract does not enable project execution, host filesystem mutation, cloud provisioning, or tenant access.

## 1. Source findings

The current `LocalProjectRegistry` in `tools/local_runner_agent/local_project.py` persists a version-1 JSON document containing `roots` and `projects`. Root records carry a host path and creation time. Project records carry a root reference, canonical path/relative path, project/workspace identifiers, source fingerprint and timestamps. The inspected schema has no immutable host-owner, source-owner, or tenant-owner fields.

The current registry is deliberately local-first: enrollment requires a trusted local selection, canonical absolute directory, containment beneath an enrolled root, and a bounded read-only fingerprint. It does not execute source or accept a browser-supplied host path.

The canonical identity contract is already represented separately by the v2 trusted identity context and identity store/resolver. The resolver accepts verified issuer + subject from a trusted server-side caller and resolves principal, personal tenant and active membership. It is explicitly not wired into Gateway request handling. A selected tenant ID is selection context, not authority; membership must be resolved freshly from the authoritative identity store.

The OIDC Local Project route guard deliberately denies before registry access while tenant ownership is unverified. PR #409's regression coverage must remain intact.

## 2. Ownership domains — never collapse these identities

Each registered project must distinguish three independent ownership facts:

1. **Host owner** — the local DCP installation/principal that explicitly enrolled the host root. This is the authority to inspect that local path on that host only. It is not a tenant grant.
2. **Source owner** — provenance of the source snapshot: local-folder enrollment or a verified repository source identity (provider/installation/repository/ref/commit as applicable). Source provenance does not grant access to a tenant or host.
3. **Tenant adoption** — an explicit, auditable decision that attaches a specific immutable project snapshot to one canonical tenant and adopting principal under a currently active membership/capability. Local enrollment never implies adoption; adoption never grants arbitrary host-path access.

A project can be host-local and not adopted. A repository snapshot can have verified source provenance and not be tenant-adopted. An adopted project can be read only through a tenant-scoped repository API after fresh membership and resource-owner checks.

## 3. Required immutable record model

The implementation must define versioned, validated records before migration:

- Root: `root_id`, canonical host-local path identity, `host_owner_kind`, `host_owner_id`, created/updated metadata and record version.
- Project: `project_id`, `root_id`, stable `workspace_id`, relative path, canonical source fingerprint, source kind/provenance, `source_owner_kind`, `source_owner_id`, lifecycle state, record version.
- Adoption: separate immutable adoption identity, `project_id`, exact snapshot digest, `tenant_id`, adopting `principal_id`, membership/grant evidence reference, state, timestamps and audit correlation. Adoption must not rewrite host-owner or source-owner fields.
- Legacy/unverifiable rows: explicit `quarantined` state; no inferred host, source, principal or tenant owner.

Owner identity fields are write-once. Changes require a new immutable ownership/adoption event or a separately reviewed migration, never an ordinary update. Tenant and principal IDs must be canonical UUIDs resolved by trusted server-side code. No caller-provided tenant, principal, role, path or worker ID may establish ownership.

## 4. Access contract

- Local host UI/CLI operations may access only roots owned by the authenticated local host owner, after revalidating canonical path, containment and filesystem identity.
- Tenant list/detail/root operations must resolve the verified session (issuer, subject, configured audience), canonical principal, current active tenant membership and tenant-scoped adoption record before touching the host registry or filesystem.
- Tenant collection queries must filter by tenant and owner in the repository query, not list globally then filter in memory.
- Project detail must derive ownership from the adoption record and exact snapshot digest. A project ID, workspace ID, path, source URL, request header or selected tenant alone is never authority.
- Cross-tenant and unknown-owner responses are non-disclosing. Denials happen before registry reload/list/detail, path stat/open, fingerprint refresh, or any filesystem side effect.
- Audit writes are part of the authorization boundary. If required audit persistence is unavailable, fail closed before registry/filesystem access.
- Existing OIDC v2 503/no-registry-access behavior remains until the positive owner/adoption contract is implemented and independently accepted.

## 5. Migration and recovery contract

Do not silently upgrade a live registry on service startup. Provide an explicit offline migration/preview workflow:

1. Read-only inventory of registry version, row counts, malformed records, path validity, duplicate IDs, owner evidence and snapshot digests.
2. Create and verify a private pre-migration backup; record backup digest and migration ID/checksum.
3. Preview every proposed classification. Rows lacking independently verifiable ownership evidence are quarantined, not assigned to the current user or first tenant.
4. Apply an additive, transactional, resumable migration only to a disposable copy in tests. Preserve original IDs and source bytes; reject checksum drift, backup mismatch, partial schema and unknown future versions.
5. Verify read-back, foreign-key/integrity constraints, quarantine counts, exact row/digest preservation and rollback/retry behavior.
6. Require a separately approved operator action for any legacy adoption. No production/local user registry migration is part of this PR.

## 6. Required tests before positive access

- Legacy v1 rows remain inaccessible to OIDC and are quarantined by the explicit migration.
- Host owner A cannot enroll/read/refresh host root B; forged host owner IDs do not change the result.
- Tenant A cannot list, detail, resolve or fingerprint tenant B's adopted project, including ID/workspace/path/source/digest substitution.
- Same project ID with a different snapshot digest is denied; stale snapshot and replaced root/reparse/junction/symlink/path escape are denied before file access.
- Host enrollment without adoption grants no tenant access; adoption without current active membership grants no access.
- Membership revoke, tenant suspension and adoption revoke take effect at the documented serialized authorization boundary.
- Audit-store failure prevents registry and filesystem access.
- Denial tests assert non-disclosing response, no registry reload/list/detail, no filesystem stat/open/fingerprint, no DB mutation and no external side effect.
- Positive two-tenant tests prove tenant A and tenant B can access only their own explicitly adopted snapshots.
- Restart, interrupted migration, backup restore, checksum mismatch, concurrent adoption/revocation and idempotent retry are deterministic on disposable state.

## 7. Dependency correction

Issue #513 currently lists #241 as the canonical project snapshot/source ownership dependency. #241 is titled “End-to-end project import, build, preview and test acceptance” and owns source/ref/SHA and local-folder snapshot revalidation for execution. It is relevant to snapshot provenance, but it is not the canonical identity/tenant ownership contract.

The canonical identity contract is #232 (closed as a contract integration gate), while persistent tenant-scoped resource ownership is #233 and Gateway enforcement is #234. Adversarial no-side-effect acceptance is #235; revocation/serialization races are #236. This issue must consume those contracts without claiming their whole downstream acceptance is complete.

## 8. Explicit non-goals

This design does not wire the identity resolver into Gateway, enable OIDC Local Project routes, grant tenant Runner execution, run migrations against the installed DCP, inspect or modify user project contents, execute project code, change Dashboard permissions, or enable cloud provisioning.

**Exit criterion for this design slice:** independent review agrees on the ownership domains, migration/quarantine semantics, access order and test matrix. Runtime implementation then proceeds as a separate code slice on top of the accepted contract.
