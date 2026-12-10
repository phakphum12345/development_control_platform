# Virtual RAM Core Modules

The canonical Core belongs to DCP. Standalone UI, Research OS, Dashboard, CLI and REST are clients/adapters; none owns an independent policy engine.

## Contract slice (implemented in this branch)

- `tools.virtual_ram.contract`: strict validation of inert desired configuration, defensive-copy isolation, canonical JSON and SHA-256 digest.
- `schemas/virtual-ram-config.schema.json`: JSON Schema Draft 2020-12 representation of the version-1 shape; audit and permission flags are explicitly UI preferences, not enforcement switches.
- `tests/test_virtual_ram_contract.py`: unit tests for positive/negative cases, malformed mappings, Unicode, immutable construction, canonical set ordering and digest behavior.
- `tests/test_virtual_ram_schema.py`: schema conformance tests for valid and rejected configurations.
- `tools.virtual_ram.repository`: dedicated SQLite repository for configuration, optimistic revisions, bounded history, named Custom presets and config-only backup/restore. It does not use RunnerStore, identity tables or shared operational databases.
- `tests/test_virtual_ram_repository.py`: disposable-database tests for atomic revision conflicts, concurrent writers, bounded history, rollback, preset round trips, backup integrity and restore isolation.

## Planned modules

1. **Capability discovery** — read-only evidence adapters; remote-device collection remains deferred until a trusted, authenticated, provenance-verified read-only collector boundary is accepted.
3. **Preview engine** — deterministic pure plan/diff from desired configuration plus trusted evidence.
4. **Authorization adapter** — consume DCP verified identity, tenant membership and server-side permissions; never trust browser role claims. Authorization cannot be disabled by configuration.
5. **Audit adapter** — use the approved DCP audit contract without duplicating authority or leaking tenant data. Mandatory audit recording cannot be disabled by configuration.
6. **Client adapters** — UI, CLI, REST and Research OS clients calling the same Core contracts.
7. **Host executor** — separate future design/review gate; not part of this branch and never called by DCP server.

## Non-goals

No host probes, shell/subprocess execution, privilege escalation, ZRAM/swap/pagefile changes, kernel/service/package changes, production deployment or cloud provisioning.
