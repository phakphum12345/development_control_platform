# Development Control Platform (DCP)
## Master Product Specification — Complete Product Scope

**Repository:** `phakphum12345/development_control_platform`  
**Specification baseline:** `main@911ce6147e7c08a6e782bbb85ee8a90e91a99051`  
**Specification branch:** `docs/dcp-master-product-spec-20261130`  
**Status:** PRODUCT SCOPE / ENGINEERING REQUIREMENTS — not an implementation or release-completion claim.  
**Operating protocol:** DCP-CEEP v2.0 (active from 2026-12-19); v1.0 is superseded historical guidance.

---

## 0. Product definition

DCP is a unified software development, application control and deployment platform. It must let authorized users create or import projects, design and edit applications, build and test them, preview and run them, manage application lifecycle, package and deploy approved releases, observe operations, and resume work across sessions and devices.

The intended product journey is:

`Workspace → Project → Design / Code → Configure → Build → Test → Preview / Run → Package → Deploy → Monitor → Update / Rollback → Resume`

DCP is not merely a dashboard, a document collection, a command-copy page, or a set of disconnected tool links. A capability is product-complete only when its UI, server-side contract, authorization, persistence/state, execution adapter, audit trail, failure behavior, tests and acceptance evidence form a coherent workflow.

### 0.1 Normative terms

- **MUST**: required for acceptance.
- **MUST NOT**: prohibited.
- **SHOULD**: expected unless a documented architecture decision explains otherwise.
- **MAY**: optional or framework/provider dependent.
- **EXISTING / PARTIAL / PLANNED / BLOCKED / VERIFIED** describe evidence-backed implementation state, not product priority.

### 0.2 Confirmed product decisions

1. Support every platform supported by the selected framework/toolchain, but only when the required SDK, runtime, architecture, signing facilities and eligible Runner are verified.
2. AI can create applications from natural-language prompts and assist with visual UI and source-code editing.
3. Multiple accounts can collaborate concurrently on shared workspaces and projects.
4. DCP can operate Local, Private Cloud and Optional Cloud modes. Local-first is the default; cloud activation requires explicit authorization and governance.
5. Applications can be deployed internally/private or externally, with approval, target validation, artifact integrity/provenance, permissions and rollback.
6. PC, browser and iPhone access are product goals. Mobile access MUST NOT remove or disable browser/desktop functionality.
7. Main application interactions are button-driven. Terminal is a controlled exception using a curated, reviewed Script Library; it is not an arbitrary browser shell.

### 0.3 Product principles

- One coherent application shell and navigation model.
- Persistent Workspaces are distinct from temporary job workspaces and project-registry enrollment.
- Visual App Studio is distinct from the existing UI Simulator prototype.
- UI and code editing are bidirectional only where the selected framework and component mapping support round-tripping. Unsupported custom-code regions MUST be preserved and identified; never silently overwrite them.
- Server-side authorization is authoritative. Hiding a button is not authorization.
- Capability availability is discovered from a server-side registry and is scoped by framework, target, device, Runner, policy and user grant.
- Unknown, stale, skipped, unavailable or different-SHA evidence is never PASS.
- Imported project code and dependencies are untrusted until reviewed and explicitly authorized for execution.
- No automatic cloud fallback, paid provisioning, production deployment or privilege elevation.
- Domain databases remain owned by their respective applications; shared identity does not imply shared domain data.

---

# PART I — PRODUCT FOUNDATION

## 1. Product Vision & Objectives
### 1.1 Vision
Provide one governed environment for the full software lifecycle, from idea and workspace creation through application operation and maintenance.
### 1.2 Objectives and scope
Unify project intake, visual/code development, AI assistance, build/test/preview, application control, release/deployment, monitoring, recovery and collaboration.
### 1.3 Users and roles
Personal Owner, Organization Owner, Admin, Developer, Designer, Tester, Release Manager, Operator and Viewer. Custom roles and resource-level grants are supported without implicit privilege elevation.
### 1.4 Use cases
Create, import, inspect, edit, collaborate, build, test, preview, package, deploy, operate, update, rollback, audit and recover applications.
### 1.5 Product Capability Map
Workspace & Project; App Studio; AI; Backend/Data; Framework/Environment; Runner/Terminal; Build/Test/Preview; Application Control; Release/Deployment; Collaboration/Identity; Security/Governance; Monitoring/Recovery; Documentation/Extensions.
### 1.6 Product lifecycle
Idea → Workspace → Project → Design/Code → Build → Test → Preview → Release → Deploy → Operate → Update/Rollback → Archive.
### 1.7 Functional requirements
All capabilities in Parts II–XVI and the Capability Catalog are in product scope; status is tracked separately.
### 1.8 Non-functional requirements
Security, privacy, reliability, performance, accessibility, localization, auditability, recoverability, extensibility and platform compatibility.
### 1.9 Roadmap
Safety foundation; workspace/project; development studio; AI and data; build/test/preview; application control; collaboration; release/operations; extensibility.
### 1.10 Definition of Done
Working UI + API + backend + permission checks + persistence + tests + audit + failure handling + documentation + same-head evidence + acceptance.

