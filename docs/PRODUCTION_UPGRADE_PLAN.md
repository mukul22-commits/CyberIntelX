# CyberIntelX Production Upgrade Plan

## Overview

This plan transforms CyberIntelX from a working dual-architecture prototype into a production-grade Cyber Crime Intelligence & Digital Investigation Platform. Based on the audit, gap analysis, migration matrix, and security remediation documents.

**Target Architecture:**
```
                    CYBERINTELX
                         │
              Modern React Web UI (Primary)
                         │
                  Secure API Layer
                         │
                     FastAPI
                         │
              ┌──────────┼──────────┐
              │          │          │
         PostgreSQL   Intelligence Workers
                         │
                  External Intel Sources
```

**Current State:** Streamlit (primary) + FastAPI + React (minimal) + PostgreSQL + Legacy SQLite
**Target State:** React (primary) + FastAPI + PostgreSQL, Streamlit deprecated

---

## Phase 0: Foundation & Security (Weeks 1-2) — P0 Blockers

### 0.1 Security Hardening (from PRODUCTION_SECURITY_REMEDIATION.md)
- [ ] Generate production `SECRET_KEY` (512-bit), remove dev value
- [ ] Generate production `ADMIN_PASSWORD` (16+ chars), enforce change on first login
- [ ] Set `DB_SSL=require` for production, validate on startup
- [ ] Implement custom email validator (allow `.local` only in dev)
- [ ] Add CSP nonce support, remove `'unsafe-inline'`
- [ ] Configure Redis for rate limiting (`RATE_LIMIT_STORAGE`)
- [ ] Verify CI: pip-audit, npm audit, secrets scanning (trufflehog)
- [ ] Fix Dashboard XSS: remove all `unsafe_allow_html=True`
- [ ] Migrate all file uploads to backend API
- [ ] Production CORS validation (no localhost/wildcards)
- [ ] Add missing security headers (Permissions-Policy, COOP, CORP)

### 0.2 Infrastructure Preparation
- [ ] Provision managed PostgreSQL (encryption, backup, PITR)
- [ ] Provision managed Redis (TLS, clustering)
- [ ] Configure TLS termination (ALB/Cloudflare/Traefik)
- [ ] Set up log aggregation (CloudWatch/Loki/Datadog)
- [ ] Set up metrics (Prometheus/Grafana)
- [ ] Create production `.env.example` with all required vars
- [ ] Document secret rotation procedure

### 0.3 Backend Verification
- [ ] Run all 228 backend tests against PostgreSQL
- [ ] Verify Alembic migrations apply cleanly to fresh PG
- [ ] Verify `migrate_legacy.py` idempotent on test data
- [ ] Load test API endpoints (target: <200ms p95)

---

## Phase 1: Victim Flow & Authentication (Weeks 3-4) — P0/P1

### 1.1 Backend API Extensions
- [ ] `POST /api/v1/auth/register` — Victim registration with validation
- [ ] `POST /api/v1/auth/forgot-password` — Email reset initiation
- [ ] `POST /api/v1/auth/reset-password` — Token-based reset
- [ ] `POST /api/v1/auth/verify-email` — Email verification
- [ ] Add `victim` role to RBAC with minimal permissions
- [ ] Add `must_change_password` flag to `Credential` model

### 1.2 React Frontend Foundation
- [ ] Choose and integrate UI library: **Tailwind CSS + Radix UI (shadcn-ui)**
- [ ] Set up state management: **TanStack Query (React Query)** for server state, **Zustand** for client state
- [ ] Add component library: Button, Input, Select, Table, Modal, Toast, Avatar, Badge, Card, Tabs, Tooltip
- [ ] Add charts: **Recharts**
- [ ] Add forms: **React Hook Form + Zod** validation
- [ ] Set up testing: **Vitest + React Testing Library + Playwright**
- [ ] Configure ESLint + Prettier + TypeScript strict mode
- [ ] Add error boundaries, loading skeletons, empty states

### 1.3 React Authentication & Victim Portal
- [ ] `/login` page (parity with Streamlit, MFA support)
- [ ] `/register` page — victim registration with validation
- [ ] `/forgot-password`, `/reset-password` pages
- [ ] `/verify-email` page
- [ ] Auth context with role-based routing
- [ ] Protected route wrapper with role checks
- [ ] Victim dashboard: `/victim` — My Complaints, Submit Complaint, Track Complaint, Profile, Notifications
- [ ] Complaint submission with evidence upload (drag-drop, progress)
- [ ] Complaint tracking by reference number
- [ ] Real-time status updates (polling 30s)

