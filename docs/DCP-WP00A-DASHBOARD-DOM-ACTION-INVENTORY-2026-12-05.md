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

## 11. High-centrality production module dependency and test crosswalk

**Source baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`. This is a verified high-centrality import graph slice and test-module crosswalk, not yet a complete graph of all 107 production Python files. Imports below are from source import declarations; runtime plugin loading, dynamic imports and workflow invocation are separate edges.

### 11.1 Gateway request and domain-store spine

| Production module | Direct local dependencies observed | Main responsibility / test anchors |
|---|---|---|
| `tools/cloud_gateway/server.py` | `policy`, `http_json`, `service`, `provider_router`, `azure_provider_runtime`, `store`, `github_app_runtime`, `public_github`, `recon_api`, `job_control`, `artifacts`, `runner_registry`, `scheduler`, `infrastructure`, `infrastructure_gates`, `document_workflow.gateway`, `project_intelligence`, Local Runner project/workspace/runtime, `preview`, Terminal catalog/templates/grants/contract/authorization | HTTP routing and composition root. `tests/test_cloud_gateway.py` (17 tests), `tests/test_cloud_gateway_proxy_authorization.py` (3), plus route-specific suites below. |
| `tools/cloud_gateway/service.py` | `policy`, `store` | Runner lifecycle/business service. Covered by `tests/test_cloud_gateway.py` and Runner lifecycle/registry tests. |
| `tools/cloud_gateway/policy.py` | Standard library only in inspected imports | Request/profile validation and policy primitives. `tests/test_cloud_gateway.py`, plus provider/budget suites. |
| `tools/cloud_gateway/store.py` | `sqlite_security` | Runner persistence and SQLite private-file setup. `tests/test_cloud_gateway.py` and store-focused tests. |
| `tools/cloud_gateway/job_control.py` | `sqlite_security`, `terminal_catalog`, `terminal_execution_contract`, `terminal_grants` | Durable Job state, lease/checkpoint/retry and Terminal grant binding. `tests/test_cloud_gateway_job_control.py` (28 tests). |
| `tools/cloud_gateway/runner_registry.py` | `sqlite_security` | Worker identity, heartbeat, capability and lifecycle registry. `tests/test_cloud_gateway_runner_registry.py` (11 tests). |
| `tools/cloud_gateway/artifacts.py` | No project-local import in inspected header | Immutable artifact metadata/blob operations. `tests/test_cloud_gateway_artifacts.py` (5 tests); gateway download ownership must additionally be proven at HTTP boundary. |
| `tools/cloud_gateway/infrastructure.py`, `infrastructure_gates.py` | `sqlite_security` | Infrastructure resource state and independent gates. `tests/test_cloud_gateway_infrastructure_api.py` (16 tests) plus infrastructure store/gate suites. |
| `tools/cloud_gateway/terminal_grants.py` | `sqlite_security`, Terminal execution contract | Grant persistence, digest binding and consumption. `tests/test_cloud_gateway_runner_terminal_grant.py` (6) and JobStore tests. |
| `tools/cloud_gateway/terminal_templates.py` | `sqlite_security` | Inert imported template store and review trail. `tests/test_cloud_gateway_terminal_templates.py` (8) and infrastructure API tests. |
| `tools/cloud_gateway/terminal_authorization.py` | Terminal catalog, execution contract, grants, Local Project registry | Project/workspace-bound app authorization. Terminal HTTP and pipeline tests; the source graph alone does not prove cross-tenant authorization. |

### 11.2 Identity, provider and integration subgraphs

| Subgraph | Observed dependency direction | Test modules |
|---|---|---|
| OIDC session and ingress | `oidc_deployment` → `oidc_auth_service`, `oidc_client`, `oidc_config`, `oidc_session_store`, `oidc_wsgi`, `oidc_trusted_proxy`; auth service → assertion/client/config/session store; edge signer → assertion; session store → `sqlite_security` | `tests/test_cloud_gateway_oidc_auth_service.py` (4), `tests/test_cloud_gateway_oidc_session_store.py` (6), plus OIDC client/config/deployment/edge/ingress suites. |
| Azure provider runtime | `azure_provider_runtime` → network policy, egress verifier, guest profile, managed identity, VM provider and Runner bootstrap; `azure_runtime` additionally → Key Vault | Azure egress/identity/network/runtime/VM/security suites and provider runtime tests. |
| GitHub App Runner runtime | `github_app_runtime` → managed identity, GitHub App, Key Vault, Runner cleanup; cleanup → GitHub App; GitHub App → bounded `safe_http` | `tests/test_cloud_gateway_github_app.py`, `..._github_app_runtime.py`, Runner cleanup/bootstrap suites. |
| Provider abstraction | `provider_router` → shared `RunnerInstance` contract and policy profiles; `cloud_runner.backend` → `runner_backend.cloud_api`, manager and provider contract | `tests/test_cloud_runner_backend.py`, `tests/test_cloud_runner_workflow_client.py`, cloud Runner API/E2E/OpenAPI suites. |
| Document Workflow | `document_workflow.gateway` → writer and Local Project registry; Local Project registry → file-safety primitives | `tests/test_document_workflow_gateway.py` (11), `tests/test_document_workflow_writer.py` (11), plus Gateway integration tests. |
| Research OS / recon adapter | Gateway server → `recon_api` and public GitHub catalog; Dashboard OAuth/handoff separately calls configured Research OS origin | `tests/test_recon_api.py`, Local Auth Proxy and Dashboard OAuth contract tests. These are distinct identity and API boundaries. |

### 11.3 Local Runner and host-security subgraphs

| Subgraph | Observed dependency direction | Test modules |
|---|---|---|
| Runner application entry | `local_runner_agent.__main__` → client, checkout, execution, service, web build, browser test, pipeline, Terminal executor, workspace, Local Project registry and Runner preflight | `tests/test_local_runner_agent.py` (9), CLI/readiness/launcher suites. |
| Job pipeline | `pipeline` → artifacts, checkout, Local Project, execution, Terminal executor, Terminal contract, workspace, web build, browser test and heartbeat | `tests/test_local_runner_pipeline_e2e.py` (13), artifact/checkout/execution/workspace/heartbeat suites. |
| Workspace and project safety | checkout → workspace, Local Project and file safety; artifacts/web build → workspace/file safety; Local Project → file safety; execution → workspace | Local Runner checkout/workspace/snapshot/hardlink/artifact tests. |
| Terminal host enforcement | Terminal executor → Gateway Terminal catalog/contract, Terminal isolation, Linux sandbox, Windows PSEC launcher/projection; Terminal isolation → Windows PSEC probe | `tests/test_terminal_executor.py`, `test_terminal_isolation.py`, `test_linux_sandbox.py`, Windows PSEC/launcher/projection suites and pipeline E2E. |
| Windows protected file operations | handle-relative operations → ACL handle manager and ACL; PSEC launcher → PSEC probe, ACL and ACL handles; host acceptance → PSEC, launcher and workspace projection | `tests/test_windows_handle_relative_file_ops.py`, `test_windows_psec*.py`, plus native Windows jobs. Hosted acceptance and opt-in dedicated-host acceptance must remain separately classified. |
| Local Auth Proxy and protected bootstrap | `tools/local_auth_proxy.py` → `http_json`, protected bootstrap transaction; protected bootstrap → Windows protected state and ACL; protected state → ACL handles, ACL and handle-relative file operations | `tests/test_local_auth_proxy.py` (31), bootstrap transaction, reset-owner and Windows protected-state tests. |

### 11.4 Exact source-to-test anchors and known HTTP coverage limits

The following test functions were enumerated from the exact named files on this source baseline. Counts are test function definitions in those files, not total runtime collection counts.

| Test module | Test functions | Representative exact assertions |
|---|---:|---|
| `test_cloud_gateway.py` | 17 | `test_auth_and_health`, `test_authenticated_post_and_replay`, `test_document_write_api_requires_owner_same_origin_and_csrf`, `test_owner_scope_proposal_approval_and_readback`, `test_disabled_never_invokes_provider` |
| `test_cloud_gateway_proxy_authorization.py` | 3 | `test_operator_can_read_session_but_cannot_create_runner`, `test_operator_cannot_terminate_runner`, `test_unsupported_http_methods_are_not_dispatched` |
| `test_cloud_gateway_job_control.py` | 28 | `test_expired_lease_is_requeued_and_old_worker_is_fenced`, `test_checkpoint_is_monotonic_idempotent_and_lease_bound`, `test_resume_unknown_requires_state_and_attempt_budget`, `test_worker_ownership_and_missing_job` |
| `test_cloud_gateway_runner_registry.py` | 11 | `test_stale_runner_is_reported_offline_and_cannot_claim`, `test_claim_skips_jobs_not_supported_by_runner` |
| `test_cloud_gateway_artifacts.py` | 5 | `test_stores_hash_and_returns_immutable_metadata`, `test_rejects_path_names_oversize_and_non_owner`, `test_download_rejects_blob_tampering` |
| `test_cloud_gateway_infrastructure_api.py` | 16 | `test_operator_cannot_delete_resource`, `test_gate_changes_are_owner_only_and_csrf_protected`, `test_unauthenticated_inventory_is_rejected` |
| `test_cloud_gateway_terminal_templates.py` | 8 | `test_imported_templates_are_persisted_disabled_and_audited`, `test_owner_review_approval_keeps_template_non_executable_and_audited`, `test_owner_review_rejects_bad_confirmation_stale_hash_and_repeat` |
| `test_cloud_gateway_runner_terminal_grant.py` | 6 | `test_authenticated_runner_consumes_job_bound_grant`, `test_runner_cannot_verify_a_grant_for_another_job`, `test_expired_job_lease_is_rejected` |
| `test_cloud_gateway_oidc_auth_service.py` | 4 | `test_state_is_bound_to_browser_and_one_time`, `test_secure_cookie_and_logout_revoke_session`, `test_session_rotation_invalidates_old_handle` |
| `test_cloud_gateway_oidc_session_store.py` | 6 | `test_transaction_rejects_wrong_browser_and_expiry`, `test_expired_session_is_not_authenticated`, `test_rejects_unverified_role_and_invalid_subject` |
| `test_local_auth_proxy.py` | 31 | `test_origin_and_csrf_protections_fail_closed`, `test_unknown_api_route_remains_denied`, `test_recon_reads_require_owner_session_and_use_gateway_proxy`, `test_runner_credentials_are_not_forwarded_across_redirects` |
| `test_local_runner_pipeline_e2e.py` | 13 | `test_job_runs_from_claim_through_checkout_flutter_and_terminal_state`, `test_cancel_requested_during_build_stops_process_and_finishes_cancelled`, `test_terminal_template_runs_only_after_grant_in_the_actual_registered_project_workspace` |
| `test_local_runner_agent.py` | 9 | `test_offline_enrollment_uses_dedicated_token_and_never_claims`, `test_runner_client_verifies_terminal_grant_using_runner_credential`, `test_runner_credentials_are_not_forwarded_across_redirects` |
| `test_document_workflow_gateway.py` | 11 | `test_scope_does_not_allow_other_project_directories`, `test_revoked_grant_blocks_new_proposals_and_pending_approval`, `test_idempotency_key_cannot_be_reused_for_different_content` |
| `test_document_workflow_writer.py` | 11 | `test_reconcile_file_written_before_journal_commit`, `test_symlink_target_is_rejected`, `test_journal_must_be_outside_workspace` |

**Observed coverage gaps requiring explicit disposition:**
- Gateway Proxy authorization test module has only three test functions in this baseline; these do not constitute a complete route × method × role × tenant × resource-owner matrix.
- ArtifactStore unit tests cover metadata/hash/tamper/non-owner inputs, but the source-level Gateway artifact-download path still requires a parent Job ownership and tenant-substitution HTTP test before cross-tenant access can be accepted.
- JobStore tests exercise worker ownership and lease fencing, but do not by themselves prove that every Dashboard caller is authorized for each Job child resource (logs, preview create/stop, cancel, resume and artifact download).
- Infrastructure API role/gate tests do not by themselves prove canonical tenant ownership for every resource read/lifecycle/delete operation.
- Runner Registry unit tests and cloud Runner API tests are separate boundaries; registry worker identity is not equivalent to Dashboard principal/tenant ownership.
- The test counts above are per-file function definitions. They must not be summed and presented as the full unittest runtime count; the exact CEEP/Validate run logs remain the runtime evidence source.

### 11.5 Completion boundary

This graph covers the high-centrality request, persistence, identity, provider, Local Runner, Document Workflow and host-security edges inspected in this tranche. It is intentionally not labeled the complete production-module graph: remaining files (including smaller adapters, scripts, CLI entry points, platform-specific helpers and dynamically loaded modules) must be inventoried and linked to their owning tests/workflows in #231 before acceptance. All missing route/resource/tenant/audit edges remain UNKNOWN or explicit implementation gaps, not PASS.

## 12. Complete production/tooling Python module inventory and test ownership map

**Exact source baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`. The recursive Git tree contains exactly **107 Python files outside `tests/`**. All 107 paths below are enumerated. This closes the *file inventory* denominator gap; it does not by itself prove each module's runtime behavior or acceptance.

