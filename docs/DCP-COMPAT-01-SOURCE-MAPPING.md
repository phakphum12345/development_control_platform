# COMPAT-01 — Current project-detection source map and output contract

Status: current-main source inventory and read-only discovery contract candidate. This does not claim that DCP can certify compatibility across operating systems, architectures, runtimes or providers.

## Source baseline

`main@501693dbea995ef22628609585f291cd656a2d79`

Canonical existing components:
- `tools/project_intelligence.py`: bounded, read-only repository/workspace inventory and root-manifest framework inference.
- `tools/dcp_project_intelligence.py`: CLI wrapper; emits JSON from the existing discovery function and may attach a deterministic implementation plan. It does not execute the plan.
- `tools/universal_runner_factory.py`: validates an inferred runner profile and emits a deterministic dry-run proposal; no provisioning, install or process launch.
- `tests/test_project_intelligence.py`: covers supported framework detection, ignored directories, split Python requirements, scan-limit UNKNOWN, invalid root, React/Vite, Vue/Next/Angular, Flutter/Python/static web, secrets, unknown readiness, symlinked manifests, dry-run determinism and rejection of shell operators.
- Product/package references: `docs/DCP-WORKSPACE-PROJECT-STUDIO-WORK-PACKAGES.md`, `docs/DCP-IMPLEMENTATION-ROADMAP.md` and `docs/DCP-MASTER-FEATURE-BACKLOG.md`.

Do not create another framework detector, project importer, package installer or runner planner. Import/source identity and immutable snapshot ownership remain with #241.

## What is actually detected

The current scanner:
- walks a bounded workspace tree without following symlinks, ignores generated/dependency/private paths and excludes secret-like files;
- records languages, architecture-area counts, manifest paths, supported marker families and a bounded sample of paths;
- recognizes manifest ecosystems including Python, Node, Flutter, Rust, Go, Java, Ruby, PHP and container build files;
- infers common root-manifest framework labels for Angular, Next.js, React/Vite, Vue/Vite, Flutter, Python, FastAPI, Django, Flask and static HTML/CSS/JS;
- records selected declared Node/Dart/Python version constraints, package manager/lockfile hints and names of package scripts;
- emits deterministic command templates in a dry-run runner profile and requires explicit approval before any separately authorized execution.

The scanner's framework inference reads only supported root manifests (plus the top-level Python requirements files it explicitly collects). The broad inventory may see nested manifests, but that does not mean the detector has resolved a monorepo workspace graph or proved every package is compatible.

## Status semantics — important

The discovery result's `status=pass` means only that the bounded structural inventory completed without truncation and a supported manifest was detected. It does **not** mean:
- dependencies resolve or lockfiles are consistent;
- an SDK/runtime/compiler is installed or satisfies the declared version;
- a target OS/CPU/ABI is supported;
- native extensions or system libraries are available;
- the generated build/test commands execute successfully;
- the project can be built, tested, previewed, installed or deployed.

The nested `framework_detection.toolchain_readiness` remains `NOT_CHECKED` and `execution_performed` is always `false`. The runner plan has `execution_mode=dry-run`, network disabled by default, workspace isolation required, secrets never injected by discovery and owner approval required for any future execution. Keep these semantics unchanged until the respective capability and host evidence exists.

## Gaps that belong to later compatibility slices

| Capability | Current state | Owner |
|---|---|---|
| Immutable Git SHA/local snapshot identity and source fingerprint | Import pipeline owns source snapshot and provenance; discovery output itself is not a substitute | #241 / #435 |
| Multi-package workspace/monorepo relationships | Not fully resolved by root-manifest inference | #496 / #497 after #241 |
| Declared vs resolved/transitive dependency graph and lockfile integrity | Not evaluated; lockfile name only informs package-manager hint | #497 / #244 |
| Installed runtime/SDK/compiler versions | Not checked by discovery | #497 / #506 where target readiness is reused |
| Target OS/architecture/ABI/native-library constraints | No evidence-bound target compatibility decision in the current detector | #497 |
| API/authentication/data-format/provider version compatibility | Domain-specific contract comparison remains unimplemented | #498 |
| Feasibility report, read-only preflight and source-change revalidation | Not currently a canonical cross-domain compatibility result | #499 |

## Canonical discovery result schema

This change adds `schemas/project-intelligence-result.schema.json` as a strict contract for the existing `discover_project()` output. It locks the current v1 fields and explicitly disallows undeclared `compatibility_status`/authority fields from being added to the discovery output without a versioned change. The regression tests validate the existing result shape and prove that inventory PASS is not toolchain or compatibility support.

This is an output contract for the existing detector, **not** the final source-bound compatibility assessment envelope. The latter must bind the immutable source SHA/snapshot fingerprint from #241, target profile and resolver/tool versions before any PASS result can be accepted.

## Safety and next dependencies

- Static discovery only; no manifest scripts, dependency resolvers, package installs, network fetches, shell, credentials or host mutation.
- Do not add toolchain readiness to this schema until the relevant trusted probe, Runner identity, OS isolation, exact source snapshot and evidence freshness are available.
- #496 can close only after the source-to-snapshot binding and source-map update are reconciled against #241.
- #497 consumes immutable source snapshots and shared SBOM/dependency controls from #244; no duplicate scanner/installer.
- #498 reuses #232/#234/#245 service boundaries; it does not own credentials or provider accounts.
- #499 combines evidence read-only; dynamic checks remain gated by #239/#240/#241 and approved local Runner policy.