### 1.4 Dashboard Migration (Victim Pages)
- [ ] `victim_registration.py` → API-first
- [ ] `complaint_form.py` → Complete API migration (evidence upload via client)
- [ ] `victim_dashboard.py`, `my_complaints.py`, `track_complaint.py` → API-first
- [ ] Verify legacy fallback works during transition

---

## Phase 2: Core Operations — Officer/Admin (Weeks 5-7) — P1

### 2.1 Backend API Extensions
- [ ] `GET /admin/officers` — Extended officer listing with workload, specialization, availability
- [ ] Officer profile fields: rank, department, unit, specialization, station, badge_number
- [ ] Assignment rationale in response (why this officer recommended)
- [ ] Case correlation endpoint: `GET /intel/correlations`

### 2.2 React Core Pages
- [ ] Admin layout with role-based navigation
- [ ] **Officer Management**: CRUD, workload view, specialization filter, availability toggle
- [ ] **Case Command Center**: Active cases, critical cases, new complaints, assignments, SLA tracking
- [ ] **Case Detail Workspace** (tabs):
  - Overview (info, victim, officer, risk, status)
  - Timeline (unified: case status, complaint updates, evidence custody, notes)
  - Evidence (list, upload, download, verify hash, custody chain, access log)
  - IOCs (linked IOCs, enrichment, reputation)
  - Threat Intelligence (correlated intel, actors, campaigns)
  - Notes (internal/public, author, timestamps)
  - Assignments (history, reassignment with reason)
  - Audit (case-level audit trail)
- [ ] **Officer Assignment Workspace**: Recommendations with rationale, workload heatmap, specialization match
- [ ] **Complaint Management (Officer)**: List, filter, status update, assign, notes, evidence, timeline
- [ ] **Alert Center**: List, filter, acknowledge, resolve, dismiss, assign, real-time badge
- [ ] **Analytics Dashboard**: KPI cards, charts (complaints, cases, IOCs, officers), drill-down

### 2.3 Dashboard Migration (Core Pages)
- [ ] `officer_portal.py` → Already API-first, verify completeness
- [ ] `investigation_panel.py` → Already API-first, verify 7 tabs
- [ ] `officer_management.py` → Already API-first
- [ ] `case_command_center.py` → Already API-first
- [ ] `officer_assignment_dashboard.py`, `case_assignment_dashboard.py` → Already API-first
- [ ] `complaint_analytics.py` → Already API-first
- [ ] `timeline_dashboard.py` → Already API-first
- [ ] `alert_center.py`, `alert_engine_dashboard.py` → Already API-first
- [ ] `executive_dashboard.py`, `executive_situation_room.py` → Already API-first
- [ ] `threat_monitoring_dashboard.py`, `live_threat_feed.py`, `threat_wall.py`, `cyber_fusion_v2.py` → Already API-first

---

## Phase 3: Evidence, Intelligence & Threat Monitoring (Weeks 8-10) — P2

### 3.1 Backend API Extensions
- [ ] `GET /evidence/verify-chain` — Custody chain integrity verification
- [ ] Bulk evidence operations (if needed)
- [ ] Threat intelligence aggregations: `/analytics/heatmap`, `/analytics/threat-trends`, `/analytics/sector-risk`, `/analytics/daily-brief`, `/analytics/national-threat`
- [ ] Collector management: status, config, manual run, scheduling

### 3.2 React Evidence & Custody
- [ ] Evidence tab in case detail (complete)
- [ ] Standalone **Evidence Repository**: Search, filter, bulk actions
- [ ] **Chain of Custody Viewer**: Timeline, transfers, access log, verification report (PDF)
- [ ] Transfer initiation workflow (select recipient, reason, digital signature)
- [ ] Evidence sealing workflow with audit

### 3.3 React Intelligence & Threat Monitoring
- [ ] **Threat Intelligence Dashboard**: Live feed, collector status, correlation view
- [ ] **IOC Management**: List, search, create, enrich, reputation, linked cases
- [ ] **Global Threat Monitor**: Feed, 2D map (Leaflet/Mapbox), statistics, trends
- [ ] **Collector Management UI**: Run, configure, view history, health
- [ ] **Daily Brief Generator**: Scheduled reports, email delivery