### 12.1 Exhaustive file register (107/107)

- **scripts (1)**: audit_test_inventory.py
- **tools root (12)**: architecture_planner.py, dcp_automation_controller.py, dcp_project_intelligence.py, dev_environment.py, http_json.py, local_auth_proxy.py, local_runner_manager.py, project_intelligence.py, protected_bootstrap_transaction.py, reset_owner_password.py, universal_runner_factory.py, windows_protected_state.py
- **tools/cloud_gateway (50)**: __init__.py, artifacts.py, azure_budget.py, azure_egress.py, azure_guest_profile.py, azure_identity.py, azure_network_policy.py, azure_provider_runtime.py, azure_runtime.py, azure_vm.py, budget_guard.py, github_app.py, github_app_runtime.py, github_runner_online.py, infrastructure.py, infrastructure_gates.py, job_control.py, key_vault.py, local_mode.py, oidc_assertion.py, oidc_auth_service.py, oidc_client.py, oidc_config.py, oidc_deployment.py, oidc_edge_signer.py, oidc_session_store.py, oidc_trusted_proxy.py, oidc_wsgi.py, orka.py, orka_bootstrap.py, policy.py, preflight.py, preview.py, provider_router.py, public_github.py, recon_api.py, runner_bootstrap.py, runner_cleanup.py, runner_registry.py, safe_http.py, scheduler.py, server.py, service.py, sqlite_security.py, store.py, terminal_authorization.py, terminal_catalog.py, terminal_execution_contract.py, terminal_grants.py, terminal_templates.py
- **tools/cloud_runner (3)**: __init__.py, __main__.py, backend.py
- **tools/document_workflow (3)**: __init__.py, gateway.py, writer.py
- **tools/local_image_lab (2)**: __init__.py, backend.py
- **tools/local_runner_agent (27)**: __init__.py, __main__.py, artifacts.py, browser_test.py, checkout.py, client.py, execution.py, file_safety.py, heartbeat.py, linux_host_acceptance.py, linux_sandbox.py, local_project.py, pipeline.py, runtime.py, service.py, terminal_executor.py, terminal_isolation.py, web_build.py, windows_handle_relative_file_ops.py, windows_psec.py, windows_psec_acl.py, windows_psec_acl_handles.py, windows_psec_host_acceptance.py, windows_psec_launcher.py, windows_psec_projection.py, windows_psec_spec.py, workspace.py
- **tools/mcp_engine (3)**: __init__.py, engine.py, server.py
- **tools/runner_agent (2)**: agent.py, preflight.py
- **tools/runner_backend (4)**: __init__.py, cloud_api.py, manager.py, provider.py