## 2. Global Application Shell
2.1 Main Application Layout — responsive shell with persistent context and work area.  
2.2 Global Navigation — stable module navigation with capability-aware entries.  
2.3 Sidebar & Navigation Groups — collapsible groups, favorites and recent modules.  
2.4 Top Navigation Bar — workspace/project context, search, notifications and account.  
2.5 Workspace Switcher — list, create, open and resume authorized workspaces.  
2.6 Project Switcher — select projects within current workspace and show source/branch.  
2.7 Global Search — search workspaces, projects, files, symbols, jobs, apps, issues and docs under access control.  
2.8 Command & Action Center — searchable actions; dangerous actions require confirmation and policy checks.  
2.9 Notification Center — job, review, deployment, collaboration, security and recovery alerts.  
2.10 Activity Center — chronological actor/resource/action history.  
2.11 User Profile — account, active sessions and memberships.  
2.12 Preferences & Settings — language, theme, layout, shortcuts and device preferences.  
2.13 Keyboard Shortcuts — discoverable, remappable and conflict-checked.  
2.14 Theme — Light / Dark / System with accessible contrast.  
2.15 Responsive Layout — adaptive panels and navigation.  
2.16 Desktop / Tablet / Mobile — feature-appropriate layouts, including iPhone browser.  
2.17 Loading / Empty / Error / Offline — explicit status, retry and recovery actions.

---

# PART II — WORKSPACE & PROJECT MANAGEMENT

## 3. Workspace Center
3.1 My Workspaces; 3.2 Personal Workspaces; 3.3 Organization Workspaces; 3.4 GitHub Workspaces; 3.5 Local Workspaces; 3.6 Private Cloud Workspaces; 3.7 Runner Workspaces; 3.8 Create Workspace; 3.9 Open Workspace; 3.10 Resume Workspace; 3.11 Workspace Overview; 3.12 Workspace Projects; 3.13 Workspace Files; 3.14 Workspace Branches; 3.15 Workspace Environments; 3.16 Workspace Members; 3.17 Workspace Permissions; 3.18 Workspace Activity; 3.19 Workspace Snapshots; 3.20 Workspace Backup & Recovery; 3.21 Workspace Archive / Restore.

A Workspace is a persistent, access-controlled container for related projects, files, branches, environments, sessions, members, snapshots and history. It MUST be resumable after the browser or Runner disconnects. A temporary job workspace is not a user Workspace. A registered local project is not automatically a Workspace.

## 4. Project Studio
4.1 Create New Project; 4.2 Project Templates; 4.3 Project Scaffolding; 4.4 Import from GitHub; 4.5 Import from Local Folder; 4.6 Import Existing Application; 4.7 Project Registry; 4.8 Project Explorer; 4.9 Project Overview; 4.10 Project Settings; 4.11 Framework Selection; 4.12 Runtime Selection; 4.13 Target Platform Selection; 4.14 Environment Configuration; 4.15 Project Dependencies; 4.16 Project Branches; 4.17 Project Versions; 4.18 Project History; 4.19 Project Access Control; 4.20 Project Archive / Restore.

Project creation and import MUST use reviewed templates/adapters, stable project identity, source provenance and immutable snapshots. Dependency installation and lifecycle scripts are separate privileged execution decisions, not automatic side effects of import.

## 5. File & Source Management
5.1 File Explorer; 5.2 Folder Management; 5.3 File Preview; 5.4 File Editing; 5.5 Multi-file Editing; 5.6 File Search; 5.7 Symbol Search; 5.8 Rename / Move / Delete; 5.9 File Comparison; 5.10 Change Tracking; 5.11 File History; 5.12 Source Fingerprinting; 5.13 File Ownership & Permissions.

Writes MUST be workspace/project scoped, diffable, recoverable and audited. Destructive changes require explicit confirmation and a recovery point where feasible.

---

# PART III — APPLICATION DEVELOPMENT STUDIO

