import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")
SERVER = (ROOT / "tools" / "cloud_gateway" / "server.py").read_text(encoding="utf-8")


class DashboardContractTests(unittest.TestCase):
    def test_all_tool_views_exist(self):
        for view in ("home", "account", "contact", "project-import", "terminal-studio", "repo", "pr", "user", "workspace", "evidence", "gates", "checkpoint", "audit", "route-colors", "ui-routes", "ui-simulator", "dev-tools", "code-navigator"):
            with self.subTest(view=view):
                self.assertIn('id="' + view + '"', HTML)
        for control in ("repo-load", "pr-load", "user-load", "ws-load", "ws-repo", "ws-branch", "ws-permission", "ws-branches", "ev-check", "gate-eval", "cp-build", "audit-eval", "route-color-save", "route-color-reset", "route-color-export", "route-add", "route-reset", "route-export", "edge-add", "edge-clear", "sim-run", "sim-reset", "sim-download", "dev-tools-copy-status", "code-nav-search", "code-nav-filter", "code-nav-trace-ui", "code-nav-trace-calls", "code-nav-show-ui", "code-nav-compare", "code-nav-run-checks", "code-nav-checkpoint", "code-nav-route-list", "code-nav-mapping", "code-nav-evidence", "terminal-load-templates", "terminal-template-select", "terminal-preview", "terminal-preview-output"):
            with self.subTest(control=control):
                self.assertIn('id="' + control + '"', HTML)

    def test_contact_form_prepares_mailto_without_claiming_delivery(self):
        for expected in (
            'id="contact"', 'id="contact-form"', 'id="contact-compose"',
            'id="contact-clear"', 'id="contact-email-link"',
            'mailto:phakphoum54@gmail.com', 'type="email"',
            'new URLSearchParams({subject,body})',
            'delivery cannot be verified here.',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_independent_infrastructure_gate_controls_are_backend_driven(self):
        for control in (
            "infra-gate-cloud", "infra-gate-cloud-state", "infra-gate-cloud-detail",
            "infra-gate-cloud-toggle", "infra-gate-vm", "infra-gate-vm-state",
            "infra-gate-vm-detail", "infra-gate-vm-toggle", "infra-gates-note",
            "runner-gate-cloud-provisioning",
        ):
            with self.subTest(control=control):
                self.assertIn('id="' + control + '"', HTML)
        for contract in (
            'infraRequest("/infrastructure/gates")',
            'infraRequest("/infrastructure/gates/"+name',
            'window.prompt("Type exactly to confirm: "+phrase)',
            'infraUI.role!=="owner"',
            'cloudGate&&cloudGate.effective_enabled===true',
            'GET /api/infrastructure/gates',
            'POST /api/infrastructure/gates/{cloud_provisioning|vm_creation}',
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, HTML)

    def test_public_research_and_private_github_app_import_are_separate(self):
        self.assertIn("https://api.github.com", HTML)
        self.assertIn("PUBLIC API", HTML)
        self.assertIn("Public GitHub research:", HTML)
        self.assertIn("No token, private repository access", HTML)
        self.assertIn("Private repository reads are separately available only through the authenticated", HTML)
        self.assertIn("does not prove", HTML)

    def test_evidence_requires_full_sha_and_url_for_pass(self):
        self.assertIn("40 hex characters", HTML)
        self.assertIn('r.status==="pass"&&!r.evidence_url', HTML)
        self.assertIn("external result remains unverified", HTML)
        self.assertIn("Readiness UNKNOWN", HTML)

    def test_safe_external_links_and_input_escaping(self):
        self.assertIn('rel="noopener noreferrer"', HTML)
        self.assertIn("const $=id=>document.getElementById(id),esc=", HTML)

    def test_exports_and_checkpoint_tools_exist(self):
        for feature in ("quality-gates.json", "CHECKPOINT.md", "audit-checklist.json", "function checkpoint()", "function gateResult()", "function auditResult()"):
            with self.subTest(feature=feature):
                self.assertIn(feature, HTML)

    def test_project_import_is_authenticated_read_only_and_local_path_free(self):
        for expected in (
            'id="project-import"',
            'id="project-import-github-refresh"',
            'id="project-import-local-refresh"',
            'id="project-import-verify"',
            'id="project-import-inspect"',
            'id="project-import-local-select"',
            'id="registered-projects-count"',
            '"/api/local-projects"',
            '"/api/local-projects/roots"',
            '"/api/github/repositories"',
            'function initProjectImport()',
            'function projectImportCheckSession()',
            'function projectImportVerifyCommit()',
            'function projectImportInspectProject()',
            'Absolute host paths are not returned by the API',
            'Snapshot SHA-256',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)
        self.assertIn("Registered local projects", HTML)
        self.assertIn("Local registry is opt-in", HTML)
        self.assertIn("Write actions", HTML)
        self.assertIn("Disabled", HTML)


    def test_job_queue_exposes_checkpoint_status_and_owner_unknown_reconciliation(self):
        for expected in (
            'data-job-resume=',
            'async function buildJobResume(jobId)',
            'async function buildJobCancel(jobId)',
            'data-job-cancel=',
            'POST /api/jobs/{id}/cancel',
            'RESUME UNKNOWN JOB AFTER WORKER STOPPED AND WORKSPACE CLEANED',
            'previous Runner process',
            'clean its job workspace',
            'job.checkpoint_seq',
            'job.checkpoint_sha256',
            'job.retry_after',
            'POST /api/jobs/{id}/resume',
            'Owner reconcile / resume',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_dashboard_exposes_supported_next_and_angular_build_targets(self):
        self.assertIn('<option value="build_next">Next.js (preinstalled dependencies)</option>', HTML)
        self.assertIn('<option value="build_angular">Angular (preinstalled dependencies)</option>', HTML)

    def test_terminal_studio_dashboard_uses_app_authorized_fixed_template_execution(self):
        for expected in (
            'id="terminal-studio"',
            'data-tab="terminal-studio"',
            'function initTerminalStudio()',
            'function terminalStudioLoad()',
            'function terminalStudioPreview()',
            'function terminalStudioImport()',
            'function terminalStudioReview(decision)',
            'function terminalStudioLoadEvents(id)',
            'function terminalStudioAuthorizeRun()',
            'function terminalStudioConfirmRun()',
            'function terminalStudioRevokeGrant(silent=false)',
            'function terminalStudioPollJob()',
            'function terminalStudioCancelJob()',
            'id="terminal-pack-json"',
            'id="terminal-import-pack"',
            'id="terminal-review-panel"',
            'id="terminal-review-approve"',
            'id="terminal-review-reject"',
            'id="terminal-execution-panel"',
            'id="terminal-project-select"',
            'id="terminal-authorize-run"',
            'id="terminal-confirm-run"',
            'id="terminal-grant-confirmation"',
            'id="terminal-job-history"',
            'id="terminal-job-output"',
            'id="terminal-job-cancel"',
            'APPROVE TEMPLATE ',
            'REJECT TEMPLATE ',
            'APPROVED_NOT_EXECUTABLE',
            '"/api/terminal/authorize"',
            '"/api/terminal/jobs"',
            '"/api/terminal/grants/"+encodeURIComponent(pending.grant.authorization_id)+"/revoke"',
            '"/api/local-projects"',
            '"/api/jobs/"+encodeURIComponent(id)+"/logs?after_id="',
            '"/api/jobs/"+encodeURIComponent(job.id)+"/cancel"',
            '"/api/terminal/templates/"+encodeURIComponent(item.id)+"/review"',
            '"/api/terminal/templates/"+encodeURIComponent(id)+"/events"',
            '"/api/terminal/templates"',
            '"/api/terminal/templates/import"',
            '"/api/terminal/commands/preview"',
            'Idempotency-Key',
            'error.status=response.status;',
            'credentials:"same-origin"',
            '"X-CSRF-Token"',
            'execution_enabled:data.execution_enabled',
            'No process was started.',
            'PENDING_REVIEW',
            'Imported template is pending owner review.',
            'ไม่มีช่อง Shell Command',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)
        for forbidden in ('id="terminal-shell-command"', 'name="shell"', 'name="executable"', 'name="argv"', 'name="cwd"', 'name="env"'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, HTML)



    def test_unknown_is_default_for_gate_results(self):
        self.assertIn("<option>unknown</option>", HTML)
        self.assertIn("Readiness UNKNOWN", HTML)
        self.assertIn("Missing, stale, mismatched or unverifiable results remain UNKNOWN", HTML)

    def test_ui_route_manager_and_sandbox_simulator_contract(self):
        for view in ("ui-routes", "ui-simulator"):
            with self.subTest(view=view):
                self.assertIn('id="' + view + '"', HTML)
        for control in ("route-add", "route-reset", "route-export", "edge-add", "edge-clear", "route-validation", "sim-code", "sim-preview", "sim-run", "sim-reset", "sim-download"):
            with self.subTest(control=control):
                self.assertIn('id="' + control + '"', HTML)
        self.assertIn("ROUTE_DEFAULTS", HTML)
        self.assertIn("validateRouteRegistry", HTML)
        self.assertIn('sandbox="allow-scripts"', HTML)
        self.assertIn("dcp.ui-route-registry.v1", HTML)
        self.assertIn("metadata-only", HTML)

    def test_ui_route_manager_supports_edit_drag_drop_and_registry_simulation(self):
        for contract in (
            'id="route-cancel-edit"',
            'data-route-edit=',
            'function beginRouteEdit(id)',
            'function cancelRouteEdit()',
            'addEventListener("dragstart"',
            'addEventListener("drop"',
            'id="sim-route-select"',
            'id="sim-open-route"',
            'function buildRoutePreviewDocument(routeId)',
            'Route preview generated from current local registry and connections',
            'querySelectorAll(".view")',
            'Actual app navigation is unchanged',
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, HTML)

    def test_route_validation_detects_parent_cycles_duplicate_edges_and_disabled_targets(self):
        for contract in (
            "const errors=[],warnings=[]",
            "Parent cycle detected:",
            "Duplicate connection:",
            "Connection leads to disabled route:",
            "errors,warnings",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, HTML)


    def test_code_navigator_mapping_is_explicit_safe_and_route_aware(self):
        for expected in (
            'id="code-navigator"', 'data-tab="code-navigator"',
            'CODE_NAV_MAPPINGS', 'function codeNavTraceUI()',
            'function codeNavTraceCalls()', 'function codeNavShowUI()',
            'function codeNavCompare()', 'function codeNavRunChecks()',
            'function codeNavCheckpoint()', 'dcp.ui-route-registry.v1',
            'dcp.route-colors.v1', 'Unmapped dynamic call edges: UNKNOWN',
            'CI / deployment evidence: UNKNOWN',
            'sandbox', 'Trace Calls', 'Run Checks', 'Impact / Dependencies',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_shared_route_color_manager_is_centralized_and_safe(self):
        for contract in (
            "ROUTE_COLOR_DEFAULTS",
            "ROUTE_COLOR_LABELS",
            "dcp.route-colors.v1",
            "function normalizeRouteColors(candidate)",
            "function applyRouteColors(candidate)",
            "function initRouteColorManager()",
            "validHexColor",
            "localStorage.setItem",
            "localStorage.removeItem",
            "route-color-preview",
            "UNKNOWN",
            "never prove gate status",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, HTML)
        self.assertIn('data-tab="route-colors"', HTML)
        self.assertIn('type="color"', HTML)
        self.assertIn("route_unknown", HTML)
        self.assertIn("status_unknown", HTML)



    def test_local_dashboard_can_target_loopback_api_without_weakening_remote_https(self):
        for expected in (
            'id="ros-api-local-guidance"', 'Open-DCP-Dashboard.cmd',
            'const apiIsLoopback = parsed.hostname === "localhost" || parsed.hostname === "127.0.0.1";',
            'const dashboardIsLoopback = location.hostname === "localhost" || location.hostname === "127.0.0.1";',
            'API URL must use HTTPS, except HTTP on loopback when the dashboard is also served on loopback.',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_research_os_api_defaults_to_loopback_for_local_development(self):
        self.assertIn('id="ros-api-base" type="url" value="http://127.0.0.1:8788"', HTML)
        self.assertIn("local-first", (ROOT / "README.md").read_text(encoding="utf-8").lower())
        self.assertIn("does not start the API server", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_google_oauth_sync_reuses_existing_endpoints_and_fails_closed(self):
        for expected in (
            'id="ros-api-sync"', 'Sync Google OAuth',
            'function rosApiStartOAuthSync()',
            '"/v1/auth/google/start"', '"/v1/auth/google/handoff"',
            '"/v1/auth/signout"', 'event.origin !== expectedOrigin',
            'event.data.type !== "research-os-oauth-complete"',
            'authorizationUrl.protocol !== "https:"',
            'authorizationUrl.hostname !== "accounts.google.com"',
            'Session is memory-only',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)
        self.assertNotIn('localStorage.setItem("rosApiSession"', HTML)
        self.assertNotIn('sessionStorage.setItem("rosApiSession"', HTML)

    def test_pwa_shell_and_password_auth_fail_closed(self):
        import json
        manifest = json.loads((ROOT / "dashboard" / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual(manifest["scope"], "./")
        self.assertTrue((ROOT / "dashboard" / "sw.js").is_file())
        self.assertTrue((ROOT / "dashboard" / "icons" / "dcp.svg").is_file())
        for expected in (
            'rel="manifest" href="./manifest.webmanifest"',
            'name="apple-mobile-web-app-capable" content="yes"',
            'id="account"', 'id="auth-login-form"',
            './api/auth/session', './api/auth/login', './api/auth/logout',
            'credentials:"same-origin"', 'X-CSRF-Token', 'csrfToken=null', 'data.csrfToken', 'Sign-in blocked: missing server-issued CSRF token', 'type="password"',
            'GitHub Pages remains static-only',
            'Start-DCP-Local.cmd',
            'location.protocol==="https:"||location.hostname==="localhost"||location.hostname==="127.0.0.1"',
            'Install failed:',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)
        self.assertNotIn("localStorage.setItem(\"auth", HTML)
        self.assertNotIn("sessionStorage.setItem(\"auth", HTML)
        worker = (ROOT / "dashboard" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("Authentication/API requests are always network-only", worker)
        self.assertIn('request.method !== "GET"', worker)
        self.assertIn("url.pathname.startsWith(apiPrefix)", worker)

class DevEnvironmentDashboardContractTests(unittest.TestCase):
    def test_local_tooling_view_is_honest_and_actionable(self):
        for expected in (
            'id="dev-tools"', 'data-tab="dev-tools"',
            'python tools/dev_environment.py status', 'python tools/dev_environment.py devices',
            'python tools/dev_environment.py avds',
            'python tools/dev_environment.py launch-avd --name YOUR_AVD_NAME',
            'A browser cannot inspect or launch processes on your computer',
            'not automatically uploaded or treated as CI evidence', 'data-copy-command',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_environment_helper_contract_and_safety(self):
        helper = (ROOT / "tools" / "dev_environment.py").read_text(encoding="utf-8")
        for expected in ("def status()", "def devices()", "def avds()", "def launch_avd(name: str)",
                         "shell=False", '"status": "unknown"', "AVD name is not in the installed AVD list"):
            with self.subTest(expected=expected):
                self.assertIn(expected, helper)

    def test_vscode_tasks_are_workspace_scoped_and_do_not_install_sdks(self):
        import json
        tasks = json.loads((ROOT / ".vscode" / "tasks.json").read_text(encoding="utf-8"))
        labels = {task["label"] for task in tasks["tasks"]}
        for label in ("DCP: Check local development environment", "DCP: List Android AVDs",
                      "DCP: Launch Android AVD", "DCP: Python contract tests",
                      "DCP: Dashboard browser smoke tests"):
            self.assertIn(label, labels)
        self.assertTrue(all(task["type"] == "process" for task in tasks["tasks"]))


class LocalResearchOSApiContractTests(unittest.TestCase):
    def test_local_api_health_preflight_is_explicit_and_fail_closed(self):
        for expected in (
            'id="ros-api-health"',
            'function rosApiCheckHealth()',
            'fetch(base + "/health"',
            'AbortController()',
            'Timed out after 5 seconds.',
            'OAuth remains UNKNOWN',
            'does not verify Google OAuth, session handoff, repository allowlisting, or owner authorization',
            'Public GitHub, PR review, SHA/evidence',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)



class DashboardControlCenterV2Tests(unittest.TestCase):
    def test_colorful_control_center_and_quick_navigation_contract(self):
        for expected in (
            'id="dcp-control-center-v2"',
            'id="dcp-nav-search"',
            'id="dcp-nav-count"',
            'id="dcp-selfcheck"',
            'id="dcp-selfcheck-run"',
            'id="dcp-nav-reset"',
            'data-quick-tab="repo"',
            'data-quick-tab="pr"',
            'data-quick-tab="evidence"',
            'data-quick-tab="gates"',
            'data-quick-tab="audit"',
            'Control Center',
            'START', 'IDENTITY', 'DEVELOPMENT', 'DESIGN & SIMULATION',
            'INTEGRATIONS', 'GITHUB', 'ASSURANCE',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_control_center_self_check_is_structural_and_preserves_read_only(self):
        for expected in (
            "Duplicate ID:",
            "Missing tab target:",
            "Expected exactly one active navigation item",
            "READ-ONLY indicator missing",
            "UI self-check: PASS",
            "does not prove backend, OAuth, CI, or every external integration",
            "No token, private repository access, push, branch creation, approval, merge or deployment is available",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_control_center_accessibility_responsiveness_and_keyboard_shortcuts(self):
        for expected in (
            'aria-label="Dashboard control center"',
            'aria-live="polite"',
            'role="status"',
            "focus-visible",
            "prefers-reduced-motion:reduce",
            "@media(max-width:900px)",
            "@media(max-width:600px)",
            "event.ctrlKey||event.metaKey",
            "event.key.toLowerCase()==='k'",
            "event.key==='/'",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_shared_github_account_and_repository_selector_contract(self):
        for expected in (
            'id="repo-selector"', 'id="shared-owner"', 'id="shared-owner-custom"',
            'id="shared-repo"', 'id="shared-load"', 'id="shared-apply"',
            'function sharedOwner()', 'sharedSelection.repositories',
            'api("/users/"+encodeURIComponent(owner))',
            'api("/users/"+encodeURIComponent(owner)+"/repos?type=public&sort=updated&per_page=100")',
            '["repo-name","pr-repo","ev-repo","ros-api-repository"]',
            'Permission: UNKNOWN', 'ไม่สลับ linked GitHub connector account',
            'Private repositories',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, HTML)

    def test_code_navigator_covers_all_dashboard_views(self):
        expected = {
            "home", "account", "contact", "project-import", "document-generator", "code-navigator", "cloud-runners", "infrastructure", "terminal-studio",
            "dev-tools", "ui-routes", "ui-simulator", "route-colors", "github-api",
            "repo-selector", "repo", "pr", "user", "workspace", "evidence",
            "gates", "checkpoint", "audit", "work-playlist",
        }
        match = re.search(r"const CODE_NAV_MAPPINGS=\[(.*?)\n\];", HTML, re.DOTALL)
        self.assertIsNotNone(match, "Code Navigator mapping registry must exist")
        mapped = set(re.findall(r'id:"([^"]+)"', match.group(1)))
        self.assertEqual(expected, mapped)
        navigation = set(re.findall(r'<button[^>]*\bdata-tab="([^"]+)"', HTML))
        self.assertEqual(expected, navigation, "Code Navigator must cover every actual navigation tab")
        self.assertIn('id="dcp-nav-count">24 tools</strong>', HTML)
        self.assertIn('id="wp-plannable"', HTML)
        self.assertIn('PLANNABLE means acceptance criteria exist', HTML)
        for contract in (
            'id:"account",label:"Password Login"',
            'id:"code-navigator",label:"Code Navigator"',
            'id:"cloud-runners",label:"Cloud Runner Control"',
            'id:"infrastructure",label:"Infrastructure Manager"',
            'id:"repo-selector",label:"Account & Repo"',
            'id:"user",label:"User Explorer"',
            "GET /api/auth/session",
            "DisabledProvider",
            "Fake Provider only",
            "Private repositories and effective permissions are UNKNOWN",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, HTML)




    def test_code_navigator_mapping_test_references_resolve(self):
        match = re.search(r"const CODE_NAV_MAPPINGS=\[(.*?)\n\];", HTML, re.DOTALL)
        self.assertIsNotNone(match, "Code Navigator mapping registry must exist")
        references = re.findall(r'"(tests/[^"]+)"', match.group(1))
        self.assertTrue(references, "Each Code Navigator map should declare test evidence")
        for reference in references:
            with self.subTest(reference=reference):
                path, separator, symbol = reference.partition("::")
                test_path = ROOT / path
                self.assertTrue(test_path.is_file(), f"Missing mapped test file: {path}")
                if separator and symbol.startswith("test_"):
                    source = test_path.read_text(encoding="utf-8")
                    self.assertRegex(source, rf"(?m)^\s*(?:async\s+)?def {re.escape(symbol)}\s*\(", f"Missing mapped test function: {reference}")
                elif separator:
                    source = test_path.read_text(encoding="utf-8")
                    self.assertRegex(source, rf"(?m)^\s*class {re.escape(symbol)}\b", f"Missing mapped test class: {reference}")

    def test_dashboard_build_job_gate_supports_verified_node_framework_targets(self):
        for contract in (
            "function runnerProjectSupportsTarget(project,target)",
            '["build_vite","build_next","build_angular"].includes(target)',
            'types.includes("node")',
            "runnerUI.project.repository===repository",
            "runnerUI.project.commit_sha===sha",
            "runnerProjectSupportsTarget(runnerUI.project,target)",
            '$("build-job-target").addEventListener("change",buildJobsUpdateGate)',
            "DCP does not install dependencies.",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, HTML)
        self.assertNotIn(
            'runnerUI.project.flutter.detected!==true){runnerText("build-job-result","BLOCKED: selected commit is not confirmed as a Flutter project.")',
            HTML,
        )

    def test_terminal_visual_command_builder_is_typed_and_preview_only(self):
        for contract in (
            'id="terminal-builder-fields"',
            "function terminalStudioRenderBuilder()",
            "function terminalStudioCollectParameters()",
            '["integer","commit_sha"].includes(spec.type)',
            'parameters:terminalStudioCollectParameters()',
            'terminalStudioRenderBuilder();$("terminal-preview").disabled',
            "ไม่มีช่อง Shell Command",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, HTML)
        self.assertIn("validate_preview_payload(payload)", SERVER)
        self.assertIn("preview_terminal_template(template_id, parameters)", SERVER)
        self.assertIn("imported templates do not accept parameters", SERVER)


if __name__ == "__main__":
    unittest.main(verbosity=2)