### 12.2 Verified high-centrality static import edges

Import declarations were inspected from the source files at the exact baseline. This is a static import graph: conditional imports, dynamic imports, subprocess/CLI invocation, workflow dispatch, plugin loading and runtime data-flow edges must be recorded separately where applicable.

- Gateway composition root `cloud_gateway/server.py` imports policy, service, provider router, Azure provider runtime, RunnerStore, GitHub App runtime, public GitHub catalog, Recon API, JobStore, ArtifactStore, RunnerRegistry, Scheduler, Infrastructure manager/gates, Local Project registry, Document Workflow gateway, Project Intelligence, Workspace/Runtime managers, Preview manager and Terminal catalog/template/grant/contract/authorization.
- Durable job and worker stores: `job_control.py` → `sqlite_security.py`, Terminal catalog, execution contract and grants; `runner_registry.py` → `sqlite_security.py`; `store.py`, `artifacts.py`, `infrastructure.py`, `infrastructure_gates.py`, `terminal_templates.py`, `terminal_grants.py`, `oidc_session_store.py` each use the SQLite/security or persistence boundary as applicable.
- Azure provider: `azure_provider_runtime.py` → network policy, egress verifier, guest profile, managed identity, VM provider and Runner bootstrap; `azure_runtime.py` additionally → Key Vault. `azure_budget.py` → managed identity and bounded safe HTTP; `azure_identity.py` and `key_vault.py` → bounded safe HTTP.
- GitHub App runtime: `github_app_runtime.py` → managed identity, GitHub App client, Key Vault and Runner cleanup; `runner_cleanup.py` → GitHub App error contract; `github_app.py` → bounded safe HTTP.
- OIDC: deployment → auth service/client/config/session store/WSGI/trusted-proxy middleware; auth service → assertion mapping, OIDC client/config and session store; edge signer → assertion signing; session store → SQLite security.
- Terminal: authorization → catalog, execution contract, grant store and Local Project registry; grant store → SQLite security and parameter digest; JobStore → Terminal contract/grant; Local Runner Terminal executor → catalog/contract, isolation, Linux sandbox, Windows PSEC launcher/projection.
- Document Workflow: gateway → writer and Local Project registry; writer performs constrained filesystem writes. Local Project registry → file-safety helpers.
- Local Runner: entrypoint → client, checkout, execution, service, web build, browser test, pipeline, Terminal executor, workspace, Local Project registry and Runner preflight; pipeline → artifacts, checkout, Local Project, execution, Terminal, workspace, web build, browser test and heartbeat. Checkout/artifact/web-build/Local Project code shares workspace and file-safety primitives.
- Windows host security: handle-relative file operations → ACL handle manager and ACL; PSEC launcher → probe, ACL and ACL handles; host acceptance → probe, launcher and projection; protected bootstrap transaction → protected state and ACL; protected state → ACL handles, ACL and handle-relative operations.
- Provider abstraction: Cloud Runner backend → Runner backend cloud API, manager and provider contract; cloud API → bounded Gateway safe HTTP and RunnerInstance; provider router → RunnerInstance contract and policy profiles.
- MCP: MCP server → MCP engine; the engine and CLI share the native tool implementation.

