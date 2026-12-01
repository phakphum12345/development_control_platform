# DCP Live Repository Audit — 2026-12-01

Repository: phakphum12345/development_control_platform  
Branch: main  
Exact source baseline: 249560f1b8a63c1c7f50609149898453afe43eb5  
Protocol: DCP-CEEP v1.0  
Audit type: Read-only source/tree/workflow/PR/issue reconciliation with focused PR implementation work. Not a penetration test, production acceptance or proof of all runtime behavior.

## 1. Executive status

The repository is active and has substantial working subsystems, but it is not complete. The most important open blockers are:
- WP-06: handle-relative Windows implementation is merged, but exact target-host evidence does not match the final merged/current-main SHA; the adversarial matrix is being extended in PR #210.
- WP-PSEC: hosted Windows API probe reports BLOCKED; target-host acceptance remains open.
- UB-02: schema, identity resolver and policy primitives exist on separate PR branches, but Gateway routes and resource stores are not tenant-scoped.
- RCEP: protocol and first UI slices exist, but no complete end-to-end authenticated connection/authority acceptance.
- ARPS: design and validation primitives exist in PRs, but they are not merged or integrated into the complete AI workflow.

## 2. Repository snapshot

| Measure | Current value |
|---|---:|
| Main SHA | 249560f1b8a63c1c7f50609149898453afe43eb5 |
| Files (tree blobs) | 372 |
| Documentation files | 92 |
| Test files | 121 |
| Tool files | 105 |
| GitHub workflows | 9 |
| Open PRs | 26 |
| Open issues | 3 |

The tree counts are path inventory only. They do not establish implementation completeness or test coverage.

## 3. Open issue register

| Issue | Severity / area | Current finding | Required closure evidence |
|---|---|---|---|
| #165 | WP-06 / Windows NTFS race safety | PR #179 merged handle-relative operations. Existing host evidence records SHA 309bf501eabca4a381e83da7e8dfb82a2255e47a, while PR #179 final head was 514dbf88c90beaa366d2e93bfb4d23e23d322a64 and current main is 249560f. PR #210 adds race cases. | Exact current-code target-host run, PowerShell 5.1 bootstrap, expanded read/write/rename/delete/parent-handle races, outside canary unchanged. |
| #166 | WP-PSEC / Windows process isolation | PR #173 standard CI passes, but hosted API probe is informational and reports BLOCKED: processmodel.dll unavailable; filesystem deny/enumerate and network ingress policy missing. | Supported Windows host with all required PSEC features, complete evidence artifact, workspace/scratch/network/process-tree isolation PASS. |
| #174 | UB-02 / multi-account | #192, #202, #195 are foundational branches; #203 is Draft and based on superseded #201. No Gateway/resource-store tenant scoping exists. | Fresh membership checks and cross-tenant negative tests at every route and storage query; legacy unassigned data remains inaccessible until audited assignment. |

## 4. PR dependency and disposition register

The following is the current open-PR snapshot. Exact head SHA and check state must be refreshed before any merge.

| PR | Workstream | State / disposition |
|---|---|---|
| #173 | PSEC trusted runtime | Draft/HOLD; hosted API probe BLOCKED; target-host acceptance required. |
| #209 | ARPS-4 bounded experiments | Ready for Review; exact-head CI PASS. |
| #196 | WSP-01B OIDC sessions | Ready for Review; CI re-running after issuer/subject boundary hardening. |
| #202 | WSP-01C identity resolver | Ready for Review; stacked on #192; CI re-running after subject limit hardening. |
| #192 | WSP-01C identity schema | Ready for Review; CI re-running after subject limit hardening. |
| #210 | WP-06 adversarial race tests | Draft; native Windows job PASS on current head; full Validate job pending at snapshot. |
| #172 | WP-06 integration | Draft/HOLD; 17 ahead / 10 behind current main; mergeable state dirty. Audit unique changes and port only what remains needed. |
| #208 | ARPS-3 strategy evaluation | Ready for Review; exact-head CI PASS. |
| #203 | WSP-01C DB-backed tenant authorization | Draft; based on closed/superseded #201; must be rebuilt after #192/#202/#195. |
| #207 | ARPS-2 diagnosis and strategies | Ready for Review; exact-head CI PASS. |
| #206 | ARPS-1 Task Contract | Ready for Review; exact-head CI PASS. |
| #205 | ARPS design/source mapping | Ready for Review; exact-head CI PASS. |
| #204 | RCEP-2 authenticated host preflight | Draft; exact-head CI PASS; host acceptance remains separate. |
| #200 | Master product specification | Ready for Review; exact-head CI PASS. |
| #186 | Tenant authority / issuer context docs | Open; refresh source baseline and dependency review. |
| #183 | Identity and Workspace contracts | Open; refresh source baseline and dependency review. |
| #188 | Issuer-bound trusted identity assertions | Open; refresh source baseline and dependency review. |
| #195 | Tenant authorization policy primitives | Ready for Review; exact-head CI PASS. |
| #187 | Verified SQLite backup/restore rehearsal | Open; refresh dependency and host acceptance. |
| #180 | Application Control design | Open; design slice only. |
| #181 | Application Control typed contracts | Open; contract slice only. |
| #185 | Read-only persistence inventory | Open; source diagnostic only. |
| #184 | Gateway stores / tenancy migration gates | Open; design inventory only. |
| #190 | Identity persistence / safe migration gates | Open; design inventory only. |
| #199 | RCEP-1 Runner status/mode UI | Ready for Review; exact-head CI PASS. |
| #198 | RCEP-0 source mapping | Ready for Review; exact-head CI PASS. |