## 6. Visual App Studio
6.1 No-Code Builder; 6.2 Low-Code Builder; 6.3 Full-Code Builder; 6.4 Visual Design Canvas; 6.5 Drag & Drop Components; 6.6 Click-to-Select Elements; 6.7 Move / Resize / Reorder Components; 6.8 Copy / Duplicate / Delete Components; 6.9 Move Components Between Pages; 6.10 Move Components Between Tabs; 6.11 Component Tree / Widget Tree; 6.12 Layers Panel; 6.13 Component Library; 6.14 Reusable Components; 6.15 Nested Components; 6.16 Component Variants; 6.17 Component Properties; 6.18 Property Inspector; 6.19 Layout Editor; 6.20 Grid / Flex / Stack Layout; 6.21 Alignment & Spacing; 6.22 Responsive Breakpoints; 6.23 Desktop / Tablet / Mobile Preview; 6.24 Page Manager; 6.25 Tab Manager; 6.26 Navigation Designer; 6.27 Form Designer; 6.28 Theme Editor; 6.29 Color / Typography / Token Editor; 6.30 Animation Editor; 6.31 Interaction Designer; 6.32 Logic Builder; 6.33 Event Builder; 6.34 Condition Builder; 6.35 Action Builder; 6.36 Workflow Builder; 6.37 Data Binding; 6.38 API Binding; 6.39 Database Binding; 6.40 Undo / Redo; 6.41 Version History; 6.42 Visual Change Tracking; 6.43 Conflict Detection; 6.44 Visual-to-Code Synchronization; 6.45 Code-to-Visual Synchronization; 6.46 Unsupported Custom Code Detection; 6.47 Component Mapping Preservation; 6.48 AI Visual Editing; 6.49 Before / After Diff Preview; 6.50 Import / Export Design; 6.51 UI Templates; 6.52 Multi-canvas Editing; 6.53 Design System Integration; 6.54 Live Preview; 6.55 Build / Export Application.

Visual App Studio MUST provide a component palette, canvas, hierarchy/layers, properties inspector, page/tab manager, responsive preview and live change feedback. Selection and drag/drop operations must be undoable. Moving a component between pages/tabs must update the underlying navigation/component model and preserve references. Visual edits and source edits must reconcile through framework-specific adapters; unsupported regions are marked and preserved. AI edits are proposed as a diff and preview before apply.

## 7. Code Studio
7.1 Code Editor; 7.2 Syntax Highlighting; 7.3 IntelliSense / Autocomplete; 7.4 Code Navigation; 7.5 Go to Definition; 7.6 Find References; 7.7 Multi-file Editing; 7.8 Refactoring; 7.9 Code Formatting; 7.10 Linting; 7.11 Diagnostics; 7.12 Error & Warning Panel; 7.13 Terminal Integration; 7.14 Source Control Integration; 7.15 Diff Viewer; 7.16 Merge Conflict Editor; 7.17 Debugging Integration; 7.18 Breakpoints; 7.19 Variables / Watch; 7.20 Stack Trace Viewer; 7.21 Code History; 7.22 Code Review; 7.23 Extension Support; 7.24 VS Code Integration; 7.25 External Editor Integration.

## 8. AI Development Center
8.1 AI App Generator; 8.2 Natural-language Project Creation; 8.3 AI UI Generator; 8.4 AI Component Generator; 8.5 AI Code Generator; 8.6 AI Project Structure Generator; 8.7 AI Database Model Generator; 8.8 AI API Generator; 8.9 AI Workflow Generator; 8.10 AI Visual Editing; 8.11 AI Code Editing; 8.12 AI Multi-file Editing; 8.13 AI Code Explanation; 8.14 AI Debugging; 8.15 AI Error Analysis; 8.16 AI Refactoring; 8.17 AI Test Generation; 8.18 AI Build Assistance; 8.19 AI UX / UI Review; 8.20 AI Architecture Review; 8.21 AI Project Understanding; 8.22 AI Change Proposal; 8.23 AI Diff Preview; 8.24 AI Approval Before Apply; 8.25 AI Context Management; 8.26 AI Provider Manager; 8.27 AI Model Manager; 8.28 AI Usage & Cost Tracking; 8.29 AI Policy & Permissions; 8.30 AI Audit History.

AI workflow: inspect bounded project context → generate a proposal → show files/UI diff and preview → obtain approval → apply scoped changes → run tests/build → report evidence and rollback path. Never expose secrets to model context. Research OS Friend remains the authority for Ollama/Gemini provider selection, AI usage/cost and AI policy; DCP enforces control-plane identity, scope and policy integration without duplicating provider authority.

## 9. Design System Manager
9.1 Global Design Tokens; 9.2 Color Palette; 9.3 Typography; 9.4 Spacing System; 9.5 Component Standards; 9.6 Shared UI Libraries; 9.7 Themes; 9.8 Design Variants; 9.9 Brand Guidelines; 9.10 Design Versioning; 9.11 Design Import / Export; 9.12 Design Consistency Checker.

---

# PART IV — BACKEND, DATA & INTEGRATION