### 12.3 Module family → test-suite ownership

| Module family | Exact test modules present in the baseline | Coverage classification |
|---|---|---|
| Test inventory script | `tests/test_audit_test_inventory.py` | Direct inventory-tool tests. |
| Architecture / project intelligence | `tests/test_architecture_planner.py`, `tests/test_project_intelligence.py` | Direct planner/discovery tests; CLI wrapper paths are not all independently exercised. |
| Gateway core, policy, persistence, HTTP and routes | `tests/test_cloud_gateway.py`, `test_cloud_gateway_runtime.py`, `test_cloud_gateway_proxy_authorization.py`, `test_http_json_security.py`, `test_sqlite_security.py` | Gateway composition and security suites; not a complete route × method × role × tenant × owner matrix. |
| Gateway Azure / budgets / provider | `tests/test_cloud_gateway_azure_egress.py`, `_azure_guest_profile.py`, `_azure_identity.py`, `_azure_network_policy.py`, `_azure_provider_runtime.py`, `_azure_runtime.py`, `_azure_security.py`, `_azure_vm.py`, `_budget_lifecycle.py`, `_provider_budget.py` | Direct family suites; exact module ownership varies by test and fixture. |
| Gateway GitHub App / public GitHub / Recon | `tests/test_cloud_gateway_github_app.py`, `test_cloud_gateway_github_app_runtime.py`, `test_cloud_gateway_runner_cleanup.py`, `test_public_github_catalog.py`, `test_recon_api.py` | Direct integration and bounded-HTTP suites. |
| Gateway Infrastructure / Job / Runner / Preview | `tests/test_cloud_gateway_infrastructure.py`, `_infrastructure_api.py`, `_infrastructure_gates.py`, `_job_control.py`, `_runner_registry.py`, `_scheduler_integration.py`, `test_authenticated_preview.py`, `test_cloud_gateway_artifact_download.py`, `test_cloud_gateway_artifacts.py` | Store/API tests exist; parent-resource tenant ownership and complete route-level checks remain separate acceptance obligations. |
| Gateway OIDC | `tests/test_cloud_gateway_oidc_auth_service.py`, `_oidc_client.py`, `_oidc_config.py`, `_oidc_deployment.py`, `_oidc_edge_signer.py`, `_oidc_ingress_contract.py`, `_oidc_nginx_ingress.py`, `_oidc_session_store.py`, `_oidc_trusted_proxy.py`, `_oidc_wsgi.py` | OIDC component and ingress suites. |
| Gateway Terminal | `tests/test_cloud_gateway_terminal_catalog.py`, `test_terminal_execution_contract.py`, `test_terminal_grants.py`, `test_cloud_gateway_terminal_templates.py`, `test_cloud_gateway_runner_terminal_grant.py`, `test_terminal_executor.py`, `test_terminal_isolation.py` | Contract/store/executor tests; OS-specific target-host acceptance is separately classified. |
| Cloud Runner / provider abstraction | `tests/test_cloud_runner_backend.py`, `test_cloud_runner_dashboard_contract.py`, `test_cloud_runner_e2e_acceptance.py`, `test_cloud_runner_openapi.py`, `test_cloud_runner_user_api.py`, `test_cloud_runner_workflow_client.py` | API/backend and E2E contract suites; provisioning remains approval-gated. |
| Automation controller | `tests/test_dcp_automation_controller.py` | Direct controller suite; read-only planning is not execution authority. |
| Development environment | `tests/test_dev_environment.py` | Direct helper suite. |
| Document Workflow | `tests/test_document_workflow_gateway.py`, `tests/test_document_workflow_writer.py` | Direct gateway/writer suites. |
| Auth Proxy / bootstrap / owner reset | `tests/test_local_auth_proxy.py`, `test_local_auth_proxy_project_routes.py`, `test_local_auth_proxy_workflow_contract.py`, `test_protected_bootstrap_transaction.py`, `test_reset_owner_password.py` | Direct boundary and transaction suites; native Windows protected-state acceptance remains separately classified. |
| Local Image Lab | `tests/test_local_image_lab.py` | Direct backend suite. |
| Local Runner agent, pipeline and workspace | `tests/test_local_runner_agent.py`, `test_local_runner_artifacts.py`, `test_local_runner_checkout.py`, `test_local_runner_execution.py`, `test_local_runner_heartbeat.py`, `test_local_runner_heartbeat_io_integration.py`, `test_local_runner_pipeline_e2e.py`, `test_local_runner_service.py`, `test_local_runner_workspace.py`, `test_local_runtime.py`, `test_local_web_build.py`, `test_browser_test.py` | Component and pipeline suites; exact test-to-class mapping still needs runtime collection and fixture crosswalk. |
| Runner CLI / preflight / manager | `tests/test_runner_agent.py`, `test_runner_agent_gateway_e2e.py`, `test_runner_preflight.py`, `test_local_runner_manager.py`, `test_local_runner_cli.py`, `test_local_runner_readiness.py` | Direct and E2E suites; hosted tests do not establish dedicated target-host acceptance. |
| MCP engine | `tests/test_native_mcp_engine.py`, `tests/test_native_mcp_server.py` | Direct engine/server suites. |
| Windows PSEC / ACL / handle-relative / projection | `tests/test_windows_handle_relative_file_ops.py`, `test_windows_psec.py`, `test_windows_psec_acl.py`, `test_windows_psec_acl_handles.py`, `test_windows_psec_acl_real_host.py`, `test_windows_psec_appcontainer_effective_access.py`, `test_windows_psec_host_acceptance.py`, `test_windows_psec_launcher.py`, `test_windows_psec_projection.py`, `test_windows_psec_spec.py`, `tests/windows_wp06_target_host_acceptance.py` | Windows-targeted unit/host suites; opt-in and self-hosted results must remain SKIPPED/UNKNOWN until actually run. |

