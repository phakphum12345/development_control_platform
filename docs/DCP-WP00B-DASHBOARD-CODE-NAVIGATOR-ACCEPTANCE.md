# WP-00B — Dashboard Code Navigator Acceptance

**Repository:** `phakphum12345/development_control_platform`  
**Current source baseline:** `main@875b7fd575b60cbfb3fea6d21343915ebf2a2633`  
**Candidate:** integration PR for WP-00B/WP-00C/WP-01/WP-02  
**Status:** mapping registry and declared-reference contract implemented; broader Dashboard event/service trace remains a separate acceptance boundary.

## Implemented mapping coverage

- Dashboard navigation contains 23 distinct `data-tab` values.
- `CODE_NAV_MAPPINGS` contains all 23 views; no navigation tab is unmapped.
- The missing `project-import` and `document-generator` entries are now explicit.
- Project Import mapping: 18/18 declared DOM IDs exist.
- Document Generator mapping: 25/25 declared DOM IDs exist.
- Mapping registry declares 57 test references across 14 test files.
- Source contract audit found no unresolved declared test file/function/class references.
- Initial navigation count is 23 and is asserted by the Dashboard contract test.

## Evidence boundary

These figures establish source registry and reference integrity. They do not prove that every referenced test ran, that every Dashboard event/service edge is fully traced, or that Project Import/Document Generator execute privileged operations. Project Import remains read-only; Document Generator writes remain gated by Owner scope grant, exact proposal approval and server read-back.

## Regression coverage

- Exact equality between actual navigation tabs and Code Navigator mappings.
- DOM ID existence for the newly mapped views.
- Declared test file/function/class reference resolution.
- Initial navigation count.
- Existing Dashboard and authorization contract tests remain part of full Validate discovery.

## Remaining acceptance

- Complete the Dashboard event-to-handler-to-service-to-API trace for all views.
- Keep import read-only and document writes Owner-approved.
- Inspect exact-head Validate, browser and packaging workflow results for the final integration commit.
- Do not treat source mapping coverage as product-wide Dashboard acceptance.


## Work Playlist view update — current-main integration

- The Dashboard now includes the `work-playlist` view as the 24th navigation view.
- The view is a read-only planner over public GitHub Issues/PRs with browser-local checkpoint state; it does not execute tasks or write to GitHub.
- Relevant source: `dashboard/index.html`, `dashboard/work-playlist.js`.
- Relevant tests: `tests/work_playlist.test.cjs`, `tests/test_dashboard_contract.py`.
- This view-level mapping does not establish full event → handler → service → API → authorization → evidence coverage; that remains in WP00-A #231.