## 10. Backend & Database Studio
10.1 Database Manager; 10.2 Database Connections; 10.3 Schema Designer; 10.4 Table Designer; 10.5 Relationship Designer; 10.6 Index Management; 10.7 Query Editor; 10.8 Data Browser; 10.9 Data Validation; 10.10 API Builder; 10.11 REST API; 10.12 GraphQL Integration; 10.13 Authentication API; 10.14 Authorization API; 10.15 Webhook Manager; 10.16 Background Jobs; 10.17 Queue Management; 10.18 Database Migration; 10.19 Backup / Restore; 10.20 Database Audit; 10.21 Environment Separation.

## 11. Integration & Plugin Center
11.1 Plugin Registry; 11.2 Plugin Installation; 11.3 Plugin Update; 11.4 Plugin Removal; 11.5 Plugin Permissions; 11.6 Plugin Trust Verification; 11.7 API Integrations; 11.8 GitHub Integration; 11.9 Git Provider Integration; 11.10 Cloud Provider Integration; 11.11 Database Integrations; 11.12 Development Tool Integrations; 11.13 Webhook Integrations; 11.14 Custom Connector SDK; 11.15 Integration Health; 11.16 Integration Audit.

Plugins and connectors MUST declare version, capabilities, permissions, data access, network access, lifecycle hooks and compatibility. Untrusted plugins are not executable by default.

---

# PART V — FRAMEWORK, DEVICE & EXECUTION

## 12. Framework & Target Registry
12.1 Supported Framework Registry; 12.2 Framework Versions; 12.3 SDK Registry; 12.4 Runtime Registry; 12.5 Compiler Registry; 12.6 Platform Target Registry; 12.7 Architecture Compatibility; 12.8 Dependency Compatibility; 12.9 Framework Capability Discovery; 12.10 Build Capability Validation; 12.11 Target Readiness; 12.12 Unsupported Target Explanation.

## 13. Environment & Device Registry
13.1 Local PC Registry; 13.2 Windows Device; 13.3 macOS Device; 13.4 Linux Device; 13.5 Android Device; 13.6 iOS Device; 13.7 Tablet Device; 13.8 Browser Environment; 13.9 Emulator Registry; 13.10 Simulator Registry; 13.11 SDK Availability; 13.12 Runtime Availability; 13.13 Device Health; 13.14 Device Enrollment; 13.15 Device Permissions; 13.16 Device Disconnect / Reconnect.

## 14. Runner & Execution Center
14.1 Local Runner; 14.2 Windows Runner; 14.3 macOS Runner; 14.4 Linux Runner; 14.5 Android Runner; 14.6 iOS Runner; 14.7 Browser Runner; 14.8 Private Cloud Runner; 14.9 Optional Cloud Runner; 14.10 Runner Enrollment; 14.11 Runner Registry; 14.12 Runner Capabilities; 14.13 Runner Routing; 14.14 Runner Scheduling; 14.15 Runner Health; 14.16 Runner Permissions; 14.17 Runner Isolation; 14.18 Runner Logs; 14.19 Runner Job Queue; 14.20 Job Lifecycle; 14.21 Job Cancellation; 14.22 Job Resume; 14.23 Job Recovery.

A target is selectable only when a compatible Runner is online/enrolled, toolchain is verified, policy allows the workload and the user has the required grant. Job lifecycle and application lifecycle are separate domains.

## 15. Terminal & Script Library
15.1 Terminal Studio; 15.2 Terminal Sessions; 15.3 Script Library; 15.4 Script Categories; 15.5 Script Descriptions; 15.6 Script Prerequisites; 15.7 Script Parameters; 15.8 Exact Command Preview; 15.9 Read-only Operations; 15.10 Approved Write Operations; 15.11 Network Access Policy; 15.12 Execution Authorization; 15.13 Output Viewer; 15.14 Error Viewer; 15.15 Execution History; 15.16 Cancellation; 15.17 Rollback / Recovery; 15.18 Terminal Audit.

Every script declares executable/argv, workspace scope, read/write effects, network, timeout/output limits, prerequisites, approval, platform support, expected result and recovery. Browser clients cannot submit arbitrary shell strings or raw executable paths. Terminal remains fail-closed until required platform isolation and target-host acceptance pass.

---

# PART VI — BUILD, TEST & PREVIEW

## 16. Build Center
16.1 Build Configuration; 16.2 Build Profiles; 16.3 Build Targets; 16.4 Build Matrix; 16.5 Web Build; 16.6 Desktop Build; 16.7 Windows Build; 16.8 macOS Build; 16.9 Linux Build; 16.10 Android Build; 16.11 iOS Build; 16.12 Backend Build; 16.13 Service / Worker Build; 16.14 Build Queue; 16.15 Build Progress; 16.16 Build Logs; 16.17 Build Diagnostics; 16.18 Build Artifacts; 16.19 Build History; 16.20 Build Reproducibility; 16.21 Build Provenance.

