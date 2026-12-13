# WP00-A — Dashboard DOM and API action census (main@8800e90, 2026-12-08)

**Issue:** #231 (related: #242)  
**Baseline:** `main@8800e90e941ef8179cb94274bb2b5fc2a5da0856`  
**Status:** PARTIAL static census; not full dynamic action or browser acceptance.

## 1. Exact source blobs and static counts

| File | Blob SHA | Lines | Static facts |
|---|---|---:|---|
| `dashboard/index.html` | `b4d7ba4befe092d663b64aa1fe93ef3d5cdca0a3` | 2,687 | 24 unique data-tab views; 358 unique DOM IDs; no duplicate IDs in this scan |
| `dashboard/work-playlist.js` | `8a40cf2cc53866c58b5a07cd58780f96120100b4` | 469 | 10 addEventListener registrations; task planning UI |
| `dashboard/recon-back-box/index.html` | `475ca984e7bcc97b89af889159410e5e5c51e4af` | 51 | 15 inline click attributes; 44 unique IDs; 8 data-tab values |
| `dashboard/sw.js` | `025d5c6e6c7ac4f7df3c81eabbe3bdade3ab75b6` | 30 | 3 service-worker lifecycle/fetch listeners |

Dashboard main-page census (source scan of index.html):
- 92 `addEventListener` registrations: click 60, change 14, input 7, submit 2, keydown 2, reset 1, dragstart 1, dragover 1, drop 1, message 1, plus appinstalled 1 and beforeinstallprompt 1.
- 53 inline event attributes: 50 click + 3 change.
- 52 property event-handler assignments: 49 onclick + 3 onchange.
- 105 data-* attribute occurrences (not unique action IDs).
- 147 function declarations.
- 358 DOM IDs, all unique in the static scan.
- 24 unique data-tab view IDs.

These are parser/regex census values, not unique user journeys, not proof that handlers are reachable, and not proof that all generated controls have correct authorization.

## 2. View register

The 24 data-tab views found in the current Dashboard are:
`home`, `account`, `project-import`, `terminal-studio`, `code-navigator`, `cloud-runners`, `infrastructure`, `dev-tools`, `ui-routes`, `ui-simulator`, `route-colors`, `github-api`, `repo-selector`, `repo`, `pr`, `user`, `workspace`, `evidence`, `gates`, `checkpoint`, `document-generator`, `audit`, `work-playlist`, `contact`.

## 3. API literal and surface inventory

Static API string literals found in `dashboard/index.html` (53 occurrences; duplicates and dynamic suffixes retained in the scan):
- Authentication: `/api/auth/session`, `/api/auth/login`, `/api/auth/logout`.
- Local project/import: `/api/local-projects`, `/api/local-projects/roots`.
- Document workflow: `/api/document-workflow/grants`, `/api/document-workflow/target`, `/api/document-workflow/proposals` and proposal ID suffixes.
- GitHub: `/api/github/repositories`, repository refs/commit/project suffixes.
- Runner/Jobs: `/api/runners`, `/api/runners/{id}`, `/api/jobs`, `/api/jobs?limit=25`, `/api/jobs?limit=50`, job ID suffixes, `/api/artifacts/{id}`.
- Terminal Studio: `/api/terminal/templates`, `/api/terminal/commands/preview`, `/api/terminal/authorize`, `/api/terminal/jobs`, `/api/terminal/grants/{id}`, `/api/terminal/templates/{id}`, `/api/terminal/templates/import`.
- Cloud/Infrastructure: `/api/cloud-runners/status`, `/api/cloud-runners`, `/api/cloud-runners/{id}`, infrastructure/gate paths.

Additional surfaces:
- `dashboard/work-playlist.js` contains `/api/automation/tasks`, `/api/auth/session` and `/api/automation/tasks/plan`.
- `dashboard/recon-back-box/index.html` contains `/api/recon` and `/api/recon/config/`.
- Some UI functions build URL suffixes dynamically; a literal-string scan does not enumerate every runtime URL.

## 4. First-pass view → capability → API → server boundary map

