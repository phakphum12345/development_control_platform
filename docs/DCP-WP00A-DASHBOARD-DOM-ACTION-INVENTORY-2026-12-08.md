# WP00-A — Dashboard View and DOM Action Inventory

**Status:** Current-main static DOM/action inventory; runtime/browser acceptance is still OPEN.  
**Baseline:** main@b908f35daec496a6ed40d80fffcce1a35bbcee17.

Source blobs:
- dashboard/index.html — b4d7ba4befe092d663b64aa1fe93ef3d5cdca0a3 (2,687 lines)
- dashboard/work-playlist.js — 8a40cf2cc53866c58b5a07cd58780f96120100b4 (469 lines)
- dashboard/recon-back-box/index.html — 475ca984e7bcc97b89af889159410e5e5c51e4af (51 lines)
- dashboard/sw.js — 025d5c6e6c7ac4f7df3c81eabbe3bdade3ab75b6 (30 lines)

Static scan counts (registration expressions, not unique user journeys):
- Main Dashboard: 24 view sections; 49 onclick assignments, 92 addEventListener calls, 3 onchange assignments and 1 inline onclick attribute.
- Work Playlist module: 10 addEventListener calls, 5 fetch calls and 2 localStorage accesses.
- Recon Back Box page: 15 onclick assignments, 2 fetch calls.
- Service worker: 3 event listeners and 3 fetch call sites.
- Main index contains 53 API-path literals/prefixes and 16 fetch call sites; dynamic path builders mean these counts are not endpoint counts.

## 1. Main Dashboard view register