## 17. Automated Testing Studio
17.1 Unit Testing; 17.2 Integration Testing; 17.3 API Testing; 17.4 UI Testing; 17.5 Browser Testing; 17.6 End-to-end Testing; 17.7 Database Testing; 17.8 Regression Testing; 17.9 Responsive Testing; 17.10 Accessibility Testing; 17.11 Security Testing; 17.12 Performance Testing; 17.13 Load Testing; 17.14 Compatibility Testing; 17.15 Test Profiles; 17.16 Test Runner; 17.17 Test Results; 17.18 Test Evidence; 17.19 Test History; 17.20 Failure Analysis.

## 18. Preview & Live Development
18.1 Live Preview; 18.2 Web Preview; 18.3 Desktop Preview; 18.4 Mobile Preview; 18.5 Tablet Preview; 18.6 Browser Preview; 18.7 Local Preview; 18.8 Private Network Preview; 18.9 Preview Session Manager; 18.10 Preview Permissions; 18.11 Preview Logs; 18.12 Hot Reload Where Supported; 18.13 Live Development Server Where Supported; 18.14 Preview Health; 18.15 Preview Stop / Restart.

Preview capability must identify whether it is static output, framework dev server, application runtime or remote device session. Static preview MUST NOT be described as generic live runtime, HMR or SSR.

---

# PART VII — APPLICATION CONTROL

## 19. Application Control Center
19.1 Registered Application Inventory; 19.2 Installed Application Inventory; 19.3 DCP-managed Applications; 19.4 PC-installed Applications; 19.5 Application Adoption; 19.6 Application Ownership; 19.7 Application Permissions; 19.8 Application Details; 19.9 Application Status; 19.10 Open Application; 19.11 Start Application; 19.12 Stop Application; 19.13 Restart Application; 19.14 Build Application; 19.15 Test Application; 19.16 Preview Application; 19.17 Update Application; 19.18 Rollback Application; 19.19 Application Logs; 19.20 Application Health; 19.21 Application Process Monitoring; 19.22 Application Resource Monitoring; 19.23 Application Version History; 19.24 Application Control from PC; 19.25 Remote Application Control; 19.26 Browser-based Control; 19.27 iPhone-based Control; 19.28 User-specific Control Permissions; 19.29 Application Audit; 19.30 Control Failure Recovery.

Installed-app discovery is read-only and opt-in. Adoption is explicit. Application identity must not be display-name-only. Typed operations, app/device identity, principal/tenant authorization, capability grants, idempotency, state reconciliation and audit are mandatory. No arbitrary shell/process control, UAC bypass, public inbound PC listener or privileged service control is implied.

## 20. Live Development & Application Operations
20.1 Running Application List; 20.2 Active Development Sessions; 20.3 Process Manager; 20.4 Service Manager; 20.5 Background Worker Manager; 20.6 Port & Endpoint Manager; 20.7 Runtime Health; 20.8 Resource Usage; 20.9 Logs & Diagnostics; 20.10 Restart Policies; 20.11 Crash Detection; 20.12 Recovery Actions; 20.13 Session Continuity.

---

# PART VIII — RELEASE & DEPLOYMENT

## 21. Release Center
21.1 Release Planning; 21.2 Release Versions; 21.3 Release Notes; 21.4 Release Approval; 21.5 Release Candidates; 21.6 Artifact Selection; 21.7 Artifact Integrity; 21.8 Artifact Signing; 21.9 Signature Verification; 21.10 Software Bill of Materials; 21.11 Release Provenance; 21.12 Release History; 21.13 Release Rollback.

## 22. Deployment Center
22.1 Local Deployment; 22.2 Internal Deployment; 22.3 Private Network Deployment; 22.4 Private Cloud Deployment; 22.5 External Cloud Deployment; 22.6 Web Hosting Deployment; 22.7 Desktop Distribution; 22.8 Mobile Distribution; 22.9 Backend / Service Deployment; 22.10 Deployment Targets; 22.11 Deployment Profiles; 22.12 Environment Configuration; 22.13 Deployment Permissions; 22.14 Deployment Approval; 22.15 Deployment Progress; 22.16 Deployment Logs; 22.17 Deployment Health; 22.18 Deployment Verification; 22.19 Update Management; 22.20 Rollback Management; 22.21 Deployment Audit.

External deployment requires an explicit target, owner approval, cost/budget authorization where relevant, secrets handling, signed/verified artifact policy where applicable, provenance, health verification and rollback. Static GitHub Pages publication is not Gateway or backend deployment.

---

# PART IX — COLLABORATION & IDENTITY

## 23. Multi-account Collaboration
23.1 Personal Accounts; 23.2 Organization Accounts; 23.3 Workspace Membership; 23.4 Project Membership; 23.5 Real-time Presence; 23.6 Live Cursor; 23.7 Live Selection; 23.8 Concurrent Visual Editing; 23.9 Concurrent Code Editing; 23.10 Edit Reservations / Locks; 23.11 Conflict Detection; 23.12 Conflict Resolution; 23.13 Comments; 23.14 Review Requests; 23.15 Task Assignment; 23.16 Shared Activity; 23.17 Version History; 23.18 Collaboration Audit.