### 3.4 Dashboard Migration (Intelligence Pages)
- [ ] `chain_of_custody_dashboard.py` → Already API-first
- [ ] `officer_workload_dashboard.py`, `officer_analytics.py`, `officer_performance.py` → API-first
- [ ] `case_timeline_dashboard.py` → API-first
- [ ] `investigator_workspace.py` → API-first
- [ ] `verification_dashboard.py` → API-first
- [ ] `intelligence_score_dashboard.py`, `intelligence_correlation_dashboard.py` → API-first
- [ ] `threat_score_dashboard.py`, `vulnerability_intelligence.py`, `vulnerability_dashboard.py` → API-first
- [ ] `active_incident_center.py` → API-first
- [ ] `threat_trend_dashboard.py`, `sector_risk_dashboard.py`, `daily_brief_dashboard.py` → API-first
- [ ] `advanced_correlation_dashboard.py`, `incident_intelligence_dashboard.py` → API-first
- [ ] `case_intelligence_dashboard.py`, `case_prioritization_dashboard.py` → API-first
- [ ] `report_center.py`, `report_generator.py`, `export_complaints.py`, `intelligence_report.py` → API-first

---

## Phase 4: Specialized Intelligence (Weeks 11-13) — P2/P3

### 4.1 Backend New Models & APIs (Required for Missing Pages)
- [ ] **ThreatActor model** + API: `/intel/threat-actors` (CRUD, campaigns, IOCs, cases)
- [ ] **Campaign model** + API: `/intel/campaigns` (timeline, actors, IOCs, cases)
- [ ] **Entity Resolution** service + API: `/intel/entity-resolution`
- [ ] **Link Analysis** service + API: `/intel/link-analysis`
- [ ] **Threat Forecast** service + API: `/intel/forecast`
- [ ] **MITRE ATT&CK** mapping + API: `/intel/mitre`
- [ ] **Fraud Prediction** model + API: `/analytics/fraud-prediction`
- [ ] **Fraud Rings** detection + API: `/analytics/fraud-rings`
- [ ] **Threat Clusters** + API: `/intel/clusters`
- [ ] **WHOIS/GeoIP/Domain/Email** lookup APIs (wrapper services)

### 4.2 React Specialized Pages
- [ ] **Threat Actor Profiles**: Details, aliases, campaigns, IOCs, targeted sectors, confidence
- [ ] **Campaign Dashboard**: Timeline, actors, infrastructure, victims, cases
- [ ] **Link Analysis Graph**: Interactive network (2D/3D), drill-down
- [ ] **Entity Resolution**: Merged entities, confidence, manual review
- [ ] **Threat Forecast**: Predicted trends, confidence intervals
- [ ] **MITRE ATT&CK Navigator**: Technique mapping, case linkage
- [ ] **Fraud Ring Visualization**: Network graph, money flow

### 4.3 3D Visualization (Operational Only)
- [ ] **Evaluate operational value** for each:
  1. Global Threat Globe (attack origin/destination, severity, time)
  2. Case Relationship Graph (suspects, victims, IPs, domains, evidence)
  3. IOC Network Graph (IOC → IOC → Infrastructure → Actor)
- [ ] If justified: Add **Three.js + React Three Fiber** (lazy-loaded)
- [ ] Implement with: 2D fallback, accessibility, performance budget (<100ms load)
- [ ] **Do not build** if 2D table/list provides equal operational value

---

## Phase 5: Reporting, Notifications & Audit (Weeks 14-15) — P2

### 5.1 Backend Extensions
- [ ] PDF report generation (case report, intelligence report, executive summary)
- [ ] Scheduled reports (cron-style, configurable recipients)
- [ ] Notification service: WebSocket/SSE for real-time, email/SMS delivery
- [ ] Notification preferences API
- [ ] Audit chain verification scheduled job + alerting

### 5.2 React Pages
- [ ] **Report Builder**: Template selection, parameters, preview, generate, schedule
- [ ] **Report History**: List, download, status, audit
- [ ] **Notification Center**: Real-time bell, center page, preferences
- [ ] **Audit Log Viewer**: Search, filter, verify chain, export

---

## Phase 6: Legacy Cleanup & Deployment (Weeks 16-17) — P1

### 6.1 Dashboard Legacy Removal
- [ ] Remove all direct `sqlite3.connect()` calls from dashboard
- [ ] Remove all `processing/*` imports from dashboard
- [ ] Remove `_use_api()` toggles — all pages API-only
- [ ] Remove `MIGRATION_MODE` logic
- [ ] Archive `database/*.db` files to `backups/archive/`
- [ ] Remove unused `dashboard/pages/` modules
- [ ] Update `dashboard/app.py` to only render API-first pages