### 12.4 Explicitly unproven edges and next acceptance work

1. The 107/107 inventory closes the file denominator, but the test-family table is not yet a one-to-one module→test-function assertion map for every module. In particular, package `__init__.py` exports, thin CLI wrappers, runtime entrypoints, helper scripts and provider factories need exact symbol-level test anchors or explicit `NO-DEDICATED-TEST` disposition.
2. Import edges do not prove runtime call order, route invocation, dependency injection, subprocess entrypoints, workflow triggers or authorization. These require source call-site and workflow job mapping.
3. No complete per-route/method matrix is implied by the existence of the test suites above. Cross-tenant and cross-resource negative tests must prove the caller's tenant/owner is compared to the parent resource before data is read, streamed, changed or deleted.
4. Artifact download must prove caller-to-parent-Job ownership before blob streaming; Job children (logs, previews, cancel/resume, artifacts) must enforce parent-job ownership; Infrastructure and Cloud Runner resource operations must enforce canonical tenant/resource ownership; audit writes must bind actor and tenant.
5. Record each test as runtime-collected, skipped, or not collected on exact workflow/job/OS, rather than treating a test file or function definition as PASS.

This section closes the complete **file inventory** and adds static high-centrality import/test-family mapping. WP00-A #231 remains IN_PROGRESS until every route/method, every module's test disposition, workflow edges, all PR evidence and stale-document reconciliation meet the acceptance contract.