## 24. Identity & Access Management
24.1 Authentication; 24.2 Session Management; 24.3 Account Recovery; 24.4 Multi-account Support; 24.5 Personal Tenant; 24.6 Organization Tenant; 24.7 Owner Role; 24.8 Admin Role; 24.9 Developer Role; 24.10 Designer Role; 24.11 Tester Role; 24.12 Viewer Role; 24.13 Custom Roles; 24.14 Resource-level Permissions; 24.15 Least Privilege; 24.16 Membership Revocation; 24.17 Session Revocation; 24.18 Tenant Isolation; 24.19 Cross-tenant Access Prevention; 24.20 Authorization Audit.

Concurrent editing needs presence and conflict semantics, not merely shared read access. Every account gets least-privilege access; no automatic Owner/Operator promotion. Tenant/principal ownership is enforced at API and storage boundaries.

---

# PART X — SECURITY, GOVERNANCE & POLICY

## 25. Security Center
25.1 Security Overview; 25.2 Dependency Scanning; 25.3 Vulnerability Scanning; 25.4 Secret Scanning; 25.5 Credential Protection; 25.6 Secrets Vault; 25.7 Access Token Management; 25.8 Key Management; 25.9 Encryption; 25.10 Secure Storage; 25.11 Runtime Isolation; 25.12 Process Isolation; 25.13 Filesystem Protection; 25.14 Network Policy; 25.15 Supply Chain Security; 25.16 SBOM; 25.17 Signature Validation; 25.18 Security Findings; 25.19 Security Remediation; 25.20 Security Audit.

## 26. Policy & Governance Center
26.1 Global Policy; 26.2 Workspace Policy; 26.3 Project Policy; 26.4 Runner Policy; 26.5 AI Policy; 26.6 Terminal Policy; 26.7 Build Policy; 26.8 Deployment Policy; 26.9 Cloud Provisioning Policy; 26.10 Resource Quotas; 26.11 Budget Controls; 26.12 Approval Rules; 26.13 Policy Evaluation; 26.14 Policy Violations; 26.15 Policy History.

## 27. Audit & Evidence Center
27.1 User Activity Audit; 27.2 Application Activity Audit; 27.3 API Audit; 27.4 Runner Audit; 27.5 Build Audit; 27.6 Deployment Audit; 27.7 Permission Changes; 27.8 Security Events; 27.9 Policy Decisions; 27.10 Evidence Registry; 27.11 Evidence Integrity; 27.12 Provenance Records; 27.13 Audit Export; 27.14 Audit Retention.

---

# PART XI — MONITORING & RECOVERY

## 28. Monitoring & Diagnostics Center
28.1 Platform Health; 28.2 API Health; 28.3 Database Health; 28.4 Runner Health; 28.5 Device Health; 28.6 Application Health; 28.7 CPU Monitoring; 28.8 Memory Monitoring; 28.9 Disk Monitoring; 28.10 Network Monitoring; 28.11 Process Monitoring; 28.12 Service Monitoring; 28.13 Job Monitoring; 28.14 Build Monitoring; 28.15 Deployment Monitoring; 28.16 Alerts; 28.17 Notifications; 28.18 Diagnostic Reports.

## 29. Backup & Recovery Center
29.1 Workspace Backup; 29.2 Project Backup; 29.3 Source Backup; 29.4 Database Backup; 29.5 Configuration Backup; 29.6 Artifact Backup; 29.7 Snapshot Management; 29.8 Restore Points; 29.9 Restore Workspace; 29.10 Restore Project; 29.11 Restore Database; 29.12 Restore Configuration; 29.13 Recovery Validation; 29.14 Recovery History; 29.15 Disaster Recovery.

## 30. Offline & Multi-device Continuity
30.1 Offline Mode; 30.2 Connection Monitoring; 30.3 Reconnection; 30.4 Sync Queue; 30.5 Conflict Reconciliation; 30.6 Local State Preservation; 30.7 Session Resume; 30.8 PC-to-Browser Continuity; 30.9 PC-to-iPhone Continuity; 30.10 Device Session Management.

---

# PART XII — DOCUMENTATION & EXTENSIBILITY

## 31. Documentation & Architecture Studio
31.1 Project Documentation; 31.2 Architecture Documentation; 31.3 API Documentation; 31.4 Database Documentation; 31.5 Component Documentation; 31.6 Workflow Documentation; 31.7 Build Documentation; 31.8 Deployment Documentation; 31.9 Test Reports; 31.10 Release Notes; 31.11 Change Logs; 31.12 Documentation Generator; 31.13 Documentation Versioning.

