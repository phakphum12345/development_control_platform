# WP00-A — Test Collection and Workflow Evidence (2026-12-05)

**Repository baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`  
**PR evidence head:** `f1192f58613017d1cc6705a9c022d8c0d25bc4ce`  
**Workflow runs:** Validate `47529508239`; Local-first Emulator `47529508247`; Cross-platform Recovery `47529508242`; DCP CEEP Continuous Audit `47529508405`.  
**Scope:** Test-source declaration census and workflow-to-test execution trace. This is not a coverage report, security acceptance or proof that skipped host-only capabilities work.

## 1. Source inventory method and result

The current-main source inventory script is `scripts/audit_test_inventory.py` (blob `74f342445a3628c6cce4a23c6b125e3d0ab09bf8`). It uses Python AST parsing over `tests/test_*.py`; it does not import repository modules, execute tests, or create test databases. The Validate workflow runs it read-only and uploads JSON.

Artifact from Validate run `47529508239`:
- Name: `dcp-test-inventory-f1192f58613017d1cc6705a9c022d8c0d25bc4ce`
- Artifact ID: `15936004108`
- SHA-256: `61124230c1e6f71d9539dbcb9ea12cab7f2b25fcf192453ca16f9dfaf3817d7d`
- Created: 2026-12-05T14:18:22Z; expires 2027-01-04T14:18:22Z.

| AST/source metric | Result |
|---|---:|
| `test_*.py` modules scanned | 119 |
| Parse errors | 0 |
| Test-named function definitions | 1,126 |
| Lifecycle hooks | 111 |
| Skip decorators (skip/skipIf/skipUnless/skipif/xfail) | 30 |
| Runtime skip calls (`self.skipTest` / `pytest.skip`) | 29 |
| Pytest fixtures | 0 |
| Parametrize decorators | 0 |
| Subprocess / process creation call sites | 19 |

The repository path inventory contains 127 files under `tests/`; the AST script intentionally scans only 119 files matching `test_*.py`. Do not describe 119 as the total number of test-directory files.

The AST count of 1,126 named test definitions is not the same measurement as unittest's runtime count. Class inheritance, runtime discovery and test construction can change the collected case count. The inventory itself explicitly says it cannot establish collection, workflow selection, execution, pass/fail or target-host acceptance.

## 2. Exact-head full-suite execution

Both Validate and DCP CEEP ran `python -m unittest discover -s tests -v` on the exact PR head above.

| Workflow / job | Run | Runtime result |
|---|---:|---|
| Validate Control Plane / validate | 47529508239 | `Ran 1148 tests`; `OK (skipped=43)` |
| DCP CEEP Continuous Audit / DCP repository inventory and evidence | 47529508405 | `Ran 1148 tests`; `OK (skipped=43)` |

These are two separate workflow executions of the same full unittest discovery command on the same SHA. They are not two disjoint test sets and must not be added together.

## 3. Workflow-to-test execution map

### Validate Control Plane — run 47529508239

- Runs Python 3.12 dependency installation and pip-audit for the three declared requirements files.
- Checks embedded Dashboard JavaScript syntax with Node 24.
- Runs `python -m unittest discover -s tests -v` (1,148 run; 43 skipped).
- Runs the AST inventory and uploads the JSON artifact above.
- Installs Playwright and Chromium, then exercises local static Dashboard, authenticated Preview Proxy and real-browser Dashboard flows; Firefox and WebKit are also installed and Preview Proxy tests run in those engines.
- Validates registry YAML and JSON Schema.
- Windows dynamic-port launcher integration job passed.
- WP-06 native Windows handle-relative file operations job passed, including the PowerShell 5.1 bootstrap syntax/acceptance step.
- The optional self-hosted Windows runner acceptance matrix job was **SKIPPED**. Its syntax check is not target-host acceptance.

### Local-first Minimal Emulator — run 47529508247

- Linux job passed: local-mode diagnostics, full unittest discovery, Gateway health, unauthenticated 401, authenticated unknown-runner 404, and provisioning-disabled safe defaults.
- Windows 11 job passed: parses local PowerShell launchers, runs setup preflight, starts local Auth Proxy + Gateway, and verifies browser-to-Gateway authentication end-to-end.
- Environment explicitly sets provisioning and owner approval to false; this is local emulator evidence, not cloud provisioning acceptance.

### Cross-platform Recovery Acceptance — run 47529508242

- Windows and Ubuntu matrix jobs both passed the targeted recovery suites: JobStore recovery, Runner checkpoint/recovery API, Local Runner interruption pipeline, heartbeat long-I/O, hardlink containment, Local Auth Proxy authentication/recovery, and Flutter executor policy.
- Linux-only bubblewrap policy, Terminal executor/bubblewrap integration and Linux host-acceptance harness steps ran on Ubuntu and were skipped on Windows by OS condition.
- Those conditional skips are expected platform selection, not proof of Windows equivalents.
- No dedicated self-hosted production/target-host acceptance is established by this matrix.

### DCP CEEP Continuous Audit — run 47529508405

- Passed Local Mode Doctor and bounded project-intelligence checks.
- Generated read-only test-source inventory.
- Ran the same full unittest discovery command: 1,148 run; 43 skipped.
- Uploaded audit evidence.
- This audit job supplements the other workflows; it does not replace their platform-specific jobs.

## 4. Skip and evidence interpretation

1. **43 runtime skips** are the exact observed unittest skip total for the two full-suite runs. The AST census reports 30 skip decorators and 29 explicit runtime skip call sites; these are static source counts and are not expected to equal runtime skipped cases.
2. The optional real Windows NTFS ACL/AppContainer acceptance tests remain opt-in and appeared as skipped in the full suite. The self-hosted Windows runner acceptance matrix was also skipped.
3. A green Windows-hosted CI job proves the executed CI-host checks only. It does not prove the user's own Windows machine, target filesystem, AppContainer policy, or production host configuration.
4. Linux-only sandbox/Terminal steps being skipped on Windows is normal conditional execution; the Ubuntu job ran them successfully.
5. No test coverage percentage, exhaustive route coverage, tenant-isolation PASS, target-host PASS, production readiness or release readiness is inferred here.

## 5. Remaining WP00-A work

- Map every individual Gateway and Local Auth Proxy route/method to its exact handler, session/role/CSRF predicate, tenant selector, parent-owner lookup, scoped store call, transaction boundary, audit event and positive/negative test.
- Expand grouped test references into exact test-function names and link each to the workflow job that actually selects it.
- Explain the 8-file difference between the 127-file `tests/` path inventory and 119 `test_*.py` AST modules (the current counts are not interchangeable).
- Reconcile the complete 11-workflow inventory against every job, conditional, matrix, artifact and acceptance boundary.
- Finish Dashboard action-to-API-to-authz-to-test trace and stale-document classification.

**Gate:** WP00-A / Issue #231 remains IN_PROGRESS. No runtime, schema, identity, authorization, secret, cloud, deployment, runner-enrollment or production-data change was made by this evidence tranche.


## 6. Exact test-directory reconciliation and workflow job topology

This section is a second, explicit reconciliation against the recursive Git tree at `main@7fce61318e62593371de888e08b5b676e17ee12a`. The `tests/` directory contains exactly **127 files**: **119 Python modules matching `test_*.py`**, plus these eight files intentionally outside that AST scanner's filename filter:

| File | Type | Role / execution boundary |
|---|---|---|
| `tests/browser_smoke.mjs` | Node ESM | Browser smoke harness; not a Python unittest module |
| `tests/emit_runner_bootstrap_scripts.py` | Python helper | Emits bootstrap scripts; helper, not a `test_*.py` test module |
| `tests/live_gateway_preflight.py` | Python helper | Live Gateway preflight utility; not a `test_*.py` test module |
| `tests/test_dashboard_dynamic_port.ps1` | PowerShell | Windows dynamic-port launcher integration test |
| `tests/test_dashboard_launcher.ps1` | PowerShell | Windows launcher integration test |
| `tests/test_local_runner_bootstrap.ps1` | PowerShell | Local Runner bootstrap test |
| `tests/windows_wp06_target_host_acceptance.py` | Python acceptance harness | Explicit target-host acceptance entry point; not named `test_*.py` |
| `tests/work_playlist.test.cjs` | Node CommonJS | Work Playlist browser/planner tests; not a Python unittest module |

Therefore the eight-file difference is fully explained by language, helper/acceptance-harness purpose, and filename convention. It is not evidence of missing or deleted test files. It also means the AST inventory is deliberately a Python `test_*.py` source census, not a universal test runner inventory.

### Workflow file → actual job IDs → platform / matrix / gate / artifact

The following job IDs were read from each workflow's `jobs:` block on the same main baseline. Trigger names are summarized separately from job IDs to avoid treating YAML event declarations as jobs.

| Workflow | Triggers | Job IDs | Matrix / platform / gate | Artifact behavior |
|---|---|---|---|---|
| `cloud-gateway-live-smoke.yml` | Manual only | `live-gateway-readonly-smoke` | Runs only when `enable_live_readonly_smoke == true`; read-only live smoke | No artifact upload |
| `cross-platform-recovery.yml` | PR, push, manual | `recovery-tests` | Ubuntu + Windows OS matrix; Linux-only bubblewrap/Terminal steps are conditionally selected on Linux | No artifact upload |
| `dcp-automation-controller.yml` | PR, schedule, manual | `plan-work-queue` | Queue planning only; does not execute, write, approve or merge queued work | Uploads planner output with `actions/upload-artifact@v4` |
| `dcp-ceep-continuous-audit.yml` | PR, push, manual | `repository-audit` | Full tests are conditional on manual input `run_full_tests`; final evidence step uses `always()` | Uploads audit evidence with `actions/upload-artifact@v4` |
| `deploy-pages.yml` | Manual only | `deploy` | Requires `confirm_deployment == true`; deployment remains a separately gated action | No artifact upload |
| `local-first-emulator.yml` | PR, push, manual | `linux-minimal-emulator`, `windows-11-launcher-emulator` | Separate Linux minimal emulator and Windows 11 launcher/Auth Proxy + Gateway E2E jobs | No artifact upload |
| `macos-cloud-runner.yml` | Manual only | `request-cloud-runner` | Requires manual input plus both repository variables `DCP_CLOUD_RUNNER_PROVISIONING_ENABLED == 'true'` and `DCP_CLOUD_RUNNER_OWNER_APPROVED == 'true'` | No artifact upload |
| `package-release.yml` | PR, manual, release | `package` | Windows packaging job; package build is not signature trust or publish approval | Uploads package output with `actions/upload-artifact@v4` |
| `static.yml` | Manual only | `notice` | Static notice; no build/deploy job | No artifact upload |
| `validate-control-plane.yml` | PR, push, manual | `validate`, `windows-launcher-integration`, `wp06-handle-relative-windows-smoke`, `windows-runner-smoke-test` | Linux validation; Windows launcher integration; WP-06 Windows smoke; optional self-hosted runner matrix has two configured labels and runs only for manual dispatch with `run_self_hosted_windows_acceptance == true` | Validate uploads test-inventory artifact; other job artifacts are not inferred |
| `windows-psec-host-acceptance.yml` | PR, push, manual | `windows-psec-host-acceptance` | Windows PSEC acceptance harness; evidence finalization uses `always()` | Uploads acceptance evidence with `actions/upload-artifact@v4` |

**Interpretation boundaries**

- Workflow/job existence is not evidence that the job ran. Use the exact run ID, head SHA, job conclusion and artifact digest for each execution claim.
- Conditional steps and matrix exclusions must be reported as SKIPPED/NOT APPLICABLE rather than silently counted as PASS.
- `windows-runner-smoke-test` is an optional self-hosted acceptance path. A hosted Windows launcher job does not substitute for a self-hosted target-runner acceptance.
- `windows-psec-host-acceptance.yml` is a separate workflow and its presence does not establish a supported user target-host result unless its qualifying run and evidence artifact are present.
- `deploy-pages.yml`, `macos-cloud-runner.yml` and live smoke remain explicit action gates. Inventory work must not dispatch them or change their approval variables.
- This section documents topology only; it does not claim complete test selection, exhaustive coverage, tenant isolation, production readiness, or release authorization.