| View / surface | Main actions or capability | API / server boundary | Known test anchors |
|---|---|---|---|
| Account | session check, login, logout | Local Auth Proxy `/api/auth/*` → Gateway session identity | `tests/test_local_auth_proxy.py`, `tests/test_dashboard_contract.py` |
| Project Import | local project list/roots, GitHub repository/ref/commit/project inspection, local snapshot selection | `/api/local-projects*`, `/api/github/repositories*` | `tests/test_cloud_gateway_local_projects.py`, `tests/test_dashboard_contract.py` |
| Terminal Studio | catalog, typed preview, grant, job, revoke, import/review, logs/status | `/api/terminal/*`, `/api/jobs/{id}*` | `tests/test_cloud_gateway_terminal_templates.py`, `tests/test_terminal_grants.py`, `tests/test_cloud_gateway_local_projects.py` |
| Cloud Runners | status/list/detail/create/terminate | `/api/cloud-runners*` | `tests/test_cloud_gateway_runtime.py`, `tests/test_cloud_runner_dashboard_contract.py` |
| Infrastructure | catalog/list/detail/events, gates, create/start/stop/restart/delete | `/api/infrastructure*`, `/api/infrastructure/gates*` | `tests/test_cloud_gateway_infrastructure_api.py`, `tests/test_dashboard_contract.py` |
| Dev Tools / Workspace | job create/list/detail/logs/events/artifacts/previews; Runner list/control | `/api/jobs*`, `/api/artifacts*`, `/api/runners*` | `tests/test_cloud_gateway_job_control.py`, `tests/test_cloud_gateway_artifact_download.py`, `tests/test_local_auth_proxy_project_routes.py` |
| Work Playlist | load tasks and submit a verified planning queue | `/api/automation/tasks`, `/api/automation/tasks/plan` | `tests/test_cloud_gateway.py`; static script has 10 event listeners |
| Recon Back Box | read recon resources/config | `/api/recon/*` | `tests/test_cloud_gateway_preflight.py`, `tests/test_live_gateway_preflight.py` |
| UI Routes / Simulator / Route Colors | route registry editing, simulation, color manager | mostly local UI state and local persistence; do not infer backend execution | `tests/test_dashboard_contract.py` |
| Code Navigator | view/source/call trace, route-aware mapping, checks/checkpoint actions | internal UI helper actions; API reachability must be traced per control | `tests/test_dashboard_contract.py` |
| Document Generator | document draft, format export, owner-approved local write lifecycle | `/api/document-workflow/*` | `tests/test_dashboard_document_lifecycle_contract.py`, `tests/test_document_workflow_gateway.py` |
| Contact | mailto preparation | no backend send API | `tests/test_dashboard_contract.py` |

This table groups capabilities; it is not yet a complete DOM-element ID → handler → state mutation → API call → Proxy route → Gateway route → authorization predicate → store → audit → test mapping.

## 5. Static test references

| Test file | Test methods | Blob SHA |
|---|---:|---|
| `tests/test_dashboard_contract.py` | 33 | `e3250e75b7b298e7cbf87a0189e097cd20917fd8` |
| `tests/test_cloud_runner_dashboard_contract.py` | 3 | `b15408b407334a0070ae9f6423ed56cbd9b91960` |
| `tests/test_dashboard_document_lifecycle_contract.py` | 6 | `f781f7b71e9d48cfc07de1ef6f56efbd9e95f328` |
| `tests/test_dashboard_launcher_contract.py` | 6 | `7dbaabb64b1dcdd0b9da554ea5852cdaec5f2e75` |
| `tests/test_local_auth_proxy_project_routes.py` | 21 | `2d1c1c2de3318e755c1a399e5f707e152cd4107b` |

**Static total:** 69 test methods across these five files. This excludes many service-specific tests and does not prove runtime browser execution, action reachability, accessibility, visual regression, or per-view backend authorization.

## 6. Known gaps and next evidence slices

1. Generate an exhaustive static action register with a stable action ID, source line, containing view, DOM selector/ID, event type, handler symbol, state mutation, API method/path, and error/empty/loading state.
2. Resolve dynamic/generated controls from template strings, `innerHTML`, delegated event listeners and data-* attributes; distinguish repeated template instances from distinct actions.
3. For each action that calls an API, trace Proxy allowlist and CSRF behavior, Gateway role/tenant/resource predicate, store method, audit event and positive/negative tests.
4. Add browser-driven tests for the highest-risk journeys: login/session, Project Import, job create/cancel/resume, artifact download, Terminal inert preview/grant/revoke, infrastructure gates, cloud-runner gates and document workflow.
5. Keep UI-only simulations separate from real API mutations; never label a local simulation as backend execution.
6. Check accessibility (keyboard/focus/labels/contrast), responsive breakpoints and visual baselines under #252; do not infer acceptance from static markup tests.
7. Re-run the static census and browser suites on the exact PR head before claiming acceptance.