### 6.2 Processing Module Cleanup
- [ ] Remove `processing/` modules that duplicate backend services (see migration matrix)
- [ ] Keep only: collectors (if writing to API), unique utilities not in backend
- [ ] Update `setup_project.py` to not create SQLite databases

### 6.3 Containerization & Deployment
- [ ] **Backend Dockerfile**: Multi-stage, non-root, distroless/base
- [ ] **Frontend Dockerfile**: Multi-stage (build → nginx static)
- [ ] **Dashboard Dockerfile** (if retained for transition)
- [ ] **docker-compose.yml**: Local dev (backend, frontend, postgres, redis)
- [ ] **docker-compose.prod.yml**: Production profile
- [ ] **Kubernetes/ECS/Render manifests** (chosen platform)
- [ ] CI/CD pipeline: Build → Test → Security Scan → Deploy staging → Deploy prod
- [ ] Health checks: `/health`, `/metrics`, DB connectivity, Redis connectivity
- [ ] Rollback procedure documented and tested

### 6.4 Documentation
- [ ] Update `README.md` with production architecture
- [ ] Update `ARCHITECTURE.md` with final state
- [ ] Create `docs/DEPLOYMENT.md` with platform-specific instructions
- [ ] Create `docs/OPERATIONS.md` with runbooks
- [ ] Create `docs/SECURITY_ARCHITECTURE.md` with security model
- [ ] Create `docs/THREAT_INTELLIGENCE.md` with intel pipeline docs
- [ ] Create `docs/FRONTEND_ARCHITECTURE.md` with React architecture decisions

---

## Phase 7: Testing & Validation (Week 18) — All Priorities

### 7.1 Automated Testing
- [ ] Backend: 228+ tests passing on PostgreSQL
- [ ] Frontend: Unit tests (Vitest) >80% coverage on components
- [ ] Frontend: Integration tests (Playwright) for critical flows
- [ ] E2E: Victim registration → complaint → officer review → case → evidence → report
- [ ] E2E: Officer login → assignment → investigation → evidence → custody → report
- [ ] E2E: Admin → officer management → user creation → role assignment
- [ ] Migration tests: Legacy → PG idempotent, checksums match

### 7.2 Security Testing
- [ ] OWASP ZAP scan against staging
- [ ] Dependency scan (pip-audit, npm audit) clean
- [ ] Secrets scan (trufflehog) clean
- [ ] CSP evaluation (no violations)
- [ ] Rate limiting test (distributed)
- [ ] File upload malicious file test (EICAR)
- [ ] SQL injection test (automated)
- [ ] XSS test (reflected, stored)

### 7.3 Performance Testing
- [ ] API load test: 100 concurrent users, <200ms p95
- [ ] Frontend load: <3s FCP, <5s TTI
- [ ] Database query analysis: No N+1, proper indexes
- [ ] 3D visualization (if built): <100ms load, 60fps interaction

### 7.4 Accessibility Audit
- [ ] WCAG 2.1 AA compliance
- [ ] Keyboard navigation all pages
- [ ] Screen reader testing (NVDA/VoiceOver)
- [ ] Color contrast ratios
- [ ] Focus indicators visible
- [ ] Reduced motion respected

---

## Rollback Strategy

### Per-Workflow Rollback (During Migration)
1. Each workflow migrates behind `MIGRATION_MODE` flag
2. On failure: Flip flag back, zero data loss (writes go to both during transition)
3. Tag each workflow: `phase1-victim-flow`, `phase2-core-ops`, etc.

### Full Rollback (Post-Migration)
1. **Database**: Restore PostgreSQL from PITR backup (pre-migration snapshot)
2. **Application**: Deploy previous Docker image tag
3. **DNS**: Switch back to previous load balancer target
4. **Verification**: Smoke tests on critical paths

### Archive Preservation
- Original SQLite `.db` files kept in `backups/archive/` for 90 days
- `legacy_migration_ledger` table preserves ID mappings
- Migration scripts versioned in git

---

## Success Criteria (Definition of Done)

### UI/UX
- [ ] Streamlit no longer primary production UI
- [ ] React frontend operational with all production pages
- [ ] Professional command-center UX (dark theme, high density, keyboard-friendly)
- [ ] 3D visualizations (if built) work with 2D fallback
- [ ] Mobile responsive (tablet breakpoint minimum)

