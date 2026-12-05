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