Superseded PRs closed during this reconciliation: #182 (superseded product-spec draft), #193 (superseded identity resolver), and #201 (superseded by #202). No PR was merged.

## 5. Focused findings

### 5.1 WP-06

Current main contains retained-handle operations using NtCreateFile with a parent RootDirectory, OBJ_DONT_REPARSE, FILE_OPEN_REPARSE_POINT, handle-based ACL inspection, handle-based reads/writes, relative rename and handle disposition/delete. The current test suite already covers replacement between enumeration/open, delete-by-handle against a substitute path and junction rejection.

PR #210 adds:
- read after pathname substitution;
- write after ACL verification and pathname substitution;
- rename after pathname substitution;
- relative create after the parent directory pathname is replaced.

The first PR #210 Windows run found one test-only assertion that attempted to reopen the renamed file through a restrictive test ACL. The test was corrected to verify the object through its retained handle. The corrected exact-head native Windows job passes. Full Validate was still pending at this audit snapshot.

The target-host acceptance document's recorded SHA does not match the final merged PR #179 head. Do not close #165 based on hosted CI alone.

### 5.2 PSEC

The PR #173 API probe workflow exits successfully when the expected result is BLOCKED. Its machine-readable output says BLOCKED; this is correct fail-closed reporting, not a capability PASS. Keep Terminal and production VERIFIED disabled.

### 5.3 Identity and tenancy

A source review found the identity branches allowed a 512-character subject while the OIDC token verifier and OIDC session store limit subjects to 255. The identity migration/resolver and OIDC client/session branches now align to 255 ASCII characters and include boundary tests. Exact-head CI is running for #192, #202 and #196.

The DB-backed tenant helper in #203 still relies on trusted callers to load resource tenant/owner metadata in the same transaction. It is not wired into Gateway routes. It cannot be treated as an authorization boundary until every route and store query uses server-loaded resource metadata and fresh membership state.

### 5.4 RCEP

PR #197 merged the RCEP protocol design. PR #198 maps existing sources; PR #199 adds the Runner-page UI; PR #204 reports authenticated read-only host preflight. Auto-connect does not grant write or execution authority. No complete host-connected lifecycle or approved execution path is established.

### 5.5 ARPS

PRs #205–#209 add the design and deterministic validation building blocks. PR #209 adds bounded budgets, estimates, canonical fingerprints, trusted-history validation and a requirement that retry evidence is linked to both the selected strategy and root-cause hypothesis. It returns no approval or execution authority. Its exact-head Validate and Local-first workflows pass: 1,143 tests, 38 skipped.

ARPS is not yet integrated with the complete AI Analyze → Propose → Apply → Verify workflow. No code execution or file writing is authorized by these primitives.

### 5.6 CI and supply-chain checks

The repository has 9 workflows. The main Validate workflow runs pip-audit against the three declared requirements files; direct requirements are pinned. The inspected workflows do not yet generate an SBOM or provide a license-policy report. Some workflows use older action major tags than the current Validate workflow; action pinning/standardization remains a separate supply-chain hardening task.

## 6. Remediation order