## 32. Extensibility & Platform SDK
32.1 Module Registry; 32.2 Module Manifest; 32.3 Module Lifecycle; 32.4 Module Versioning; 32.5 Module Compatibility; 32.6 Plugin SDK; 32.7 Connector SDK; 32.8 Runner Adapter SDK; 32.9 Framework Adapter SDK; 32.10 Application Adapter SDK; 32.11 Event Contracts; 32.12 API Contracts; 32.13 Extension Permissions; 32.14 Extension Trust; 32.15 Extension Testing.

---

# PART XIII — DEPLOYMENT ARCHITECTURE & OPERATIONS

## 33. DCP Deployment Modes
33.1 Local Mode; 33.2 Private Cloud Mode; 33.3 Optional Cloud Mode; 33.4 Mode Selection; 33.5 Local-to-Private-Cloud Transition; 33.6 Private-Cloud-to-Local Transition; 33.7 Optional Cloud Authorization; 33.8 Cost & Quota Governance; 33.9 Data Residency; 33.10 Deployment Health.

## 34. Control Plane & Domain Architecture
34.1 Shared Control Plane; 34.2 Identity Authority; 34.3 Authorization Authority; 34.4 Policy Engine; 34.5 Audit Engine; 34.6 Event System; 34.7 Capability Registry; 34.8 Domain Service Boundaries; 34.9 Data Ownership; 34.10 API Gateway; 34.11 Service-to-service Authorization; 34.12 Domain Database Separation; 34.13 Migration & Compatibility.

## 35. Research OS & External System Integration
35.1 Research OS Friend Integration; 35.2 AI Provider Authority Boundary; 35.3 Ollama / Gemini Provider Governance; 35.4 Virtual Cloud Control Center Adapter; 35.5 Calendar Domain Integration; 35.6 GitHub Integration; 35.7 VS Code Integration; 35.8 External Application Integration; 35.9 Cross-system Identity; 35.10 Cross-system Audit; 35.11 Integration Failure Handling.

Research OS Friend remains AI provider authority. Virtual Cloud Control Center is an adapter/client. Calendar and other domain applications retain their own APIs and databases. DCP provides shared identity/control-plane integration, not direct ownership of their business transactions.

---

# PART XIV — EXISTING REPOSITORY CAPABILITY INVENTORY

## 36. Existing DCP Modules to Inventory
36.1 Repository Explorer; 36.2 Pull Request Review; 36.3 Environment Readiness; 36.4 Device & Emulator Management; 36.5 Project Import & Catalog; 36.6 GitHub App Repository Import; 36.7 Local Folder Projects; 36.8 Workspace Permissions; 36.9 Project Intelligence; 36.10 Runner Fleet; 36.11 Build Jobs & Artifacts; 36.12 Cloud Runner / Infrastructure; 36.13 Azure / Orka Runner Adapters; 36.14 VS Code Integration; 36.15 Document Generator; 36.16 Owner-approved Local Write; 36.17 Code Navigator; 36.18 UI Route Manager; 36.19 UI Simulator; 36.20 Shared Route Color Manager; 36.21 Local Image Lab; 36.22 Native MCP Engine; 36.23 Owner Login; 36.24 Research OS API; 36.25 OIDC / Trusted Proxy; 36.26 Windows PSEC; 36.27 Audit & Safety Checklist; 36.28 Checkpoint Builder; 36.29 Artifact & Provenance; 36.30 Application Control Center.

Existing modules are inventoried as source-backed building blocks, not as proof that the complete product journey is implemented.

---

# PART XV — ISSUE HISTORY & ENGINEERING TRACKING