### Authentication & Authorization
- [ ] Victim registration + login works via API
- [ ] Admin/officer login works via API
- [ ] RBAC enforced server-side on every endpoint
- [ ] Victim cannot access any internal data
- [ ] MFA enrollment/verification works
- [ ] Password reset flow works

### Case & Complaint Management
- [ ] Real cases from PostgreSQL
- [ ] Complaints submitted, tracked, managed
- [ ] Officer assignment with rationale
- [ ] Investigation workflow complete
- [ ] Timeline unified across entities

### Evidence & Custody
- [ ] Upload/download with SHA-256 verification
- [ ] Chain of custody tracked, transferable, sealable
- [ ] Access logging with DENIED on mismatch
- [ ] Integrity verification on download

### Threat Intelligence
- [ ] Real threat feeds ingested (RSS, NVD, CISA, VT)
- [ ] Source, timestamp, freshness, confidence visible
- [ ] IOC management with enrichment/reputation
- [ ] Case correlation via shared IOCs
- [ ] Global threat monitoring with real data

### Admin Operations
- [ ] Live dashboard with real data (no hardcoded values)
- [ ] Officer management with workload
- [ ] Alert center with real alerts
- [ ] Report generation from real data
- [ ] Audit trail tamper-evident

### Security
- [ ] All P0/P1 security findings remediated
- [ ] Production secrets managed externally
- [ ] CSP nonce-based, no unsafe-inline
- [ ] Rate limiting distributed (Redis)
- [ ] Dependency scanning automated

### Deployment
- [ ] Docker images build and run
- [ ] CI/CD pipeline executes successfully
- [ ] Health checks pass
- [ ] Backup/restore tested
- [ ] Rollback tested

---

## Resource Estimates

| Phase | Backend Dev | Frontend Dev | DevOps/QA | Duration |
|-------|-------------|--------------|-----------|----------|
| 0: Foundation | 1 | 0 | 1 | 2 weeks |
| 1: Victim Flow | 1 | 2 | 0.5 | 2 weeks |
| 2: Core Ops | 1 | 2 | 0.5 | 3 weeks |
| 3: Evidence/Intel | 1 | 2 | 0.5 | 3 weeks |
| 4: Specialized | 1.5 | 1.5 | 0 | 3 weeks |
| 5: Reports/Notify | 1 | 1 | 0.5 | 2 weeks |
| 6: Cleanup/Deploy | 0.5 | 0.5 | 1.5 | 2 weeks |
| 7: Testing | 0.5 | 0.5 | 1 | 1 week |
| **Total** | **~7.5** | **~9.5** | **~4.5** | **~18 weeks** |

**Note**: Can parallelize frontend/backend within phases. 2 frontend devs recommended for Phases 1-3.

---

## Risk Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| React scope creep | High | High | Strict phase gates, no new features until phase complete |
| 3D performance issues | Medium | Medium | Build 2D first, 3D as progressive enhancement |
| Legacy migration data loss | Low | Critical | Dual-write during transition, checksum verification |
| External intel feed failures | High | Medium | Circuit breakers, stale indicators, graceful degradation |
| Team bandwidth | Medium | High | Prioritize P0/P1, defer P3 to post-launch |
| PostgreSQL migration issues | Low | Critical | Test on staging first, PITR backup ready |

---

## Immediate Next Steps (This Week)

1. [ ] **Commit current working tree** — tag `phase4-complete`
2. [ ] **Create production `.env.example`** with all required variables
3. [ ] **Generate production secrets** (SECRET_KEY, ADMIN_PASSWORD, VT_API_KEY, etc.)
4. [ ] **Verify CI pipeline** executes all checks (pytest, pip-audit, npm build, npm audit)
5. [ ] **Begin Phase 0.1 security fixes** — start with SECRET_KEY, DB_SSL, ADMIN_PASSWORD
6. [ ] **Set up React project scaffolding** with chosen stack (Tailwind + Radix + Query + Zustand)
7. [ ] **Schedule weekly sync** to track phase gates

---

## Document References

- `docs/PRODUCTION_AUDIT.md` — Current state baseline
- `docs/PRODUCTION_GAP_ANALYSIS.md` — Detailed gaps by domain
- `docs/STREAMLIT_MIGRATION_MATRIX.md` — Page-by-page migration status
- `docs/PRODUCTION_SECURITY_REMEDIATION.md` — Security findings and fixes
- `docs/PHASE_05_DASHBOARD_MIGRATION.md` — Existing migration tracker
- `docs/PHASE_05_MIGRATION_READINESS.md` — Phase 5 technical details