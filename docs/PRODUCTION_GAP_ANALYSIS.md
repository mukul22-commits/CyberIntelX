# CyberIntelX Production Gap Analysis

## Overview

This document identifies gaps between the current implementation and a production-grade Cyber Crime Intelligence & Digital Investigation Platform. Each section uses the format: **CURRENT** (what exists), **GAP** (what's missing), **REQUIRED** (what must be built), **PRIORITY** (P0=Critical, P1=High, P2=Medium, P3=Low).

---

## A. Authentication

### CURRENT
- Backend: Full JWT + Refresh + MFA + Lockout + Token Versioning (228 tests passing)
- Dashboard: Dual mode (legacy SQLite + API-first with fallback)
- React: JWT via API client with auto-refresh, tokens in localStorage
- Victim registration: Legacy only (SQLite), no API endpoint

### GAP
- No public victim registration API endpoint
- No email verification workflow
- No mobile/OTP verification
- No password reset flow (forgot password)
- No account activation/deactivation by admin
- React: No MFA UI, no lockout UI
- Dashboard victim registration lacks validation (email format, phone format, password strength)

### REQUIRED
1. **POST /api/v1/auth/register** — Public victim registration with validation
2. **POST /api/v1/auth/forgot-password** — Email-based reset initiation
3. **POST /api/v1/auth/reset-password** — Token-based password reset
4. **POST /api/v1/auth/verify-email** — Email verification token
5. **GET /api/v1/auth/me** — Already exists
6. MFA enrollment/verification UI in React
7. Password strength meter in registration forms

### PRIORITY: P0 (Critical — victims cannot register via API)

---

## B. Victim Registration

### CURRENT
- Streamlit: `dashboard/victim_registration.py` → `processing/victim_registration.py` → SQLite
- Fields: full_name, email, mobile, username, password
- Validation: Required fields only
- Role: Hardcoded "Victim"
- No duplicate prevention beyond DB unique constraint
- No email/phone verification

### GAP
- No API endpoint for victim registration
- No frontend (React) registration page
- No validation: email syntax, phone format (E.164), password policy
- No duplicate account detection with user-friendly error
- No consent/terms acceptance
- No verification workflow
- No rate limiting on registration

### REQUIRED
1. Backend: `POST /api/v1/auth/register` with `RegisterRequest` schema
2. Validation: Email (RFC 5322), Phone (E.164), Password (min 12, complexity)
3. Duplicate check: email, username, phone → 409 with specific field
4. Role forced to `public`/`victim` server-side (never from request)
5. Email verification token sent (configurable)
6. React: `/register` page with form, validation, error handling
7. Dashboard: Migrate to API-first mode

### PRIORITY: P0

---

## C. Victim Portal

### CURRENT
- Streamlit: `victim_dashboard.py` — reads complaints from SQLite where `victim_username=session`
- Shows: complaint list, basic detail view
- No case information, no evidence view, no communication channel

### GAP
- No React victim portal
- No complaint submission UI in React
- No case status view for victims
- No evidence upload for victims (backend supports `/public/complaints/{ref}/evidence`)
- No notification center for victims
- No profile management
- No communication channel with assigned officer

### REQUIRED
1. React: `/victim` routes (protected, victim role only)
2. Pages: Complaint submission, My Complaints, Case Status, Profile, Notifications
3. API: Victim-scoped complaint endpoints (already exist: `/public/complaints/{ref}`)
4. Real-time status updates (polling or SSE)
5. Evidence upload for existing complaints

### PRIORITY: P1

---

## D. RBAC

### CURRENT
- Backend: 6 roles, 83 permissions, `require_permission()` factory, 8 tests passing
- Dashboard: 5 roles, static `ADMIN_ONLY_PAGES`, no fine-grained checks
- React: No RBAC implementation

### GAP
- Dashboard: No permission checks per action (only page-level admin gate)
- React: No role-based navigation, no permission guards
- Victim role not in backend RBAC (backend has no "victim" role)
- No permission matrix documentation for frontend
- `system_auditor` role has audit read but no dashboard access

### REQUIRED
1. Backend: Add `victim` role with minimal permissions (complaints:create/read own, evidence:upload own)
2. Dashboard: Migrate to API-first, use `require_permission` via API
3. React: Implement `usePermissions()` hook, role-based routes, navigation filtering
4. Frontend permission matrix matching backend

### PRIORITY: P1

---

## E. Officer Management

### CURRENT
- Backend: `/admin/users` CRUD (create, list, update, reset-password), officer listing at `/cases/officers`
- Dashboard: `officer_management.py` (API-first) — create officer, list officers
- Model: User with `designation`, `phone`, `role` (officer/investigator/analyst/supervisor)

### GAP
- No officer-specific fields: rank, department, unit, specialization, station, badge_number
- No availability/status tracking
- No workload visualization in API (only `/analytics/officers` KPIs)
- No officer search/filter by specialization, department, workload
- React: No officer management UI

### REQUIRED
1. Extend User model or add OfficerProfile table with: rank, department, unit, specialization, station, badge_number, availability, max_workload
2. API: `/admin/officers` with search/filter, workload endpoint
4. Dashboard: Already migrated, verify completeness
5. React: Officer management page with full CRUD, workload view

### PRIORITY: P1

---

## F. Officer Assignment

### CURRENT
- Backend: `CaseService.assign_case()` with specialization matching, workload awareness
- API: `PUT /cases/{id}/assign`, `GET /cases/officers`
- Dashboard: `officer_assignment_dashboard.py`, `case_command_center.py` (both API-first)
- Officer recommender: `backend/app/services/cases.py::recommend_officer()`

### GAP
- No assignment rationale exposed in API (why this officer?)
- No assignment history/audit in UI
- No reassignment workflow
- No jurisdiction/location matching
- React: No assignment UI

### REQUIRED
1. API: Return recommendation rationale in assignment response
2. API: Assignment history endpoint
3. API: Reassignment with reason
4. React: Assignment workspace with recommendations, workload view, rationale

### PRIORITY: P2

---

## G. Case Management

### CURRENT
- Backend: Full CRUD, status transitions (validated), assignment, notes, timeline, officer listing
- Dashboard: 7+ pages migrated to API-first (`investigation_panel.py`, `case_command_center.py`, etc.)
- React: `/cases` list only, no detail, no create, no update

### GAP
- React: No case detail workspace, no create/edit, no assignment UI, no timeline, no notes
- No case search/filter in React
- No case correlation view
- No severity/priority matrix in UI
- Dashboard: Some pages still legacy (chain_of_custody, alert_center, etc.)

### REQUIRED
1. React: Case detail page with tabs (Overview, Timeline, Evidence, IOCs, Notes, Assignments, Audit)
2. React: Case create/edit forms with validation
3. React: Case search/filter page
4. Dashboard: Complete migration of remaining pages

### PRIORITY: P1

---

## H. Complaint Management

### CURRENT
- Backend: Public submission (`/public/complaints`), tracking (`/public/complaints/{ref}`), internal management (`/complaints/` with status, assign, notes, updates, timeline, evidence)
- Dashboard: `complaint_form.py` (API-first for submission), `officer_portal.py` (API-first for management)
- React: No complaint UI

### GAP
- React: No public complaint submission, no tracking, no officer complaint management
- No complaint analytics in React
- Dashboard: `complaint_form.py` uses API for submission but direct `_post` for evidence upload (inconsistent)

### REQUIRED
1. React: Public complaint form with evidence upload
2. React: Complaint tracking by reference number
3. React: Officer complaint dashboard (list, filter, status, assign, notes, evidence)
4. Dashboard: Fix evidence upload to use API client consistently

### PRIORITY: P1

---

## I. Investigation Management

### CURRENT
- Backend: Case notes, status history, case assignments, complaint timeline, complaint updates
- Dashboard: `investigation_panel.py` (7 tabs, API-first), `timeline_dashboard.py` (API-first)
- React: Nothing

### GAP
- No React investigation workspace
- No unified timeline (case + complaint + evidence + custody)
- No investigation confidence scoring UI
- No MITRE ATT&CK mapping in React

### REQUIRED
1. React: Investigation workspace integrated with case detail
2. Unified timeline component (merge case status, complaint updates, evidence custody, notes)
3. Investigation confidence display

### PRIORITY: P2

---

## J. Evidence

### CURRENT
- Backend: Upload, download, integrity (SHA-256), custody, sealing, access logging, analysis (IOC extraction)
- Dashboard: `officer_portal.py`, `investigation_panel.py` (API-first for evidence list/download)
- React: Nothing

### GAP
- React: No evidence upload, no evidence viewer, no download, no integrity verification UI
- No bulk evidence operations
- No evidence tagging/categorization UI

### REQUIRED
1. React: Evidence tab in case detail (list, upload, download, verify)
2. React: Evidence detail modal (metadata, hash, custody history, access log)
3. API: Bulk evidence operations if needed

### PRIORITY: P1

---

## K. Chain of Custody

### CURRENT
- Backend: `evidence_custody` table (transfers), `evidence_access` table (access logs), seal operation
- API: `/evidence/{id}/custody`, `/evidence/{id}/access`, `/evidence/{id}/transfer`, `/evidence/{id}/seal`
- Dashboard: `chain_of_custody_dashboard.py` (API-first per migration tracker)

### GAP
- React: No chain of custody viewer
- No transfer initiation UI
- No custody verification report
- No printable custody chain document

### REQUIRED
1. React: Custody tab in evidence detail (timeline, transfers, access log)
2. React: Transfer initiation workflow (select recipient, reason)
3. React: Custody verification report generation
4. API: Custody chain integrity verification endpoint

### PRIORITY: P2

---

## L. IOC Management

### CURRENT
- Backend: Full CRUD, enrichment (rate limited), reputation scoring, search, correlation
- Dashboard: 7+ IOC pages (mostly legacy SQLite)
- React: Nothing

### GAP
- React: No IOC management UI
- No bulk IOC import/export
- No IOC lifecycle management (aging, expiration)
- No IOC sharing/STIX export

### REQUIRED
1. React: IOC dashboard (list, search, filter by type/severity/verdict)
2. React: IOC detail (enrichment, reputation, linked cases, timeline)
3. React: IOC create/edit with validation
4. API: Bulk import (CSV/STIX), export (STIX/JSON)

### PRIORITY: P2

---

## M. Threat Intelligence

### CURRENT
- Backend: Intel events, collectors (RSS, NVD, CISA, VT), collector runs, threat feed model
- Dashboard: 30+ intelligence pages (mostly legacy), 4 migrated to API (`threat_monitoring_dashboard.py`, `live_threat_feed.py`, `threat_wall.py`, `cyber_fusion_v2.py`)
- React: Nothing

### GAP
- React: No threat intelligence dashboard
- No collector management UI
- No feed health monitoring UI
- No intelligence correlation view in React
- Dashboard: 26+ pages still on legacy SQLite

### REQUIRED
1. React: Threat intelligence dashboard (feed, collectors, correlation)
2. React: Collector management (run, status, config)
3. Dashboard: Migrate remaining intelligence pages to API-first

### PRIORITY: P2

---

## N. Threat Actors

### CURRENT
- Backend: No threat actor model (only in processing modules: `threat_actor_profiler.py`, `threat_actor_engine.py`, etc.)
- Dashboard: `threat_actor_dashboard.py` (legacy SQLite)
- React: Nothing

### GAP
- No backend threat actor model or API
- No threat actor profiling service
- No campaign-actor-IOC linkage in backend

### REQUIRED
1. Backend: ThreatActor model, API (`/intel/threat-actors`), service
2. Link to campaigns, IOCs, cases
3. React: Threat actor profiles, campaigns, associated IOCs

### PRIORITY: P3 (requires new backend model)

---

## O. Campaign Intelligence

### CURRENT
- Backend: No campaign model (processing: `campaign_detector.py`)
- Dashboard: `campaign_dashboard.py` (legacy)
- React: Nothing

### GAP
- No backend campaign tracking
- No campaign-IOC-actor-case correlation in backend

### REQUIRED
1. Backend: Campaign model, API, correlation service
2. React: Campaign dashboard, timeline, associated entities

### PRIORITY: P3 (requires new backend model)

---

## P. Case Correlation

### CURRENT
- Backend: `IntelService.correlate_iocs()` — finds cases sharing IOCs
- Dashboard: `advanced_correlation_dashboard.py`, `intelligence_correlation_dashboard.py` (legacy)
- React: Nothing

### GAP
- No correlation API endpoint for frontend
- No relationship graph visualization
- No automated correlation alerts

### REQUIRED
1. API: `/intel/correlations` — cases linked by IOC, actor, campaign
2. React: Correlation graph (2D/3D), case linkage view
3. Alert rules for new correlations

### PRIORITY: P2

---

## Q. Alert Center

### CURRENT
- Backend: Full alert system (rules, evaluation, deduplication, status lifecycle, assignment, stats)
- Dashboard: `alert_center.py`, `alert_engine_dashboard.py` (API-first per migration tracker)
- React: Nothing

### GAP
- React: No alert center UI
- No real-time alert notifications
- No alert escalation workflow UI

### REQUIRED
1. React: Alert center (list, filter, acknowledge, resolve, dismiss, assign)
2. React: Real-time alert badge/notification
3. API: WebSocket/SSE for live alerts (or polling)

### PRIORITY: P1

---

## R. Reports

### CURRENT
- Backend: CSV reports (complaints, cases, IOCs), `/reports/` endpoints
- Dashboard: `report_center.py`, `report_generator.py`, `intelligence_report.py`, `ai_report_dashboard.py` (all legacy)
- React: Nothing

### GAP
- React: No report builder, no report history, no download
- No scheduled reports
- No PDF report generation in backend (only CSV)
- Dashboard report pages not migrated

### REQUIRED
1. Backend: PDF report generation (case report, intelligence report, executive summary)
2. Backend: Scheduled report jobs
3. React: Report builder, history, download, scheduling UI
4. Dashboard: Migrate report pages to API-first

### PRIORITY: P2

---

## S. Audit Trail

### CURRENT
- Backend: Tamper-evident audit logs (block hash chain), `/audit/` endpoints, chain verification
- Dashboard: `notification_center.py` (legacy), no audit viewer
- React: Nothing

### GAP
- React: No audit log viewer
- No audit chain verification UI
- Dashboard: No audit page migrated

### REQUIRED
1. React: Audit log viewer (search, filter, verify chain)
2. Dashboard: Migrate or deprecate

### PRIORITY: P2

---

## T. Notifications

### CURRENT
- Backend: Notification preferences on complaints (in_app, email), complaint updates
- Dashboard: `notification_center.py` (reads from SQLite)
- React: Nothing

### GAP
- No real-time notification system (WebSocket/SSE)
- No notification center UI
- No email/SMS delivery implementation
- No notification preferences management

### REQUIRED
1. Backend: Notification service, WebSocket/SSE endpoint, delivery channels
2. React: Notification bell, center, preferences
3. Dashboard: Migrate to API

### PRIORITY: P2

---

## U. Global Threat Monitoring

### CURRENT
- Backend: Threat feed model, `/threat-monitoring/feed`, `/threat-monitoring/feed/summary`
- Dashboard: 10+ threat monitoring pages (4 migrated to API, 6+ legacy)
- React: Nothing

### GAP
- React: No global threat monitoring dashboard
- No live threat map/globe
- No sector/geo risk visualization
- No attack category breakdown in React

### REQUIRED
1. React: Global threat dashboard (feed, map, stats, trends)
2. Backend: Aggregated threat statistics endpoints
3. Dashboard: Complete migration

### PRIORITY: P2

---

## V. Live Case Operations

### CURRENT
- Backend: Case KPIs (`/analytics/cases`), case listing, timeline
- Dashboard: `case_command_center.py` (API-first), `executive_situation_room.py` (API-first)
- React: Dashboard KPI cards only

### GAP
- No live case operations center in React
- No real-time case updates
- No critical case alerting
- No SLA/missed deadline tracking in UI

### REQUIRED
1. React: Live case operations dashboard (active, critical, overdue, SLA)
2. API: Real-time case updates (SSE/WebSocket or efficient polling)
3. Critical case alerts integration

### PRIORITY: P2

---

## W. React Frontend

### CURRENT
- 3 pages (Login, Dashboard, Cases)
- Basic routing, auth context, typed API client
- No UI library, no state management, no tests, no 3D

### GAP
- Missing all production pages (see Victim Portal, Case Management, etc.)
- No component library (buttons, forms, tables, modals, charts)
- No state management for complex pages
- No responsive design system
- No accessibility (ARIA, keyboard nav)
- No testing (unit, integration, e2e)
- No 3D visualization stack
- No internationalization
- No error boundaries, loading states, empty states consistency

### REQUIRED
1. Choose and integrate: Tailwind CSS + Headless UI / Radix UI / shadcn-ui
2. State management: Zustand or React Query (already have API client)
3. Component library: Build or adopt
4. Charts: Recharts or Chart.js
5. 3D: Three.js + React Three Fiber (for specific visualizations only)
6. Testing: Vitest + React Testing Library + Playwright
7. Accessibility audit and fixes
8. Responsive layouts for all pages

### PRIORITY: P1 (foundation for all React work)

---

## X. 3D Visualization

### CURRENT
- None in React
- Dashboard: Plotly 3D charts in some pages (not immersive)
- Processing: `graph_builder.py` (networkx) for link analysis

### GAP
- No 3D infrastructure
- No WebGL/Three.js setup
- No identified operational 3D use cases with designs

### REQUIRED
1. Evaluate operational value: Global Threat Globe, Case Relationship Graph, IOC Network Graph
2. If justified: Add Three.js + React Three Fiber
3. Implement with 2D fallback, accessibility, performance budgets
4. Lazy-load 3D components

### PRIORITY: P3 (only where operational value proven)

---

## Y. Security

### CURRENT
- Backend: Strong (see Security Status in AUDIT)
- Dashboard: Legacy auth, unsafe_allow_html in login, dual code paths
- React: Basic auth, no CSP, no security headers control

### GAP
- Production secrets management (no rotation, dev values in .env)
- DB_SSL=disable in development (must be require in prod)
- CSP uses 'unsafe-inline' (no nonce)
- No automated dependency scanning (pip-audit, npm audit) in CI
- No secrets detection in CI
- React: No security headers, no CSP control
- Dashboard: XSS risk via `unsafe_allow_html=True`

### REQUIRED
1. Production `.env.example` with all required vars, no defaults
2. CI: pip-audit, npm audit, secrets scan (trufflehog/gitleaks)
3. CSP: Implement nonce-based CSP, remove unsafe-inline
4. DB_SSL=require enforcement in production config
5. Secrets rotation documentation
6. Dashboard: Remove unsafe_allow_html, migrate to API-first

### PRIORITY: P0 (Critical for production deployment)

---

## Z. Deployment

### CURRENT
- No Dockerfile, no docker-compose
- No production environment template
- CI workflow defined (`.github/workflows/ci.yml`) but not verified
- PostgreSQL running locally (no container orchestration)
- No health checks beyond `/health`
- No logging aggregation
- No metrics export verification

### GAP
- No containerization
- No Kubernetes/ECS/Render/Fly.io deployment configs
- No production database setup (managed PG, backups, PITR)
- No secret management (Vault, AWS Secrets Manager, etc.)
- No CDN/static asset strategy for React
- No reverse proxy config (nginx/Traefik)
- No backup/restore procedures documented
- No disaster recovery plan

### REQUIRED
1. Dockerfile (multi-stage) for backend, frontend, dashboard
2. docker-compose.yml for local dev + production profile
3. Production deployment docs (chosen platform)
4. Managed PostgreSQL setup (RDS/Cloud SQL/Neon)
5. Secret management integration
6. nginx/Traefik config for TLS termination
7. Health checks, readiness/liveness probes
8. Backup/restore runbooks
9. CI/CD pipeline verification

### PRIORITY: P1 (blocker for production deployment)

---

## Summary: Priority Breakdown

| Priority | Count | Areas |
|----------|-------|-------|
| P0 | 4 | Authentication (victim registration), Victim Registration, Security (secrets/CSP), Deployment (containerization) |
| P1 | 7 | Victim Portal, RBAC (frontend), Officer Management, Complaint Management, Alert Center, React Foundation, Case Management |
| P2 | 10 | Officer Assignment, Investigation, Evidence, Chain of Custody, IOC, Threat Intelligence, Correlation, Reports, Audit, Notifications, Global Monitoring, Live Operations |
| P3 | 3 | Threat Actors, Campaigns, 3D Visualization |

**Total Gaps Identified: 24 major areas**