1. Complete exact-head CI and adversarial review for PR #210; then obtain current target-host evidence for #165.
2. Keep #173 blocked until supported Windows PSEC features and target-host acceptance are available.
3. Reconcile and review #192 → #202, independently review #195, then rebuild #203 on current main with only DB-backed service/test changes.
4. Apply tenant authorization to each Gateway route and resource store; add cross-tenant negative tests before any all-account claim.
5. Complete RCEP host connection and authority integration without conflating connect, write and execute grants.
6. Finish ARPS-5 research provenance and ARPS-6 integration after #205–#209 review/merge dependencies are resolved.
7. Update dependency security with SBOM, license policy and workflow action pinning/standardization.
8. Run final exact-main CI, target-host acceptance, security/authority review and post-merge verification.

## 7. Safety and non-claims

- No production database, user data, credentials, GitHub secrets, OIDC registrations, cloud resources, live ACLs or deployments were changed by this audit.
- No Runner/Terminal execution or cloud provisioning was enabled.
- No branch protection was bypassed and no merge was performed.
- Hosted CI PASS does not replace target-host acceptance.
- SKIPPED, BLOCKED and UNKNOWN remain distinct from PASS.
- Current main is not yet an all-account multi-tenant production-ready platform.


## 8. 2026-12-02 exact-head refresh

Main remains `249560f1b8a63c1c7f50609149898453afe43eb5`. The repository currently has 29 open PRs and 3 open issues (#165, #166, #174). No PR was merged in this refresh.

| PR | Exact head | Latest evidence | Disposition |
|---|---|---|---|
| #212 WP-06 launcher reads | `3647a6a47f22f15c22f9dbb4ef7e75dcc720e6dd` | Native WP-06, Windows Auth Proxy/Gateway, dynamic-port, Recovery Ubuntu/Windows and Linux emulator PASS; Validate IN_PROGRESS; Windows runner acceptance SKIPPED. | Draft; no independent approval; target-host acceptance still separate. |
| #213 Local Auth Proxy state | `a17004da4d0ff803e9f1296da453f744a370fe76` | Native WP-06 PASS; Windows Auth Proxy/Gateway IN_PROGRESS; Validate/dynamic-port/Recovery/Linux emulator queued or in progress; Windows runner acceptance SKIPPED. | Draft; exact-head CI not complete. |
| #210 WP-06 race tests | `210a0ce2929f881ac33cc4272d90d539807fd2fa` | Validate, native WP-06, dynamic-port, Windows Auth Proxy/Gateway and Linux emulator PASS; runner acceptance SKIPPED. | Draft; issue #165 remains open pending target-host evidence. |
| #173 PSEC runtime | `d77385f2d9270d3fd81e482122adf745a54d9499` | Standard CI PASS; hosted capability probe's result is BLOCKED. | Draft/HOLD; issue #166 remains open. |
| #172 WP-06 integration | `66c3af1f90d7a91c1307d924766c0a76e3fbc4b2` | Validate, native WP-06, dynamic-port and Linux emulator fail. | HOLD; do not merge or use as base. |

The current PR dependency graph also includes:
- Identity/tenancy: #192 schema → #202 identity resolver → #203 DB authorization; #195 policy primitives and #196 issuer-bound OIDC sessions are separate review slices. The Gateway/resource-store enforcement gap tracked by #174 remains open.
- RCEP: #197 protocol merged; #199 is the UI base for #204 authenticated host preflight. #198 is the source map.
- ARPS: #206 Task Contract → #207 diagnosis/strategies → #208 evaluation → #209 bounded experiments; #205 is the design/source map.
- Application Control: #180 design and #181 typed contracts; no end-to-end runtime implementation is claimed.

The ruleset remains active and requires seven status checks, one approval, approval of the last push and resolved review threads. The reviewed PR sample has no independent approvals recorded. Therefore no PR is merge-ready solely because its CI is green.

No target-host acceptance, production deployment, secrets change, live ACL mutation, cloud provisioning or Runner/Terminal execution enablement occurred. A successful hosted workflow that reports capability state BLOCKED remains BLOCKED, and SKIPPED runner acceptance remains non-PASS.

- Merge-order conflict note: PR #188 (issuer/audience-bound trusted assertion) and PR #213 both modify `tools/local_auth_proxy.py`. Review/merge #188 first, then reconcile/rebase #213 against the resulting main and rerun exact-head CI. Do not merge #213 from its current main-based snapshot after #188 changes land.
