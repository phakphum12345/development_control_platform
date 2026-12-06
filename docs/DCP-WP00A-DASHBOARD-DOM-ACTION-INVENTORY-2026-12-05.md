# WP00-A — Dashboard DOM and Dynamic Action Inventory (2026-12-05)

**Source baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`  
**Dashboard source:** `dashboard/index.html`, blob `3bc536d10ae0ac7ac3cc307d66fac956ad3afa42` (2,686 lines; 280,729 characters).  
**Scope:** Static view and DOM/action-dispatch inventory. This is a source index, not proof that every action has complete API, authorization, tenant, audit and negative-test coverage.

## 1. Exact view inventory

The source contains 24 `.view` sections:

| # | View ID | Display / domain |
|---:|---|---|
| 1 | `work-playlist` | Work Playlist |
| 2 | `contact` | Contact |
| 3 | `dev-tools` | Developer tools / emulators |
| 4 | `account` | Account / password login |
| 5 | `project-import` | Project import |
| 6 | `infrastructure` | Infrastructure manager |
| 7 | `cloud-runners` | Cloud Runners |
| 8 | `home` | Home |
| 9 | `github-api` | Research OS API integration |
| 10 | `repo-selector` | Shared repository selector |
| 11 | `repo` | Repository Explorer |
| 12 | `pr` | Pull Request review |
| 13 | `user` | User Explorer |
| 14 | `workspace` | GitHub Workspace |
| 15 | `evidence` | Evidence |
| 16 | `gates` | Gate planner |
| 17 | `checkpoint` | Checkpoint |
| 18 | `document-generator` | Document Generator / Workflow |
| 19 | `terminal-studio` | Terminal Studio |
| 20 | `code-navigator` | Code Navigator |
| 21 | `ui-routes` | UI Route Manager |
| 22 | `ui-simulator` | UI Simulator |
| 23 | `route-colors` | Route Colors |
| 24 | `audit` | Audit checklist |

**Count note:** This exact source parse found 24 `.view` sections and 356 unique static `id` attributes. The count of static IDs is not an action count: many are labels, status nodes, inputs and containers. Conversely, dynamically rendered controls are not necessarily present as static IDs.

## 2. Dynamic action families

The following data attributes are rendered or consumed by JavaScript. Counts are occurrences in the current HTML/inline script text, not unique runtime controls or user actions.

| Attribute | Source occurrences | Runtime handler / purpose | Evidence anchors |
|---|---:|---|---|
| `data-tab` | 32 | View navigation via `tab()` | 587, 2626, 2659 |
| `data-quick-tab` | 9 | Quick navigation | 2659 |
| `data-copy-command` | 12 | Copy local command text; does not execute command | 247–252, 295–296, 997–1004 |
| `data-runner-os` | 5 | Select target OS in UI state | 363–365, 2469–2472 |
| `data-g` | 3 | Gate grouping / filtering | 587 and related view setup |
| `data-route-edit` | 2 | Edit route registry entry | 895–897 |
| `data-route-delete` | 2 | Delete route registry entry locally | 895–897 |
| `data-route-node` | 2 | Drag/drop route graph node | 902–907 |
| `data-edge-delete` | 2 | Remove route graph edge locally | 909–910 |
| `data-route-color` | 4 | Update route/status color controls | 991–993 |
| `data-code-nav-route` | 2 | Select Code Navigator result | 1187–1197 |
| `data-terminal-parameter` | 2 | Enable/disable generated Terminal parameter inputs | 1579, 1687 |
| `data-runner-stop` | 2 | Stop Runner | 2145–2147 |
| `data-local-runner-action` | 2 | Invoke local Runner action | 2167 |
| `data-job-preview` | 2 | Create job preview | 2217, 2224 |
| `data-job-preview-stop` | 2 | Stop job preview | 2217, 2225 |
| `data-job-resume` | 2 | Owner reconcile/resume job | 2220, 2226 |
| `data-job-cancel` | 2 | Cancel job | 2221, 2227 |
| `data-infra-action` | 5 | Infrastructure start/stop/restart/delete | 2572, 2576 |

**Important:** `data-route-*`, route color, route edge, UI simulator and code navigation actions are browser-local metadata/navigation behaviors. They are not server authorization controls or DCP runtime route registration. The local runner, job and infrastructure action families do call privileged application paths and require server-side checks.

## 3. Source action-handler index

The line ranges below anchor event binding and generated-action registration in the exact blob above. They group related actions; they are not a claim that every individual element is fully traced through every backend layer.

| Lines | View / family | Static or dynamic actions | Browser effect / API boundary |
|---:|---|---|---|
| 587–621 | Repository Explorer / PR Review | Tab navigation; repo load/clear; PR load/clear; lifecycle verify | Public GitHub REST helper; PR lifecycle verify requires separate trust-boundary review |
| 676–697 | User Explorer / Shared selector / Evidence | User load/clear; owner/repository selection; apply/clear; evidence check/copy/clear | Public GitHub read; selector copies values into other tools but grants no authority; evidence record is browser-local |
| 689–693 | GitHub Workspace | Load repositories; select repo/branch; load branches; reset | Public GitHub metadata reads; no private write authority |
| 701–703 | Gate planner / Checkpoint | Evaluate gates; build/copy/download checkpoint | Browser-local evaluation and file generation; not server-side evidence or audit |
| 728–745 | Document Generator | Generate/copy/download document | Local generation until explicit Document Workflow operations below |
| 783–853 | Document Workflow | Refresh projects; grant scope; propose write; approve; invalidate proposal on project/path/document changes | Authenticated same-origin Proxy → Gateway; CSRF and Owner policy; review project/tenant ownership and audit separately |
| 858 | Audit checklist | Evaluate/copy local checklist | Browser-local checklist; does not persist audit event |
| 895–940 | UI Route Manager | Render edit/delete actions; add/cancel/reset/export routes; add/clear edges; drag/drop graph | Browser-local route registry, storage and download; route access metadata is not server authorization |
| 963–978 | UI Simulator | Open route preview; run/reset/download sandboxed preview | Sandboxed iframe preview; not backend code execution |
| 991–999 | Route Colors / command copy | Render color controls; initialize; copy command handler | Browser-local preferences/copy |
| 1054–1139 | Research OS API adapter | Health; OAuth connect/sync; load; disconnect; message handoff | Separate Research OS origin and session handoff; not DCP Gateway |
| 1157–1197 | Code Navigator | Search/filter; trace UI/calls; select generated route result | Browser-local navigation and source-map presentation |
| 1201–1281 | PWA / Account | Install prompt; password login; logout; local reset/forgot controls | Browser install UI; authentication through Local Auth Proxy |
| 1491–1507 | Project Import | Session refresh; GitHub refresh; local refresh; refs; immutable commit verify; inspect; select local project | Proxy allowlist → Gateway; repository installation and approved-root policies |
| 1579–1687 | Terminal Studio builder | Parameter input changes; invalidate preview | Local form state; must invalidate authorization/preview binding on edits |
| 1977–1998 | Terminal Studio operations | Load templates; choose template/project; preview; authorize; confirm; revoke; open/refresh/cancel job; import/review template | Authenticated Proxy → Gateway; Owner/Operator/Grant/CSRF checks; execution remains gated |
| 2145–2167 | Runner / Local Runner | Stop cloud Runner; local Runner action controls | Proxy/Gateway mutation; identity and runner ownership must be tested |
| 2217–2227 | Build Jobs | Create/stop preview; resume/reconcile; cancel | Proxy/Gateway mutation; job/preview parent ownership and lease checks |
| 2455–2482 | Runner / Build Jobs | Refresh repositories/refs; verify commit; select OS; refresh runners/jobs; create job/runner | GitHub reads plus Proxy/Gateway; immutable commit, role, idempotency and provider gates |
| 2572–2626 | Infrastructure Manager | Render lifecycle controls; refresh; create; OS catalog; cloud/VM gate toggles; delegated tab activation | Proxy/Gateway mutation; Owner/Operator and provisioning gate checks |
| 2658–2677 | Global navigation / self-check | Search/filter nav; quick tabs; nav reset; self-check; keyboard navigation | Browser-local navigation and static self-check |

## 4. Known action-to-trust-path distinctions

1. Public GitHub reads use the public GitHub REST API and do not prove private repository installation access or write permission.
2. Research OS API adapter uses a separately configured Research OS origin and handoff protocol. Research OS Friend remains the provider/usage/cost authority.
3. Document Workflow, Account, Project Import, Terminal Studio, Runner/Build Jobs and Infrastructure use the Local Auth Proxy / Gateway trust path for protected actions.
4. Evidence, gates, checkpoint, audit, UI route manager, UI simulator, route colors and Code Navigator have browser-local behaviors. Their local PASS/checklist state is not an authorization decision or server audit event.
5. Local command-copy controls copy commands only. The dashboard browser does not execute the copied local commands.
6. Hiding or disabling a control is not authorization. Every privileged action must be denied server-side for unauthorized role, principal, tenant and resource owner, with no side effect.

## 5. Explicit gaps — WP00-A remains IN_PROGRESS

- The grouped action index does not yet enumerate every static DOM ID and its individual handler, including IDs whose behavior is assigned through helper functions or delegated events.
- It does not yet enumerate every generated action instance across all runtime render states, including dynamic rows and empty/error/loading states.
- Each privileged action still needs exact API method/path, request body/query, Proxy allowlist branch, Gateway handler, service/store/schema, actor/tenant/resource predicate, audit event and positive/negative tests.
- CSRF must be checked at each mutating call site, not inferred from a wrapper or UI helper.
- Dynamic actions need tests for missing/duplicate IDs, stale render references, role changes, tenant mismatch, deleted parent resources, replay/idempotency and request normalization where applicable.
- The source line anchors must be refreshed if the Dashboard blob changes.

## 6. Safety / non-claims

This is documentation-only. It does not change runtime code, database state, credentials, secrets, cloud resources, Runner enrollment, Terminal execution, deployment, publish or repository policy. No action is declared secure from UI state or a source handler name alone. #231 remains open until each acceptance item is backed by exact-source and test/evidence references or explicitly marked UNKNOWN.


## 7. Literal Dashboard API path → Proxy / Gateway dispatch crosswalk

The following paths were extracted from the exact Dashboard source blob above. The line numbers are 1-based source anchors on `main@7fce61318e62593371de888e08b5b676e17ee12a`; they identify dispatch locations, not proof of complete authorization or tenant ownership.

| Dashboard API path family | Dashboard helper / source anchor | Local Auth Proxy anchor | Gateway anchor | Boundary / remaining acceptance |
|---|---|---:|---:|---|
| `/api/auth/session` | Shared session reads across Account, Import, Document Workflow, Terminal, Runner, Jobs and Infrastructure (e.g. 760, 1156, 1319, 2060, 2502) | GET 553 | GET 665 | Session + CSRF token source. Must test session expiry/revocation and role transitions at each privileged flow. |
| `/api/document-workflow/grants`, `/target`, `/proposals[/{id}]` | `docWorkflowGet` / `docWorkflowPost`; 790–838 | Generic authenticated `/api/*` forwarding 625 | GET 366–378; POST 1021–1151 | Project/path grant, actor event trail and content-hash/idempotency checks exist in the store; HTTP cross-principal/project substitution and tenant owner binding remain explicit gaps. |
| `/api/local-projects`, `/roots` | Document Workflow and Project Import refresh; 773, 1427–1428 | Generic authenticated `/api/*` forwarding 625 | GET 380–405 | Local registry is currently local JSON-backed and has no explicit principal/tenant owner field in inspected record; classify single-user-local boundary or add explicit binding before shared mode. |
| `/api/github/repositories[/{owner}/{repo}/...]` | `projectImportApi` / Runner repository readers; 1339, 1367, 1390, 1407, 2090, 2124, 2381, 2413 | Authenticated forwarding / repository policy path 625–634 | GET 671–719 | Public GitHub REST reads and private GitHub App installation reads are distinct. Require role/installation checks and negative tests for private repository boundary. |
| `/api/jobs[/{id}/...]` | `runnerJson`, `buildJobsRefresh`, preview/resume/cancel controls; 1607, 2183–2277 | GET allowlist and authenticated forwarding 625–660; POST jobs 758 | GET 446–541; POST 1261–1410; DELETE preview 1627–1647 | Role/CSRF and lease checks exist. JobStore remains globally keyed in this baseline; caller-to-job/tenant ownership and child-resource authorization are downstream #233–#235. |
| `/api/runners`, `/api/runners/{id}` | Runner status/list and lifecycle controls; 1596, 2157, 2174 | Authenticated forwarding / runner lifecycle policy 625–660; POST path 889 | GET 542; POST/runner admin 1551–1626 | Registry identity and role boundaries must be checked separately from runner credential endpoints. Per-runner owner/tenant binding remains to prove. |
| `/api/terminal/templates[/{id}/...]` | `terminalStudioRequest`; 1622, 1934, 1947, 1963 | Generic authenticated forwarding 625; template import/preview policy 853–874 | GET 430–445; POST review/import 1117–1172 | Template actor/source-SHA audit and non-executable approval state exist; verify tenant visibility and gateway denial tests for cross-principal template IDs. |
| `/api/terminal/commands/preview` | Typed preview builder; 1699 | Preview policy 854 | POST 1173–1212 | Preview-only boundary; test no execution side effect and reject stale/edited parameters. |
| `/api/terminal/authorize`, `/api/terminal/grants/{id}`, `/api/terminal/jobs` | Authorization, grant revoke, job start/history; 1747, 1790, 1823 | Generic authenticated forwarding 625 | POST jobs 875–995; authorize 996–1020; grant revoke 974–995 | Grant subject/session/project/workspace binding and single-consumer/revocation tests exist; verify HTTP identity cannot substitute another principal's grant or job. |
| `/api/infrastructure[/{id}]` and `/api/cloud-runners...` | `infraRequest` / Runner helpers; paths are assembled by helper functions rather than all appearing as one literal string | Infrastructure and cloud-runner policy branches 661–695, 839–905, 938–953 | GET 550–591, cloud runner status/list/detail 720–738; POST 1213–1260; DELETE 1648–1691 | Owner/Operator, CSRF, provisioning gates and resource ownership are distinct checks. Existing review findings #188/#190 must be resolved and re-tested before these routes are accepted. |

### Non-Gateway origins that must not be conflated with DCP routes

| Dashboard path / helper | Actual boundary | Evidence / non-claim |
|---|---|---|
| `api(path)` | Public `https://api.github.com` REST client | Repository/user/PR metadata reads; not Local Auth Proxy, not private GitHub App installation authority, and no DCP tenant session. |
| `/v1/auth/google/start`, `/v1/auth/google/handoff`, `/v1/auth/signout`, `/v1/github/dashboard?repository=...` | Research OS API adapter, configured separate origin | Must be evaluated against Research OS Friend/API session handoff and OAuth trust contract; these paths are not DCP Gateway routes. |
| `/health` via `rosApiBase()` | Configured Research OS API origin | Health response does not prove OAuth, session handoff, repository allowlisting or Owner authorization. |
| Browser-local Evidence, Gate planner, Checkpoint, Audit, UI Route Manager, UI Simulator, Route Colors and Code Navigator | Browser state / local rendering / download | No server-side authorization or durable audit is implied by local PASS state. |

### Crosswalk completion boundary

This path-family crosswalk closes the literal endpoint-to-dispatch index for the inspected Dashboard source. It does **not** close the individual DOM action → exact request method/body → Proxy allowlist predicate → Gateway branch → resource-owner predicate → store transaction → audit record → exact positive/negative test chain. That remaining per-action evidence is still tracked by #231/#242 and the security implementation owners #233–#235. Dynamic helper-built paths, generated controls and runtime state combinations must remain separately enumerated and tested.


## 8. View → exact Dashboard contract-test anchors

The following test names were read from `tests/test_dashboard_contract.py` at the same source baseline. A test reference proves only the assertions inside that test; it does not automatically prove backend authorization, tenant ownership, audit persistence or live browser behavior.

| View / domain | Exact test anchors | What the named tests establish | Remaining per-view acceptance |
|---|---|---|---|
| Global Dashboard / all views | `test_all_tool_views_exist`, `test_colorful_control_center_and_quick_navigation_contract`, `test_control_center_self_check_is_structural_and_preserves_read_only` | Declared view presence, navigation shell and structural/read-only self-check contract | Dynamic rendered-state coverage and each view's service/API trust path |
| Contact | `test_contact_form_prepares_mailto_without_claiming_delivery` | Contact action prepares a mailto; does not claim message delivery | Actual external mail-client handoff remains user-controlled |
| Developer tools | `test_local_tooling_view_is_honest_and_actionable`, `test_environment_helper_contract_and_safety`, `test_vscode_tasks_are_workspace_scoped_and_do_not_install_sdks` | Local tooling disclosure, helper safety and workspace-scoped VS Code task contract | Real machine capability and environment acceptance |
| Account / password login | `test_pwa_shell_and_password_auth_fail_closed` | PWA shell and password-auth fail-closed source contract | Real session expiry/revocation, role change and browser session tests |
| Project Import | `test_public_research_and_private_github_app_import_are_separate`, `test_project_import_is_authenticated_read_only_and_local_path_free`, `test_dashboard_build_job_gate_supports_verified_node_framework_targets` | Public/private repository boundary, authenticated read-only import and supported target gating | Full installed-GitHub-App owner flow, tenant/project ownership and import→build→preview→test E2E |
| Infrastructure | `test_independent_infrastructure_gate_controls_are_backend_driven` | Independent backend-driven provisioning gates | Per-resource owner/tenant checks, denial/no-side-effect and audit tests |
| Cloud Runners | No dedicated view-specific test identified in this contract file | Global view presence only | Explicit per-action HTTP tests for list/status/detail/create/stop, role denial, owner binding, budget gate and audit |
| Research OS API integration | `test_research_os_api_defaults_to_loopback_for_local_development`, `test_google_oauth_sync_reuses_existing_endpoints_and_fails_closed` | Loopback default and fail-closed OAuth endpoint reuse | Live Research OS Friend/API handoff and issuer/audience/session acceptance |
| Repository selector | `test_shared_github_account_and_repository_selector_contract` | Shared selector contract | Installed-app permissions, private repository denial and stale selection behavior |
| Repository Explorer / PR Review / User Explorer / GitHub Workspace | `test_shared_github_account_and_repository_selector_contract`, `test_safe_external_links_and_input_escaping` | Shared selection and output/link safety; not a separate assertion for every view action | Individual load/clear/branch/PR/user event paths and remote API failure states |
| Evidence | `test_evidence_requires_full_sha_and_url_for_pass` | PASS requires full SHA and URL | Durable evidence storage and independent verification are not established |
| Gate planner | `test_unknown_is_default_for_gate_results`, `test_independent_infrastructure_gate_controls_are_backend_driven` | Unknown is the default; infrastructure gates are backend-driven | Gate decision provenance and immutable audit for every mutation |
| Checkpoint | `test_exports_and_checkpoint_tools_exist` | Export/checkpoint UI tools exist | Checkpoint integrity, exact SHA and durable recovery must be proven by backend/workflow suites |
| Document Generator / Workflow | No view-specific dashboard contract test identified in this file | Global view presence only | Exact Dashboard event → Document Workflow HTTP → store event/audit → read-back and cross-project denial |
| Terminal Studio | `test_terminal_studio_dashboard_uses_app_authorized_fixed_template_execution`, `test_terminal_visual_command_builder_is_typed_and_preview_only` | Fixed-template authorization contract and typed preview-only builder | Full grant lifecycle, cross-principal HTTP denial and real OS sandbox/target-host acceptance |
| Code Navigator | `test_code_navigator_mapping_is_explicit_safe_and_route_aware`, `test_code_navigator_covers_all_dashboard_views`, `test_code_navigator_mapping_test_references_resolve` | Explicit safe route-aware mapping, all-view mapping and declared test-reference resolution | Mapping correctness for dynamic/generated controls and action-to-service trace |
| UI Route Manager | `test_ui_route_manager_and_sandbox_simulator_contract`, `test_ui_route_manager_supports_edit_drag_drop_and_registry_simulation`, `test_route_validation_detects_parent_cycles_duplicate_edges_and_disabled_targets` | Local registry editor, drag/drop simulation and route graph validation | No DCP backend route registration or authorization is implied |
| UI Simulator | `test_ui_route_manager_and_sandbox_simulator_contract` | Sandboxed preview contract | Browser-origin isolation and adversarial iframe behavior remain separate |
| Route Colors | `test_shared_route_color_manager_is_centralized_and_safe` | Centralized safe local color manager | Browser persistence and visual-regression coverage |
| Audit checklist | `test_control_center_self_check_is_structural_and_preserves_read_only` | Structural self-check remains read-only | It does not create a server audit event or prove audit-store integrity |

### Cross-view browser and accessibility evidence

- `test_control_center_accessibility_responsiveness_and_keyboard_shortcuts` covers the Dashboard's declared accessibility/responsive/keyboard contract at source/test level; it is not a complete WCAG conformance audit.
- `tests/browser_smoke.mjs` is a separate Node browser smoke harness and `tests/work_playlist.test.cjs` covers Work Playlist planner behavior; neither is part of Python `unittest discover -s tests` by filename convention.
- Validate workflow's Playwright jobs and the Local-first Windows Auth Proxy + Gateway E2E job are separate runtime evidence. Their exact run/job/SHA must be cited for any execution claim.

**Classification:** Views with no dedicated contract assertion are marked as such rather than inheriting PASS from `test_all_tool_views_exist`. This table is a first-pass view-to-test index; individual action, request body, resource owner, audit and negative-case mapping remains open under #231/#242.


## 9. Privileged Dashboard request method / payload / confirmation crosswalk

This table is extracted from the actual Dashboard call sites, not inferred from button labels. GET/POST/DELETE below are client-request methods; Gateway handler and Proxy policy remain the authoritative enforcement points.

| UI action family | Method / path | Payload / header / confirmation | Dashboard source anchors | Acceptance risk / owner |
|---|---|---|---:|---|
| Document scope grant | POST `/api/document-workflow/grants` | `project_id`, `allowed_paths`, exact confirmation `GRANT DOCUMENT WRITE SCOPE`; server CSRF; session required | 784–795 | Verify caller/project owner and cross-project denial; #233–#235 |
| Document write proposal | GET `/api/document-workflow/target?project_id=...&path=...`, then POST `/api/document-workflow/proposals` | POST carries `project_id`, `relative_path`, `content`, `expected_sha256`, `Idempotency-Key`; server CSRF | 796–822 | Prove path/grant/actor binding and no write before separate approval; #233–#235 |
| Document write approval | POST `/api/document-workflow/proposals/{proposal_id}/approve` | `content_sha256`, exact confirmation `WRITE DOCUMENT`; server CSRF; read-back reconciliation after uncertain response | 824–845 | Verify approver identity, one-time proposal semantics and cross-principal denial; #233–#235 |
| Terminal command preview | POST `/api/terminal/commands/preview` | `template_id`, typed `parameters`; server CSRF | 1692–1728 | Preview must remain side-effect free; reject stale/edited parameter state |
| Terminal app authorization | POST `/api/terminal/authorize` | `project_id`, `workspace_id`, `snapshot_sha256`, `template_id`, `parameters`; server CSRF | 1730–1769 | Verify subject/session/project/workspace binding and Owner authorization; Terminal grant owner |
| Terminal Job submission | POST `/api/terminal/jobs` | Prior `authorization_id` plus exact request payload; `Idempotency-Key`; separate explicit UI confirmation | 1771–1812 | Must reject grant substitution/replay and remain lease-bound; #233–#236 |
| Terminal grant revoke | POST `/api/terminal/grants/{authorization_id}/revoke` | No body; server CSRF | 1814–1830 | Verify only issuing subject/session can revoke; revocation race coverage #236 |
| Terminal Job cancellation | POST `/api/jobs/{job_id}/cancel` | No body; server CSRF | 1920–1931 | Job owner and state transition must be enforced server-side; #233–#235 |
| Imported Terminal template review | POST `/api/terminal/templates/{template_id}/review` | `decision`, exact typed phrase, `source_sha256`; server CSRF | 1938–1955 | Persist actor and immutable source binding; approved template remains non-executable |
| Terminal template import | POST `/api/terminal/templates/import` | JSON command pack; server CSRF | 1957–1970 | Import is inert metadata; validate source digest, actor and no execution side effect |
| Build Job create | POST `/api/jobs` | GitHub: `source_type`, `repository`, immutable `commit_sha`, `target`; local: verified local project/snapshot; `Idempotency-Key`; server CSRF | 2328–2345 | Source/commit/target binding and caller-to-job owner must be checked; #233–#235 |
| Build Job cancel | POST `/api/jobs/{job_id}/cancel` | Empty JSON body; server CSRF and explicit browser confirmation | 2234–2244 | Verify caller owns Job and cancellation has no cross-tenant side effect |
| Build Job resume | POST `/api/jobs/{job_id}/resume` | Exact reconciliation phrase `RESUME UNKNOWN JOB AFTER WORKER STOPPED AND WORKSPACE CLEANED`; server CSRF and explicit confirmation | 2245–2259 | Require owner reconciliation, prior worker stopped and workspace cleaned; #236 |
| Preview create / stop | POST `/api/jobs/{job_id}/previews`; DELETE `/api/jobs/{job_id}/previews/{runtime_id}` | Empty JSON body for create; server CSRF; stop uses runtime ID from current in-memory preview state | 2260–2284 | Verify parent Job owner, runtime↔job binding and stale runtime denial; #233–#235 |
| Local Runner drain / enable | POST `/api/runners/{worker_id}/{drain|enable}` | Empty JSON body; server CSRF; action restricted in UI to drain/enable | 2170–2180 | Owner/operator and worker ownership checks; not equivalent to runner credential `/v1/runner/*` |
| Cloud Runner create / terminate | POST `/api/cloud-runners`; DELETE `/api/cloud-runners/{id}` | Create carries repository, workflow run ID, immutable SHA, OS/image/labels, ephemeral flag, max runtime, restricted-egress and provider-side token handling; `Idempotency-Key`; explicit confirmation. Delete requires CSRF and explicit confirmation | 2427–2454 | Budget, Owner/Operator, provider gate and per-runner ownership must all pass; do not dispatch provisioning during inventory |
| Infrastructure gates | POST `/api/infrastructure/gates/{gate}` | `enabled`; exact typed phrase when enabling cloud provisioning or VM creation; server CSRF | 2545–2565 | Backend readiness and actor audit required; enabling gates is separately privileged |
| Infrastructure create / lifecycle / delete | POST `/api/infrastructure`; POST `/api/infrastructure/{id}/{start|stop|restart}`; DELETE `/api/infrastructure/{id}` | Create sends target OS, image, template, fake provider and idempotency key; lifecycle sends empty JSON; delete has browser confirmation; server CSRF | 2602–2619 | Current UI labels simulation/fake provider; still require per-resource ownership and no-side-effect denial tests |

**Read paths and helper semantics**

- Document Workflow reads use `docWorkflowGet` with same-origin credentials and no-store caching; mutation helper obtains `/api/auth/session` and requires a server-issued CSRF token before POST (lines 750–758).
- Project Import's `projectImportApi` is GET-only and sends same-origin credentials; it requires an authenticated Owner session and CSRF token before enabling its catalog controls (lines 1300–1335).
- Terminal Studio's `terminalStudioRequest` uses same-origin credentials and server CSRF for non-GET methods (lines 1568–1580).
- Runner/Build Jobs use `runnerJson`; each mutating call site supplies CSRF, and creation paths add an idempotency key (lines 2048–2056 and the call sites above).
- Infrastructure's `infraRequest` adds CSRF and JSON content type for non-GET methods; `infraSession` requires an authenticated Owner/Operator role before enabling UI actions (lines 2490–2510).
- UI checks, typed confirmations and disabled buttons are defense-in-depth only. Gateway/Proxy must independently enforce role, tenant, resource ownership, CSRF, idempotency and no-side-effect denial.

This table substantially improves the action → request method/body/confirmation trace. It does not substitute for per-action runtime HTTP tests, two-principal ownership tests, durable audit read-back, or evidence from the exact workflow jobs.

## 10. Event registration and generated action instance crosswalk

**Source baseline:** `dashboard/index.html` at `main@7fce61318e62593371de888e08b5b676e17ee12a`, blob `3bc536d10ae0ac7ac3cc307d66fac956ad3afa42`. Line numbers below are 1-based. This section records concrete event registration and render-time handler attachment; it does not infer runtime authorization from client-side wiring.

### 10.1 Static control registration

| Source lines | Static controls / event | Client handler / effect | Trust boundary and test disposition |
|---:|---|---|---|
| 587–621 | `[data-tab]`, `repo-load`, `repo-clear`, `pr-load`, `pr-clear`, `pr-lifecycle-verify` | Direct `onclick` bindings; tab switching and public GitHub repository/PR metadata reads | Browser navigation/public GitHub API. Lifecycle verification is a separate external trust claim; no DCP tenant authority is implied. |
| 676–697 | `user-load`, `user-clear`, `shared-owner`, `shared-load`, `shared-repo`, `shared-apply`, `shared-clear`, `ws-load`, `ws-repo`, `ws-branches`, `ws-branch`, `ws-reset`, `ev-check`, `ev-copy`, `ev-clear` | Direct `onclick` / `change` bindings; public profile/repository reads, selector propagation, branch selection and local evidence validation/export | Public GitHub reads and browser-local state. Evidence test `test_evidence_requires_full_sha_and_url_for_pass`; selector test `test_shared_github_account_and_repository_selector_contract`; neither proves remote source integrity or tenant authorization. |
| 699–703 | Generated `[data-g]`, `gate-eval`, `cp-build`, `cp-copy`, `cp-download` | Gate result calculation and checkpoint generation/copy/download | Browser-local only. `unknown` remains default; a local PASS is not a server gate, immutable audit or accepted evidence. |
| 728–745 | `doc-generate`, `doc-copy`, `doc-download` | Generate/copy/download document content | Local document generation. Distinct from Document Workflow's authenticated proposal/approval API. |
| 783–853 | Document Workflow controls and helper-backed reads/writes | Refresh project/target, request scope grant, propose content, approve or invalidate pending proposal | Local Auth Proxy → Gateway. Exact payload/confirmation anchors are in §9. Requires actor/project ownership, tenant binding, content digest, idempotency and persisted event/read-back tests; UI bindings are not enforcement. |
| 895–940 | Route registry edit/delete/add/reset/export; edge add/clear; generated route nodes | Render-time direct listeners, drag/drop and local registry mutations | Browser-local metadata in local storage/download. Not production route registration, access policy or server audit. |
| 963–978 | `sim-open-route`, `sim-run`, `sim-reset`, `sim-download` | Open generated route preview, run/reset sandboxed iframe and download HTML | Browser sandbox preview only; no backend execution or DCP route mutation. |
| 991–999 | Generated route/status color inputs; `[data-copy-command]` | Local color rendering/preferences; copy command text | Browser-local preferences/clipboard. Copy controls do not execute commands. |
| 1054–1139 | `ros-api-health`, `ros-api-connect`, `ros-api-sync`, `ros-api-load`, `ros-api-disconnect`; `window.message` | Research OS health, OAuth connect/sync, load and disconnect; message handoff listener | Separate configured Research OS API/Friend origin. Must be tested against Research OS issuer/audience/session and origin/state validation; not DCP Gateway. |
| 1187–1197 | `code-nav-search`, `code-nav-filter`, trace controls and generated `[data-code-nav-route]` | Filter source map, trace UI/calls and select a local route result | Browser-local source navigation. No backend authorization or server route registration. |
| 1201–1281 | Contact form submit/reset; PWA install; password login/forgot/logout | Form handoff, install prompt and Local Auth Proxy password/session lifecycle | Contact only prepares mailto; PWA install is browser-managed; login/logout are identity boundaries and require session expiry/revocation and negative HTTP tests. |
| 1490–1507 | Project Import refresh/session/GitHub/local/refs/verify/inspect/select controls | Direct `addEventListener` registrations for authenticated catalog reads, immutable commit verification and local project selection | Proxy allowlist → Gateway. Contract anchors include `test_project_import_is_authenticated_read_only_and_local_path_free` and `test_public_research_and_private_github_app_import_are_separate`; full tenant/installation ownership and lifecycle E2E remain open. |
| 1579–1687 | `[data-terminal-parameter]` generated parameter controls | Input/change handlers invalidate the prior preview/authorization binding when typed parameters change | Local form-state safety only; server must bind exact parameter snapshot and digest at authorization and reject stale grant use. |
| 1976–1998 | Terminal template load/select, project select, preview, authorize, confirm, discard/revoke, job history/open/refresh/cancel, import, approve/reject | Direct `addEventListener` bindings to Terminal workflow handlers | Proxy → Gateway; request/payload/confirmation details in §9. Execution remains separately gated; template approval is not execution authority. |
| 2145–2167 | Generated `[data-runner-stop]`, `[data-local-runner-action]` | Per-render listeners call cloud Runner stop and local Runner drain/enable handlers | Proxy → Gateway. Must prove actor role, tenant/resource owner and no-side-effect denial; local Runner UI action is not credential endpoint authority. |
| 2217–2227 | Generated `[data-job-preview]`, `[data-job-preview-stop]`, `[data-job-resume]`, `[data-job-cancel]` | Per-render listeners call preview create/stop, owner reconcile/resume and cancel | Proxy → Gateway. Parent Job ownership, runtime↔job relation, idempotency, lease fencing and cross-tenant denial remain #233–#236. |
| 2455–2482 | Runner repository/ref/commit/OS/list/job/runner controls | Direct `addEventListener` for refresh, selection, immutable SHA verification, job create and Runner create | Public GitHub reads plus Proxy/Gateway mutations. UI target selection and verified SHA are inputs, not authorization; Runner enrollment/execution remains separately gated. |
| 2621–2626 | Infrastructure refresh/create/OS catalog/cloud gate/VM gate and delegated Infrastructure tab | Direct listeners; gate toggles and infrastructure create/lifecycle calls | Proxy → Gateway. Owner/Operator, per-resource ownership, gate state, typed confirmation and audit must be independently checked server-side. |
| 2658–2677 | Navigation search, `[data-quick-tab]`, nav reset, self-check, document keydown | Filter navigation, activate tab, structural self-check and keyboard navigation | Browser-local. Self-check remains structural/read-only; it does not produce a durable audit event. |

### 10.2 Render-time generated action controls

| Generated selector | Creation / binding anchors | Handler target | Required backend or local invariant |
|---|---:|---|---|
| `[data-route-edit]` | 895–896 | `beginRouteEdit(id)` | Local registry ID must resolve to one current row; no server authority. |
| `[data-route-delete]` | 895–897 | Filter route and dependent edges locally | Preserve registry graph consistency; no server deletion. |
| `[data-route-node]` | 902–907 | Drag/drop, keyboard selection | Reject self-edge/invalid endpoints; local graph only. |
| `[data-edge-delete]` | 909–910 | Remove indexed edge and re-render | Index must refer to current edge list; local graph only. |
| `[data-copy-command]` | 997–999 | Clipboard copy | Copy only; never execute. |
| `[data-code-nav-route]` | 1187–1197 | Select route-map row and navigate/highlight | Result must resolve to a declared safe mapping; no runtime route mutation. |
| `[data-runner-stop]` | 2145–2147 | `runnerStop(id)` | Server must authorize the selected Runner and verify owner/tenant and lifecycle state. |
| `[data-local-runner-action]` | 2165–2167 | `localRunnerControl(workerId, action)` | Server must authorize action and worker owner; drain/enable is not credential enrollment. |
| `[data-job-preview]` | 2217, 2224 | `buildJobPreview(jobId)` | Resolve parent Job under caller ownership before creating preview. |
| `[data-job-preview-stop]` | 2217, 2225 | `buildJobPreviewStop(jobId)` | Prove preview runtime belongs to the selected Job and caller. |
| `[data-job-resume]` | 2220, 2226 | `buildJobResume(jobId)` | Owner reconciliation, worker stopped, workspace cleaned, exact state/lease checks. |
| `[data-job-cancel]` | 2221, 2227 | `buildJobCancel(jobId)` | Caller must own Job; cancellation must be idempotent and have no cross-tenant side effect. |
| `[data-infra-action]` | 2572, 2576 | `infraAction(id, action)` | Server must bind resource to tenant/owner, allow only valid lifecycle transitions and persist actor audit. |

The source uses a mix of direct element bindings and per-render listener attachment. Rendered rows are replaced when their parent `innerHTML` is rebuilt; therefore this inventory does not assume one permanent listener or one generated element per attribute occurrence. Attribute occurrence counts in §2 are source-text counts, not runtime instance counts.

### 10.3 Exact test anchors and uncovered behavior

| Existing test | Evidence it establishes | Not established |
|---|---|---|
| `test_all_tool_views_exist` | Declared view/control IDs exist in source | That every control has a handler, is reachable, or works in a real browser |
| `test_control_center_accessibility_responsiveness_and_keyboard_shortcuts` | Source-level keyboard/responsive/accessibility contract | Full WCAG conformance or all dynamically rendered control states |
| `test_control_center_self_check_is_structural_and_preserves_read_only` | Self-check remains structural/read-only | Durable server audit, API authorization or runtime route registration |
| `test_safe_external_links_and_input_escaping` | External-link and escaping source contract | All dynamic action payloads are safe or authorized |
| `test_shared_github_account_and_repository_selector_contract` | Shared selector source contract | Private installation authorization, tenant membership or every view-specific selector event |
| `test_project_import_is_authenticated_read_only_and_local_path_free` | Import read-only/authenticated source contract | Full import→build→preview→test journey and cross-tenant denial |
| `test_terminal_studio_dashboard_uses_app_authorized_fixed_template_execution` | Fixed-template and app-authorized Terminal UI contract | OS isolation, target-host acceptance, backend tenant ownership or actual execution safety |
| `test_terminal_visual_command_builder_is_typed_and_preview_only` | Typed preview-only command builder | Server-side stale parameter/grant rejection under replay or concurrency |
| `test_independent_infrastructure_gate_controls_are_backend_driven` | Gate controls read backend state and require privileged role/phrase in UI | Every resource lifecycle route's ownership, actor audit and denial/no-side-effect behavior |
| `test_job_queue_exposes_checkpoint_status_and_owner_unknown_reconciliation` | Job UI exposes checkpoint and explicit unknown-state reconciliation contract | Caller-to-Job ownership, lease fencing or cross-tenant child-resource denial |

**Explicit coverage gaps:** No dedicated Dashboard contract test was identified for each individual generated Runner stop, local Runner action, Job preview stop/resume/cancel, Infrastructure row lifecycle action, or every Terminal event transition. The absence of a dedicated test in this file is not proof that no lower-level test exists; it means a source-to-test crosswalk must locate and inspect any such test before marking coverage. The next #231 slice must trace each privileged selector through exact Proxy and Gateway predicates, service/store transaction, actor/tenant/resource binding, audit write/read-back and positive plus adversarial HTTP assertions.

### 10.4 Inventory completion boundary

This section advances static event-registration and generated-control mapping. It does not close #231 acceptance: runtime DOM states, every production module dependency, complete route/method authorization matrix, store/audit transaction evidence and per-action negative HTTP tests remain outstanding. No runtime code, database, credentials, permissions, cloud resources, Runner enrollment, Terminal execution, deployment or publish behavior changed.