## 13. Route-level authorization and parent-resource ownership findings

**Source baseline:** `main@7fce61318e62593371de888e08b5b676e17ee12a`. Source lines below are exact 1-based line anchors from that baseline. The table distinguishes role checks from tenant/resource ownership; an Owner/Operator check is not a tenant-isolation proof.

| Route / method | Proxy and Gateway evidence | Role / ownership finding | Test anchor / disposition |
|---|---|---|---|
| `GET /api/cloud-runners/status` | Proxy GET allowlist and forwarding: `tools/local_auth_proxy.py:37, 630-695`; Gateway generic identity gate: `server.py:650-654`; handler: `server.py:720-721` | Requires authenticated Proxy identity but has no Owner/Operator predicate before returning control/provisioning/budget status. | `tests/test_cloud_gateway_proxy_authorization.py` lacks a member-denial test. **OPEN P2**; review thread on PR #188. |
| `GET /api/cloud-runners` | Same dispatch; `server.py:722-723` calls `service.list_recent(50)`. | No Owner/Operator predicate; inventory returned to any authenticated identity admitted to generic `/api/*`. Service listing is global and has no tenant argument. | **OPEN P2**; add member negative HTTP test and owner/operator positive controls. |
| `GET /api/cloud-runners/{id}` | Same dispatch; `server.py:724-733` calls `service.get(rid)`. | No Owner/Operator predicate and no visible tenant/resource owner comparison. | **OPEN P2**; add member denial and cross-tenant/resource substitution tests. |
| `GET /api/jobs`, `/{id}`, `/{id}/logs`, `/{id}/events`, `/{id}/artifacts` | `server.py:456-544`; Proxy path/query allowlist `local_auth_proxy.py:630-695`. | Gateway requires Owner/Operator, but JobStore list/get/log/event/artifact lookup is global in the inspected path. No caller-to-job tenant/owner comparison is visible. | JobStore tests prove worker lease ownership, not Dashboard caller ownership. **OPEN WSP-02/03/04**. |
| `GET /api/artifacts/{id}/download` | `server.py:592-610`; Proxy stream boundary `local_auth_proxy.py:489-545, 614-624`. | Gateway requires Owner/Operator and streams `ArtifactStore.open(artifact_id)`; no parent Job load/owner/tenant comparison is visible before opening the blob. | `tests/test_cloud_gateway_artifact_download.py` plus ArtifactStore unit tests; add parent-Job cross-tenant denial before stream. **OPEN P2 security boundary**. |
| `GET /api/infrastructure`, `/{id}`, `/{id}/events` | `server.py:560-591`; Proxy allowlist `local_auth_proxy.py:654-660`. | Owner/Operator required, but list/inspect/events call manager/store using resource ID without visible caller tenant/owner predicate. | Infrastructure role/gate tests exist; no complete tenant substitution matrix. **OPEN WSP-02/03/04**. |
| `DELETE /api/jobs/{job}/previews/{runtime}` | Proxy same-origin/session/CSRF `local_auth_proxy.py:906-927`; Gateway `server.py:1629-1646`. | Owner + same-origin + CSRF and existence of global Job; no caller-to-parent-Job owner/tenant comparison visible before stopping preview. | Add foreign-job/runtime negative test. **OPEN**. |
| `DELETE /api/infrastructure/{id}` | Proxy `local_auth_proxy.py:928-936`; Gateway `server.py:1648-1672`. | Owner + same-origin + CSRF; manager.delete(resource_id) has no visible caller tenant/owner context. | Existing Owner/Operator role test is not tenant isolation. **OPEN**. |
| `DELETE /api/cloud-runners/{id}` | Proxy `local_auth_proxy.py:938-940`; Gateway `server.py:1671-1688`. | Owner + same-origin + CSRF; service.terminate(rid) is global in this route; no tenant/resource ownership predicate visible. | Add cross-tenant/resource substitution denial. **OPEN**. |
| `GET /api/github/repositories` and repository refs/projects/commits | `server.py:657-708`. | Generic identity required. Repository installation access checks exist for repository-specific operations; the catalog route itself has no explicit role predicate. Confirm intended Member policy and ensure installation scope remains authoritative. | `tests/test_public_github_catalog.py`, Gateway repository tests. **POLICY/ROLE EXPECTATION UNKNOWN**. |
| `POST /api/jobs`, resume/cancel and preview create | `server.py:1260-1410`; Proxy `local_auth_proxy.py:797-838`. | Owner/Operator + same-origin + CSRF; selected actions Owner-only. However, cancel/resume/preview resolve global Job IDs; no tenant owner predicate is visible. | Existing job/preview tests cover state/role and lease; cross-tenant parent-resource matrix remains **OPEN**. |
| `POST /api/infrastructure` and lifecycle actions | `server.py:1213-1260`; Proxy `local_auth_proxy.py:870-887`. | Owner/Operator for create/lifecycle, Owner-only for DELETE; approval/gate controls exist. Canonical tenant ownership for resource lifecycle remains unproven. | Infrastructure API/gate suites; **OPEN**. |
| `/v1/runner/*` machine-authenticated methods | `server.py:1410-1550` (POST) and `server.py:610-649` (GET cleanup status). | Uses runner credential identity and active worker/job lease checks; this is a distinct machine-authority boundary, not Dashboard session authorization. | Runner pipeline, lease and grant tests. Preserve separate role and threat model. |