## 37. GitHub Issues Register
37.1 WP-00 — Repository Inventory, Implementation Status & Traceability (#171; closed by #175).  
37.2 WP-06 — Handle-relative Windows Protection Against Reparse/Path Races (#165; technical acceptance evidence in merged #179; issue record remains open at audit).  
37.3 WP-PSEC — Supported Windows Target-host Acceptance Evidence (#166; BLOCKED).  
37.4 UB-02 — All-account Tenancy & Cross-tenant Isolation (#174; runtime implementation not verified).  
37.5 Historical Issues; 37.6 Closed Issues; 37.7 Open Issues; 37.8 Blocked Issues; 37.9 Duplicate / Superseded Issues; 37.10 Issue-to-PR Mapping; 37.11 Issue-to-Requirement Mapping.

## 38. Engineering Work Packages
38.1 Product Foundation; 38.2 Workspace & Project; 38.3 Visual App Studio; 38.4 AI Development; 38.5 Multi-account Collaboration; 38.6 Framework & Target Registry; 38.7 Runner & Execution; 38.8 Build / Test / Preview; 38.9 Application Control; 38.10 Release & Deployment; 38.11 Security & Governance; 38.12 Monitoring & Recovery; 38.13 Documentation & Acceptance.

## 39. Requirements Traceability
39.1 Requirement ID; 39.2 Requirement Source; 39.3 Product Module; 39.4 Implementation Owner; 39.5 API Status; 39.6 Backend Status; 39.7 UI Status; 39.8 Permission Status; 39.9 Test Status; 39.10 Acceptance Status; 39.11 Evidence Reference; 39.12 PR / Commit Reference; 39.13 Dependency; 39.14 Blocker; 39.15 Risk Classification.

---

# PART XVI — ACCEPTANCE & RELEASE QUALITY

## 40. End-to-end Acceptance
40.1 Create Workspace; 40.2 Create Project; 40.3 Import Existing Project; 40.4 Visual Design; 40.5 Edit UI; 40.6 Edit Code; 40.7 AI-assisted Development; 40.8 Backend & Database Configuration; 40.9 Build; 40.10 Automated Test; 40.11 Preview / Run; 40.12 Application Control; 40.13 Package; 40.14 Internal Deployment; 40.15 External Deployment; 40.16 Update; 40.17 Rollback; 40.18 Resume Workspace.

## 41. Security & Adversarial Acceptance
41.1 Cross-tenant Read Denial; 41.2 Cross-tenant Write Denial; 41.3 Cross-tenant Delete Denial; 41.4 Role Escalation Prevention; 41.5 Forged Identity Prevention; 41.6 Stale Session Prevention; 41.7 Runner Isolation; 41.8 Filesystem Race Protection; 41.9 Secret Protection; 41.10 Fail-closed Behavior; 41.11 Audit Provenance; 41.12 Recovery Integrity.

## 42. Quality Gates & Release Readiness
42.1 Exact-head CI; 42.2 Unit / Integration / E2E Tests; 42.3 Security Regression; 42.4 Target-host Acceptance; 42.5 API Contract Validation; 42.6 UI-to-backend Wiring; 42.7 Permission Verification; 42.8 Audit Verification; 42.9 Artifact Integrity; 42.10 Provenance Verification; 42.11 Required Checks; 42.12 Branch Protection; 42.13 Post-merge Verification; 42.14 Production Readiness Decision.

---

## Appendix A — Required product experience

Every functional screen MUST provide:
- Real controls that invoke documented server or local-agent actions; not copy/paste instructions as the primary workflow.
- Enabled/disabled state derived from live capabilities and authorization, with a human-readable reason.
- Progress, status, logs, errors and retry/recovery paths.
- Confirmation and scope display for risky operations.
- Audit trail and actor identity.
- Keyboard and accessible interaction; responsive behavior.
- Clear separation of prototype, local-only, read-only, planned and executable behavior.

Terminal is the controlled exception: curated Script Library entries with exact parameters, effects, prerequisites, authorization, isolation and evidence.

## Appendix B — Capability status definitions

- **EXISTING:** source and behavior found in the audited baseline.
- **PARTIAL:** one or more slices exist but the end-to-end workflow is incomplete.
- **PLANNED:** accepted product requirement without verified implementation.
- **BLOCKED:** implementation or activation held by a dependency or acceptance gate.
- **VERIFIED:** required source, tests and acceptance evidence pass at the stated exact SHA and environment.
- **DEPRECATED:** superseded; retained for migration/history.

A design document, UI button, schema, source declaration, mock adapter or green informational workflow alone cannot make a capability VERIFIED.

## Appendix C — Non-negotiable safety rules

1. Local-first by default.
2. Private Cloud and Optional Cloud require explicit policy, owner authorization and cost/quota controls.
3. No automatic privilege elevation.
4. Strict tenant/principal/resource isolation.
5. No arbitrary browser-supplied shell commands.
6. No unapproved dependency lifecycle execution.
7. No production or external deployment without explicit approval.
8. No secrets or credential changes without explicit authorization.
9. Terminal execution stays fail-closed until required isolation and target-host acceptance pass.
10. Windows protected bootstrap claims must match the bounded WP-06 evidence; do not overstate AppContainer or every possible race/power-loss guarantee.
11. No merge without exact-head required checks, review/audit and post-merge verification.
12. Preserve separate domain authority and databases for integrated applications.

## Appendix D — End-to-end acceptance definition

A production-ready DCP release must demonstrate a clean, authorized, auditable user journey from Workspace creation through project creation/import, visual/code/AI editing, backend configuration, build, automated test, preview, application control, package, internal deployment, externally approved deployment, monitoring, update, rollback and workspace resume. It must also demonstrate concurrent multi-account editing, tenant isolation, reconnect behavior, local execution, and private/cloud policy gates.

**This specification defines the target product. It does not assert that all listed capabilities are implemented today.**
