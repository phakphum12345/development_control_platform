# WSP-01B — Identity Store Inventory and Migration Boundary

**Status:** Source inventory and synthetic migration implementation candidate. Not approved for a live database.
**Baseline:** `b805b4acad967116d124ed0b8b4ef49e451c4d6a`
**Scope:** Identify the current SQLite ownership boundary before any runtime wiring or data migration.

## 1. Source inventory

| Store | Current implementation | Ownership / lifecycle | WSP-01B decision |
|---|---|---|---|
| Runner lifecycle | `tools/cloud_gateway/store.py::RunnerStore` | Caller-configured path, default `dcp-gateway.sqlite3`; constructor creates runner/audit/nonce tables and each operation opens a short-lived connection | Do not add identity tables here by default; this is runner lifecycle state |
| OIDC sessions | `tools/cloud_gateway/oidc_session_store.py::OIDCSessionStore` | Separate path supplied to constructor; owns OIDC transactions and server-side sessions | Do not treat session subject/role as canonical tenant identity |
| Identity schema candidate | `tools/cloud_gateway/identity_migrations.py` | New explicit migration helper accepts a caller-owned SQLite connection; it does not open paths or discover stores | Keep isolated until a dedicated identity-store owner/path and backup/restore lifecycle are approved |

## 2. Contract alignment

The WSP-01A identity context contract permits an opaque subject up to 255 printable ASCII characters. The SQLite migration enforces the same upper bound and rejects control/non-ASCII characters. Issuer + subject is the unique external identity key; subject comparison remains case-sensitive and issuer must be HTTPS.

## 3. Migration guarantees in this candidate

- Additive identity tables only; no existing runner, job, project, session or resource rows are rewritten.
- A version/checksum ledger detects unknown future versions and checksum drift.
- Issuer values are HTTPS printable-ASCII URIs without raw whitespace/control/non-ASCII characters; issuer + subject remains an exact case-sensitive key.
- Legacy quarantine cannot label a resource `verified_owner`; that state is unavailable until a separate evidence-backed owner-mapping contract exists.
- One `BEGIN IMMEDIATE` transaction; partial/interrupted migration rolls back.
- Existing unrelated rows are preserved.
- Unversioned or partial identity tables fail closed; no adoption or destructive repair.
- Foreign keys, tenant-role constraints, personal-tenant uniqueness and append-only credential-free identity audit constraints are database-enforced.
- Tests use disposable in-memory SQLite databases only.

## 4. Explicitly not accepted

This package does not select a production/local identity database path, alter Gateway startup, run an automatic migration, migrate existing OIDC sessions, attach legacy resources to tenants, quarantine actual user data, or prove backup/restore or target-host behavior. Those require a separate store ownership decision, inventory of all resource stores, backup/restore evidence and explicit operator approval.

## 5. Next acceptance slice

Before runtime integration: decide the dedicated identity-store lifecycle; enumerate every resource store and its owner key; define a read-only legacy inventory and quarantine plan; add backup/restore and target-host migration evidence. Only then may a later package wire trusted identity resolution and fresh membership checks into Gateway operations.
