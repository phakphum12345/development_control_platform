# Virtual RAM Core Modules

The canonical Core belongs to DCP. Standalone UI, Research OS, Dashboard, CLI and REST are clients/adapters; none owns an independent policy engine.

## Implemented modules

- tools.virtual_ram.contract: strict validation of inert desired configuration, defensive-copy isolation, canonical JSON and SHA-256 digest.
- tools.virtual_ram.repository: isolated SQLite configuration persistence, optimistic revisions, bounded history, Custom presets and configuration-only backup/restore.
- tools.virtual_ram.discovery: injected, read-only Windows/Linux capability evidence adapters. Hosted tests use mocks; no real host probe is implied.
- tools.virtual_ram.preview: deterministic pure plan/validation output from desired configuration and typed evidence; no host operations or authorization authority.
- schemas/virtual-ram-config.schema.json: JSON Schema Draft 2020-12 representation of the version-1 shape; audit and permission flags are UI preferences, not enforcement switches.

## Planned modules

1. Authorization adapter — consume DCP verified identity, tenant membership and server-side permissions; never trust browser role claims.
2. Audit adapter — use the approved DCP audit contract without duplicating authority or leaking tenant data.
3. Client adapters — UI, CLI, REST and Research OS clients calling the same Core contracts.
4. Host executor — separate future design/review gate; not part of the configuration-only MVP and never called by DCP server.

## Non-goals

No shell/subprocess execution, privilege escalation, ZRAM/swap/pagefile changes, kernel/service/package changes, production deployment or cloud provisioning.