### 13.1 Existing Proxy authorization test coverage

At the baseline, `tests/test_cloud_gateway_proxy_authorization.py` contains only three test functions:
- `test_operator_can_read_session_but_cannot_create_runner`
- `test_operator_cannot_terminate_runner`
- `test_unsupported_http_methods_are_not_dispatched`

These tests do not cover a verified `member` attempting Cloud Runner status, inventory or detail reads. The exact unresolved PR #188 review finding (P2) identifies that gap. A second unresolved PR #188 finding (P3) identifies `::1` acceptance while the final server binds using IPv4-only `ThreadingHTTPServer` at `server.py:1890-1892`; either reject IPv6 loopback in configuration validation or use an IPv6-capable server. Both findings remain unresolved and PR #188 must not be merged as-is.

### 13.2 Parent-resource ownership is the critical cross-cutting gap

The current Gateway role checks are necessary but insufficient for tenant isolation:
- A principal with Owner/Operator role can address a global Job, artifact, preview, infrastructure resource or Cloud Runner identifier.
- The inspected stores and service APIs do not consistently receive a canonical tenant/owner context.
- A child resource must be authorized through its parent resource (for example, artifact → Job → tenant), before content is opened or streamed.
- Audit events must bind the verified actor and tenant to the same transaction as the protected mutation.
- Negative tests must attempt cross-tenant and wrong-owner substitutions using real HTTP handlers, not only direct Store methods.

Required ownership: #233 (stores), #234 (Proxy/Gateway enforcement), #235 (adversarial HTTP suite), #236 (revocation/lease/concurrency), #242 (Dashboard integration), then #246 final H3. All missing predicates remain UNKNOWN/gaps, not PASS.



## 14. Dashboard privileged-action test-function crosswalk

**Source baseline:** Dashboard/API source and tests at `main@7fce61318e62593371de888e08b5b676e17ee12a`. Test names below were read from the exact test files on that baseline. This table maps existing function-level evidence; it does not claim that every action has an isolated test or that a function's existence means it passed in a particular runtime job.

