# Virtual RAM Core Modules

The canonical Core belongs to DCP. Standalone UI, Research OS, Dashboard, CLI and REST are clients/adapters; none owns an independent policy engine.

## Contract slice (implemented in this branch)

- `tools.virtual_ram.contract`: strict validation of inert desired configuration, canonical JSON and SHA-256 digest.
- `schemas/virtual-ram-config.schema.json`: JSON Schema Draft 2020-12 representation of the same version-1 shape.
- `tests/test_virtual_ram_contract.py`: standard-library unit tests for positive, negative, unknown-field and determinism cases.

## Planned modules

1. **Configuration repository** — dedicated VRAM persistence, revision checks and config-only backup/restore.
2. **Capability discovery** — read-only Windows/Linux evidence adapters; no mutation.
3. **Preview engine** — deterministic pure plan/diff from desired configuration plus trusted evidence.
4. **Authorization adapter** — consume DCP verified identity, tenant membership and server-side permissions; never trust browser role claims.
5. **Audit adapter** — use the approved DCP audit contract without duplicating authority or leaking tenant data.
6. **Client adapters** — UI, CLI, REST and Research OS clients calling the same Core contracts.
7. **Host executor** — separate future design/review gate; not part of this branch and never called by DCP server.

## Non-goals

No host probes, shell/subprocess execution, privilege escalation, ZRAM/swap/pagefile changes, kernel/service/package changes, production deployment or cloud provisioning.