| View ID | Navigation label | Main action surface | API / side-effect boundary | Classification |
|---|---|---|---|---|
| home | Overview | Summary and navigation | No direct write | Read-only shell. |
| account | Password Login | Login, session refresh, logout, password reset entry | /api/auth/session, /api/auth/login, /api/auth/logout | Server-authenticated session; CSRF token required for mutation. |
| project-import | Project Import | Session, GitHub repository/ref/commit inspection, local root/project selection | /api/auth/session, /api/github/repositories, refs/commits/projects, /api/local-projects/roots, /api/local-projects | Read/inspect flow; project enrollment boundary requires explicit server validation. |
| terminal-studio | Terminal Studio | Load templates/projects/runners/jobs; preview; authorize; confirm; revoke; cancel; review/import template | /api/local-projects, /api/runners, /api/jobs, /api/terminal/templates, /api/terminal/commands/preview, /api/terminal/authorize, /api/terminal/jobs, /api/terminal/grants/*/revoke, /api/terminal/templates/*/review, /api/terminal/templates/import | Mutating routes are server-gated by Owner, same-origin, CSRF and grant confirmation; templates remain inert. Terminal execution remains disabled until OS isolation acceptance. |
| code-navigator | Code Navigator | Search/filter source map; trace UI/calls; show UI; compare | /api/recon/* read-only evidence routes | Read-only; route inventory is not authorization proof. |
| cloud-runners | Cloud Runner Control | Session/status; list; create; terminate; view runner/job/artifact/preview | /api/auth/session, /api/cloud-runners/status, /api/cloud-runners, /api/cloud-runners/{id}, /api/runners, /api/jobs, /api/artifacts/{id}/download, /api/jobs/{id}/previews | Owner/CSRF/provisioning/budget gates; cloud creation and termination are sensitive; tenant resource ownership remains a GAP. |
| infrastructure | Infrastructure Manager | Load status/catalog/gates; create/start/stop/restart/delete | /api/infrastructure/gates, /api/infrastructure, /api/infrastructure/{id}/{action} | Owner/Operator and CSRF; global resource IDs; tenant ownership UNKNOWN; provisioning remains OFF absent approval. |
| dev-tools | Emulators & VS Code | Launch/download local tooling and navigation | No direct DCP write API identified in static scan | Local client tooling; target-host evidence required. |
| ui-routes | UI Route Manager | Add/edit/delete route nodes; drag/drop edges; reset/export | Browser-local route registry and localStorage | Local metadata only; not an authoritative route registry or backend permission map. |
| ui-simulator | UI Simulator | Open registered route preview; run/reset/download simulation HTML | Browser-local simulation | No repository/backend write; generated preview is not production behavior. |
| route-colors | Route Color Manager | Save/reset/export color tokens | Browser localStorage | Presentation-only; colors are not CI/acceptance evidence. |
| github-api | Research OS API Integration | Health; Google OAuth start/handoff; load dashboard; sign out | Research OS /health, /v1/auth/google/start, /v1/auth/google/handoff, /v1/github/dashboard, /v1/auth/signout | Separate service boundary; tab-memory session; read-only GitHub dashboard; not DCP Gateway identity. |
| repo-selector | Account & Repo | Load public account/repositories; apply/clear selection | Public GitHub API | Public metadata only; no private repo access or permission proof. |
| repo | Repository Explorer | Load/clear public repo, branches and open PRs | Public GitHub API | Read-only; no permission check. |
| pr | Pull Request Review | Load PR/files/reviews/check runs; inspect exact head; lifecycle evidence | Public GitHub API PR, files, reviews and commit check-runs endpoints | Read-only; checks are bound to head SHA; missing/unavailable checks remain UNKNOWN. |
| user | User Explorer | Load/clear public profile | Public GitHub API | Public profile only; not membership or role evidence. |
| workspace | GitHub Workspace | Select public account/repository/branch | Public GitHub API | Metadata-only selection; effective permission remains UNKNOWN. |
| evidence | SHA & Evidence Validator | Validate/copy/clear structured evidence | Browser-local | Structural validation only; external result is not independently verified. |
| gates | Quality Gate Planner | Evaluate/reset/export selected gate checklist | Browser-local | Local checklist; does not query authoritative CI or promote readiness. |
| checkpoint | Checkpoint Builder | Build/copy/download Markdown checkpoint | Browser-local | Handoff artifact only; does not write repository. |
| document-generator | Document Generator | Generate/copy/download document; create write proposal; approve | Local generation + /api/document-workflow/* | Actual file write is server-side grant/proposal/approval flow; target SHA and owner/CSRF checks required. |
| audit | Audit & Safety | Evaluate/reset/export local checklist | Browser-local | Explicitly non-authoritative checklist; not a persistent tamper-evident audit log. |
| work-playlist | Work Playlist | Refresh queue; select/review issue; play/pause/resume/stop; next eligible; reset review | Public GitHub API; GET /api/auth/session; GET/POST /api/automation/tasks and /api/automation/tasks/plan | Play means verified dry-run planning only; no code execution, write, merge or deployment. Checkpoint state partly browser-local. |
| contact | Contact | Contact/help navigation | No direct API | Informational. |

The main navigation includes 24 view sections. The separate Contact tab is included in this register. The static scan finds additional tab-like data attributes in embedded code and selectors; those are not additional view sections.

## 2. Dynamic DOM and delegated actions

| Dynamic selector / event | Runtime binding | Action | Boundary |
|---|---|---|---|
| data-wp-select / data-wp-review | Work Playlist render() | Select issue; toggle local reviewed marker | Browser-local state; does not approve or change GitHub issue. |
| data-route-edit / data-route-delete | UI Route Manager render | Edit/remove local route metadata | localStorage only. |
| data-route-node / dragstart/dragover/drop | UI Route Manager render | Build local route edges | localStorage only; no backend route mutation. |
| data-edge-delete | UI Route Manager render | Remove local edge | localStorage only. |
| data-route-color | Route Color Manager render | Update presentation tokens | localStorage only. |
| data-terminal-parameter | Terminal Studio builder render | Collect typed parameters; invalidate preview on input | Local form state; server preview/authorization remains authoritative. |
| data-copy-command | Dev Tools | Copy approved local command text | Clipboard only; not execution. |
| data-g | Quality Gate Planner | Select local gate status | Local checklist; not authoritative CI. |
| data-status | Shared status chips | Render status semantics | Presentation only; not evidence. |
| data-code-nav-route | Code Navigator render | Select source-map route | Read-only UI navigation. |

Dynamic handlers are attached after innerHTML/render operations in several views. Static DOM counts therefore do not equal unique actions, and a one-line handler may register multiple callbacks. Browser-level coverage must exercise the generated nodes after each render and verify disabled/error states.

## 3. API/action flow crosswalk

| UI flow | Browser action → API | Server handler / authority | Current gap |
|---|---|---|---|
| Project Import | Select/inspect → GET session, GitHub repository refs/commit/project, local roots/projects | Gateway signed Proxy identity; Owner for local project registry | Need exact dynamic action → method tests and tenant owner semantics for project records. |
| Document Generator | Grant scope → POST document grants; propose → POST proposal; approve → POST approval | Gateway Owner + same-origin + CSRF; DocumentWorkflowStore actor/event and path scope | Project ID is not canonical tenant owner; cross-tenant project isolation remains open. |
| Terminal Studio | Preview → POST command preview; authorize → POST terminal authorize; confirm → POST terminal jobs; revoke → POST grant revoke | Gateway Owner/Operator as route-specific; Owner + CSRF for grant/job mutations; grant subject/session/project/workspace/worker binding | Terminal remains non-production until OS isolation and host acceptance; no UI action can override gate. |
| Cloud Runner Control | Create/terminate → POST/DELETE cloud-runners | Gateway Proxy Owner + CSRF + provisioning/cloud/budget/circuit gates | Cloud resource tenant owner UNKNOWN; live provisioning not authorized. |
| Infrastructure Manager | Create/action/delete → POST/DELETE infrastructure | Gateway Proxy Owner/Operator for actions, Owner for delete; CSRF and gates | Global resource ID and missing tenant owner; #233/#234/#235. |
| Work Playlist | Play → session check → server queue verification → POST planning | Gateway Proxy Owner + same-origin/CSRF; dry-run queue and source SHA | Must remain planning-only; no worker execution or autonomous mutation. |
| PR Review | Inspect → public PR/files/reviews/check-runs for p.head.sha | Public GitHub API | Read-only public metadata; not authenticated reviewer approval or branch-protection state. |
| Research OS API | OAuth start/handoff → load dashboard → sign out | Separate Research OS API; one-time handoff and tab-memory token | Not a DCP Gateway tenant/session; verify independent service contract. |

## 4. Separate Recon Back Box page and service worker

- dashboard/recon-back-box/index.html is a separate page, not one of the 24 main Dashboard views. It has 15 onclick assignments and two fetch call sites.
- It allowlists GET routes under /api/recon for repository metadata, workflow runs, PR metadata and artifact metadata. Config loads are GET-only; editor changes and exports are browser-local. It labels skipped checks as not PASS and unknown as UNKNOWN.
- dashboard/sw.js has install/activate/fetch handlers. API requests are fetched with cache no-store; static Dashboard assets may be served from cache. Service worker caching must never turn API responses or auth/session state into persistent cache entries.

## 5. Security and acceptance gaps

1. Build a complete generated-action inventory from DOM IDs and selectors to handler functions, API method/path, Gateway handler, auth class, owner predicate, store, audit event and test ID. The current 24-view map is not complete per-action evidence.
2. Add browser tests for each dynamically generated handler after render/re-render, including missing data, unauthorized role, CSRF/origin failure, stale session, disabled controls and API unavailable states.
3. Link each mutating UI action to the server's transaction boundary and assert no side effect on denial. UI disabled state is not authorization.
4. Verify document/project, job, artifact, infrastructure and cloud-runner tenant ownership; global resource IDs remain a cross-tenant risk (#233–#235).
5. Verify Work Playlist play/pause/resume/stop semantics remain read-only planning and never execute code or mutate GitHub.
6. Verify PWA service-worker cache rules for auth/session/API responses and logout.
7. Capture browser accessibility, responsive and visual-regression evidence under #252. Static source review cannot prove keyboard/screen-reader behavior or actual browser layout.

## 6. Evidence boundary

This document is a static source inventory at main SHA b908f35daec496a6ed40d80fffcce1a35bbcee17. It does not claim browser execution, full DOM coverage, authenticated permission checks, tenant isolation, production readiness, Runner enrollment, cloud provisioning, Terminal enablement or deployment. Unknown remains non-PASS. WP00-A #231 remains IN_PROGRESS.