## 7. Safety boundaries

- This was a read-only source inspection; no Dashboard or backend route was invoked.
- The browser's possession of a DOM control does not confer backend permission.
- Owner/Operator role checks are not tenant/resource ownership predicates.
- Terminal execution remains disabled pending #240 acceptance; preview/import/review remain inert by design.
- Cloud provisioning remains disabled absent explicit approval and all provider/budget gates.


## 5. Dynamic and generated control register — source-level addendum

**Exact source baseline:** `main@8800e90e941ef8179cb94274bb2b5fc2a5da0856`. This section records controls created or rebound by JavaScript at runtime. It is not a browser execution result.

| Surface | Source anchors | Generated controls / event behavior | API or effect boundary | Acceptance gap |
|---|---:|---|---|---|
| UI Route Manager | `dashboard/index.html` 883–911 | Rebuilds route-target options, route edit/delete buttons, drag/drop route nodes, keyboard connection, edge-delete buttons | Local route registry and browser storage; simulated route preview only | No evidence that registry metadata is server-authoritative; dynamic controls need keyboard/browser tests |
| Route Color Manager | same file 992–994 | Generates color inputs and attaches input handlers; save/reset/export handlers | Browser localStorage and Blob download; no Gateway mutation | Accessibility, persistence failure and visual regression paths need browser evidence |
| Code Navigator | same file 1188–1198 | Generates route buttons and mapping/inspector content; handlers for trace UI/calls, show UI, compare, DOM checks and checkpoint download | Local DOM inspection and Markdown download; CI/deployment status explicitly UNKNOWN in panel | Static mappings are not a runtime call graph; each generated control and claim needs test/evidence mapping |
| Terminal Studio | same file 1662–1689 and 1978–1999 | Builds typed parameter fields from selected template and binds preview, grant, run, revoke, history, refresh, cancel, import and review actions | `/api/terminal/*`, `/api/jobs/*`; Owner approval/grant and disabled-template safety gates | Must map each template/action to server-side grant, actor, audit, OS-isolation and negative tests; no execution readiness implied |
| Runner and job lists | same file 2148, 2168, 2225–2228, 2456–2483 | Generates stop/local-runner action, preview/stop/resume/cancel, OS selectors and runner create/list controls | `/api/runners*`, `/api/jobs*`, `/api/local-projects*` | Exact action→route→capability→tenant owner→store→audit/test map remains incomplete |
| Infrastructure inventory | same file 2577, 2622–2627 | Generates per-resource action buttons and gate toggles | `/api/infrastructure*`, `/api/infrastructure/gates*` | Global-vs-tenant resource visibility, provisioning gates and no-side-effect denial paths need complete trace |
| Work Playlist | `dashboard/work-playlist.js` lines 264–287, 375–459 | Renders dynamic issue rows; binds select/review buttons; binds refresh, Play, pause, resume, stop, next and reset-review | `/api/automation/tasks`, `/api/automation/tasks/plan`, `/api/auth/session`; server re-verifies readiness and persists a dry-run plan only | Browser journey, server readiness freshness, stale revision, repeated Play and recovery acceptance remain |
| Recon Back Box | `dashboard/recon-back-box/index.html` lines 30, 38–43 | Creates config cards/textareas dynamically and fetches named config records | `/api/recon/*`, `/api/recon/config/{name}` | Config editor write/save semantics and authorization/side-effect boundary require explicit verification |
| Navigation search/grouping | `dashboard/index.html` lines 2635–2678 | Builds grouped nav labels, search filtering, quick-tab controls, reset and keyboard navigation | Local UI state only | Keyboard focus, hidden-state discoverability and mobile/responsive behavior require browser/accessibility tests |

### Important source-to-evidence distinctions

- The static census records 24 data-tab views, 358 unique DOM IDs and event registration counts. Those counts do not enumerate every runtime-created element instance.
- Several generated lists rebind listeners after every render; test coverage must exercise the generated control after the data is loaded, not only assert the static HTML ID exists.
- The Work Playlist is a durable planning/readiness flow, not permission to execute code, merge PRs or change repository files.
- Terminal Studio imports and previews remain inert unless separate policy gates are satisfied; this inventory does not enable them.
- Recon and Dashboard local registries/config editors must not be described as server-side authorization or persistence without route/store evidence.
- Browser-driven evidence is still required for each critical generated-control journey. Mark unexecuted paths UNKNOWN, not PASS.