| Dashboard action family | Proxy / Gateway route anchors | Exact existing test-function anchors | Remaining acceptance gap |
|---|---|---|---|
| Document Workflow proposal / approval / read-back | Dashboard `index.html:783-853`; Gateway document routes `server.py:1260-1410`; Proxy same-origin/session/CSRF dispatch | `tests/test_cloud_gateway.py::test_owner_scope_proposal_approval_and_readback`; `test_document_write_api_requires_owner_same_origin_and_csrf`; `test_write_scope_is_empty_by_default` | Add actor/tenant/project ownership and audit transaction assertions; verify the exact test is collected in each claimed workflow. |
| Cloud Runner create / status / inventory / detail / delete | `server.py:720-733, 1671-1688`; Proxy GET allowlist and mutation dispatch in `local_auth_proxy.py` | `tests/test_cloud_gateway_proxy_authorization.py::test_operator_can_read_session_but_cannot_create_runner`; `test_operator_cannot_terminate_runner`; `test_unsupported_http_methods_are_not_dispatched`; Proxy `tests/test_local_auth_proxy_project_routes.py::test_forwards_cloud_runner_create_idempotency_key` | No verified Member-denial test for status/list/detail; no cross-tenant runner substitution test; the three Gateway proxy tests are not full route coverage. |
| Job list / artifact download | `server.py:456-544, 592-610`; Proxy bounded dashboard reads and binary stream | `tests/test_local_auth_proxy_project_routes.py::test_allows_bounded_dashboard_job_artifact_runner_and_terminal_reads`; `test_dashboard_job_reads_require_authenticated_session`; `test_artifact_download_streams_binary_bytes_and_sha256_headers`; Gateway `tests/test_cloud_gateway_artifact_download.py::test_owner_download_returns_exact_bytes_and_sha256_etag`, `test_unauthenticated_download_is_denied`, `test_viewer_role_cannot_download_artifact`, `test_tampered_artifact_is_not_downloaded` | Existing artifact tests establish authentication/role/integrity, not caller-to-parent-Job tenant ownership before blob open. Add cross-tenant parent-Job denial and assert no bytes are streamed. |
| Job cancel / resume / preview | Dashboard `index.html:2217-2227`; Gateway `server.py:1260-1410, 1629-1646`; Proxy exact mutation routes | Proxy `test_forwards_owner_resume_unknown_job_through_authenticated_proxy`, `test_unknown_job_resume_requires_session_csrf_and_exact_route`, `test_forwards_owner_job_cancellation_through_authenticated_proxy`, `test_job_cancellation_requires_session_csrf_and_exact_empty_request` | Add foreign-tenant Job and preview/runtime substitution tests; prove parent authorization before state mutation or preview termination. |
| Infrastructure create / lifecycle / delete and gates | Dashboard `index.html:2572-2626`; Gateway `server.py:1213-1260, 1648-1672`; Proxy infrastructure mutation routes | Gateway `tests/test_cloud_gateway_infrastructure_api.py::test_owner_can_create_list_start_stop_and_delete_fake_resource`, `test_operator_cannot_delete_resource`, `test_gate_changes_are_owner_only_and_csrf_protected`, `test_unauthenticated_inventory_is_rejected`; Proxy `tests/test_local_auth_proxy_project_routes.py::test_forwards_fake_infrastructure_create_lifecycle_and_delete`, `test_infrastructure_mutations_require_session_csrf_and_exact_routes` | Role, gate and CSRF coverage exists; no complete tenant/resource-owner substitution matrix. |
| Terminal Studio preview / authorize / confirm / revoke / job actions | Dashboard `index.html:1977-1998`; Gateway Terminal routes; Proxy Terminal mutation dispatch | Proxy `tests/test_local_auth_proxy_project_routes.py::test_forwards_csrf_protected_terminal_studio_actions`, `test_terminal_studio_mutations_require_session_csrf_and_exact_routes`; Gateway infrastructure suite includes `test_terminal_catalog_and_preview_are_authenticated_and_inert`, `test_terminal_preview_rejects_arbitrary_command_fields_and_unknown_templates`, `test_owner_review_is_explicit_audited_and_never_enables_execution` | Add cross-tenant project/workspace/grant/job substitution tests and prove no execution side effect. Runtime execution remains separately gated and is not authorized by this inventory. |
| Project Import / authenticated catalog and immutable commit verification | Dashboard `index.html:1490-1507`; Proxy allowlist → Gateway repository/local-project routes | Existing Dashboard contract anchors in `tests/test_dashboard_contract.py` and Project Import-specific contracts referenced in §10 | Resolve each individual control to exact handler/test function and add installation-owner/tenant negative cases; public catalog reads must not be conflated with private GitHub App authority. |
| Local Runner controls | Dashboard `index.html:2145-2167`; Proxy runner mutation routes → Gateway Runner registry | Proxy `tests/test_local_auth_proxy_project_routes.py::test_forwards_only_csrf_protected_local_runner_drain_and_enable`, `test_local_runner_controls_require_session_csrf_and_empty_payload` | Verify worker-to-parent ownership, capability and lease predicates for every action; keep enrollment and execution disabled absent explicit acceptance. |

### 14.1 Test evidence classification

- The function crosswalk above is static source evidence only. It does not establish runtime collection, OS matrix inclusion, skip status or success.
- The latest PR #282 exact-head workflow set is tracked separately in #231. Optional self-hosted Windows Runner acceptance is SKIPPED and is not owner-host acceptance.
- Existing role tests (Owner/Operator/Viewer) do not substitute for tenant-boundary tests. Every parent/child read, stream, mutation and deletion must check canonical tenant/resource ownership before accessing the child.
- The next WP00-A increment must collect exact runtime node IDs, fixture dependencies, skip markers and job/OS outcomes for each mapped test function, then link the result to the workflow artifact digest.
- Keep #231 IN_PROGRESS until the per-route/method authorization matrix, module-to-test-function disposition, runtime collection evidence, dynamic call/workflow graph, PR reconciliation and stale-document audit are all complete.
