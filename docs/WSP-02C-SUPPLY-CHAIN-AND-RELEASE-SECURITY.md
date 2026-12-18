# WSP-02C — Software Supply-Chain and Release Security

**Status:** DESIGN / IN_PROGRESS — signing/provenance implementation and release acceptance remain separate  
**Baseline:** `main@b805b4acad967116d124ed0b8b4ef49e451c4d6a`

## 1. Goals

Protect source, dependencies, workflows, build environments and release artifacts from unauthorized modification. Establish evidence linking source SHA, workflow identity, toolchain, dependencies and produced artifact.

## 2. Source and dependency controls

- Require reviewed changes and protected main branch.
- Pin third-party Actions to immutable commit SHAs where feasible; audit workflow permissions and reusable workflow trust.
- Use lockfiles and reproducible dependency resolution where supported.
- Scan vulnerabilities and licenses with documented severity policy and exception expiry.
- Generate SBOM for release artifacts and preserve tool/version metadata.
- Treat downloaded source, package scripts, plugins and build outputs as untrusted until verified.
- Do not run dependency lifecycle scripts without the required approval and execution boundary.

## 3. Build provenance

Record:
- source repository and exact commit SHA;
- workflow file and run ID;
- builder identity and environment;
- toolchain and dependency lock digest;
- build parameters and policy version;
- artifact digest and SBOM reference;
- signing identity and verification result where signing is implemented.

A digest alone proves byte equality, not who built the artifact. A signature proves only what its trust policy and key custody establish.

## 4. Signing and release authority

- Define which artifacts require signatures and which authority may sign them.
- Protect private signing keys in an approved secret/key facility.
- Sign only authorized builds after required checks and provenance validation.
- Verify signature chain, identity, timestamp and artifact digest before publish/install.
- Reject unsigned, invalid, expired or untrusted signatures where policy requires signing.
- Do not use a self-signed certificate as public trust.
- No signing secrets or GitHub Secrets changes are authorized by this document.

## 5. Workflow hardening

- Minimize GITHUB_TOKEN permissions per workflow/job.
- Restrict untrusted pull-request code from accessing secrets.
- Pin actions and audit artifact handoff between jobs.
- Use ephemeral builders or documented isolation and clean workspaces.
- Avoid mutable tags for release inputs.
- Preserve workflow logs and artifacts with access and retention controls.

## 6. Acceptance

Require workflow permission audit, dependency/license findings, SBOM generation, provenance verification, signature trust tests, tamper rejection, secret exposure tests and exact-release SHA evidence. Release readiness is not inferred from a green unit-test workflow alone.