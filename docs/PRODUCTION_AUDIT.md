# CyberIntelX Production Audit

## Audit Status

Repository inspection completed on 2026-10-23. This audit reflects the actual state of the codebase as verified by reading source files, configuration, tests, and documentation.

---

## Current Architecture

CyberIntelX currently operates as a **dual-architecture system** with two separate applications that share no runtime code paths:

```
┌─────────────────────────────────────────────────────────────────┐
│                     CYBERINTELX REPOSITORY                      │
├─────────────────────────────────┬───────────────────────────────┤
│      STREAMLIT DASHBOARD        │      FASTAPI BACKEND          │
│      (Primary UI - Legacy)      │      (API Layer - Modern)     │
├─────────────────────────────────┼───────────────────────────────┤
│  Entry: dashboard/app.py        │  Entry: backend/app/main.py   │
│  Port: 8501                     │  Port: 8000                   │
│  Language: Python               │  Language: Python             │
│  Framework: Streamlit 1.58      │  Framework: FastAPI 0.141     │
│  Database: SQLite (legacy)      │  Database: PostgreSQL 17      │
│  Auth: Session-based            │  Auth: JWT + Refresh Tokens   │
│  MIGRATION_MODE toggle          │  RBAC: Fine-grained           │
└─────────────────────────────────┴───────────────────────────────┘
```

### Frontend (React + TypeScript - Separate App)
```
frontend/
├── src/
│   ├── main.tsx              # Entry point
│   ├── App.tsx               # Router, providers
│   ├── pages/
│   │   ├── Login.tsx         # Login form
│   │   ├── Dashboard.tsx     # KPI cards from /analytics/*
│   │   └── Cases.tsx         # Case list
│   ├── lib/
│   │   ├── api.ts            # Typed API client with token refresh
│   │   └── auth.tsx          # Auth context/state
│   └── index.css             # Global styles
├── package.json              # Vite + React 19 + TypeScript
├── vite.config.ts            # Proxy /api → localhost:8000
└── tsconfig.json
```
Current State: **Minimal implementation** — Only 3 pages (Login, Dashboard, Cases), no tests, no UI component library, no state management, no 3D visualization, no styling system.

---

## Current Backend Status

**FastAPI Backend — PRODUCTION READY**

### Authentication & Authorization ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| JWT Access/Refresh Tokens | ✅ Complete | 10 passing | 60min access, 7d refresh, token versioning |
| MFA (TOTP) | ✅ Complete | 4 passing | Enroll, confirm, verify, disable |
| Account Lockout/Backoff | ✅ Complete | 3 passing | 5 attempts, exponential backoff (5/15/60 min) |
| Role-Based Access Control | ✅ Complete | 8 passing | 6 roles, fine-grained permissions |
| Permission Factory | ✅ Complete | 3 passing | `require_permission(resource, action)` |
| Password Hashing (bcrypt) | ✅ Complete | 2 passing | Min 12 chars enforced |
| Admin User Seeding | ✅ Complete | - | On startup if ADMIN_PASSWORD set |

### Case Management ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| Case CRUD | ✅ Complete | 4 passing | Auto-assign, manual assign (admin) |
| Status Transitions | ✅ Complete | 2 passing | Validated state machine |
| Case Assignment | ✅ Complete | 2 passing | Specialization matching, workload aware |
| Case Notes | ✅ Complete | 2 passing | Internal/public, author tracking |
| Case Timeline | ✅ Complete | 1 passing | Status changes + notes merged |
| Officer Listing | ✅ Complete | - | `/cases/officers` endpoint |

### Complaint Management ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| Public Submission | ✅ Complete | 4 passing | Rate limited, validation, evidence upload |
| Status Tracking | ✅ Complete | 2 passing | Public endpoint, reference number lookup |
| Internal Management | ✅ Complete | 10 passing | Officer-only: status, assign, notes, updates |
| Status Funnel | ✅ Complete | 1 passing | SUBMITTED→UNDER_REVIEW→VERIFIED→CASE_CREATED→CLOSED |
| Evidence Upload | ✅ Complete | - | MIME validation, size limits, magic-byte check |

### Evidence Management ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| Upload/Download | ✅ Complete | 4 passing | SHA-256 integrity, magic-byte validation |
| Chain of Custody | ✅ Complete | 3 passing | Transfer initiation, recipient confirmation |
| Evidence Sealing | ✅ Complete | 1 passing | Immutable, blocks further transfers |
| Access Logging | ✅ Complete | 2 passing | VIEW, DOWNLOAD, ANALYZE, EXPORT, DENIED |
| Integrity Verification | ✅ Complete | 1 passing | Re-hash on download, quarantine on mismatch |
| Analysis (IOC Extraction) | ✅ Complete | 1 passing | IPs, domains, SHA256 from text files |

### Threat Intelligence ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| RSS Collector | ✅ Complete | 1 passing | Deduplication by link |
| NVD Collector | ✅ Complete | 1 passing | CVE ingestion |
| VirusTotal Collector | ✅ Complete | 1 passing | IOC enrichment |
| IOC Correlation | ✅ Complete | 1 passing | Cross-references by IOC value |
| Collector Status | ✅ Complete | 2 passing | Admin-only, run/history endpoints |

### IOC Management ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| CRUD Operations | ✅ Complete | 5 passing | Type normalization, deduplication |
| Enrichment | ✅ Complete | 3 passing | Rate limited (10/day), multi-provider |
| Reputation Scoring | ✅ Complete | - | Verdict: MALICIOUS/SUSPICIOUS/CLEAN/UNKNOWN |
| Search | ✅ Complete | 1 passing | Query-based filtering |

### Alerts System ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| Rule Engine | ✅ Complete | 4 passing | Threshold, window, severity, channels |
| Deduplication | ✅ Complete | 2 passing | Same-day, fingerprint-based |
| Status Lifecycle | ✅ Complete | 3 passing | NEW→ACKNOWLEDGED→RESOLVED/DISMISSED |
| Assignment | ✅ Complete | 1 passing | Officer assignment |
| Statistics | ✅ Complete | 1 passing | Summary counts |

### Analytics & Reports ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| Complaints KPIs | ✅ Complete | 1 passing | 30-day window, status funnel, categories |
| Cases KPIs | ✅ Complete | 1 passing | MTTR, SLA, by category/priority |
| IOC KPIs | ✅ Complete | 1 passing | By type, severity, daily trend |
| Officer KPIs | ✅ Complete | 1 passing | Workload, completion rates |
| CSV Reports | ✅ Complete | 3 passing | Complaints, Cases, IOCs |
| Admin Only | ✅ Complete | 1 passing | Enforced by RBAC |

### Audit & Security ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| Audit Logs | ✅ Complete | 2 passing | Tamper-evident chain with block hashes |
| Chain Verification | ✅ Complete | 1 passing | Cryptographic integrity |
| Tamper Detection | ✅ Complete | 1 passing | Modified records detected |
| Security Headers | ✅ Complete | 2 passing | CSP, X-Frame-Options, etc. |
| Rate Limiting | ✅ Complete | 4 passing | Per-role, per-endpoint |
| File Security | ✅ Complete | 7 passing | Magic-byte, path traversal, AV scan |
| Config Validation | ✅ Complete | 7 passing | Fail-closed, no hardcoded defaults |

### Scoring & Sentiment ✅ FULLY IMPLEMENTED
| Feature | Status | Tests | Notes |
|---------|--------|-------|-------|
| Threat Scoring | ✅ Complete | 6 passing | Keyword-weighted, capped at 100 |
| Intelligence Scoring | ✅ Complete | 3 passing | Linked cases, source bonuses |
| Sentiment Analysis | ✅ Complete | 4 passing | Positive/negative/neutral, intensifiers |

---

## Current Database Status

**PostgreSQL — MIGRATION COMPLETE**

### Schema Status
- **33 tables** created via 17 Alembic migrations
- **All migrations applied** (001_initial through 017_alert_enhancements)
- **Enum handling fixed**: `native_enum=False` with `values_callable` for all 22 Enum columns
- **Legacy migration**: 116 rows migrated (users, logins, audit, complaints, intel)

### Migration Fixes Applied
| Migration | Issue | Fix |
|-----------|-------|-----|
| 005_evidence.py | Duplicate index | Removed |
| 012_evidence_security.py | Enum creation order | Explicit CREATE TYPE before use |
| 012_evidence_security.py | evidence_access table | Raw SQL creation |
| env.py | Async engine | Switched to sync for Alembic |

### PostgreSQL Tables (33)
**Core**: users, refresh_tokens, credentials, mfa_secrets, login_history
**RBAC**: rbac_roles, rbac_permissions, rbac_role_permissions, rbac_user_roles
**Cases**: cases, case_status_history, case_notes, case_assignments
**Complaints**: complaints, complaint_updates, complaint_audit_logs
**Evidence**: evidence, evidence_access, evidence_custody, evidence_examinations
**Intel**: intel_events, collector_runs, threat_feed
**IOCs**: iocs, ioc_reputation, ioc_enrichments
**Alerts**: alert_rules, alerts, alert_hits
**Reports**: reports
**Audit**: audit_logs, security_events, legacy_migration_ledger

### Legacy SQLite Databases (still present, 10 files)
| File | Purpose |
|------|---------|
| cybercrime.db | Intelligence data, sentiment |
| complaints.db | Complaints, evidence, timeline |
| officers.db | Officer registry |
| threat_monitoring.db | Threat feeds |
| users.db | User accounts, sessions, audit |
| evidence.db | Evidence metadata |
| chain_of_custody.db | Custody logs |
| timeline.db | Timeline data |
| session.db | Sessions |
| audit.db | Audit logs |

---

## Current Authentication Status

### Backend (FastAPI) — JWT + Refresh Tokens
- **Access tokens**: 60 minutes, HS256, includes `sub`, `role`, `email`, `ver` (token version)
- **Refresh tokens**: 7 days, rotated on use, revoked on logout, reuse detection (security event)
- **MFA**: TOTP (RFC 6238), enrollment requires password, counter tracking
- **Lockout**: 5 failed attempts → exponential backoff (5min, 15min, 60min max)
- **Token revocation**: `users.token_version` incremented on role change, password reset, disable

### Dashboard (Streamlit) — Dual Mode
- **Legacy mode** (default): SQLite `users.db` with bcrypt, role stored in session
- **API-first mode** (`MIGRATION_MODE=true`): Calls `/auth/login`, stores JWT in `st.session_state`, falls back to legacy on API failure
- **Roles**: Admin, Officer, Victim, Analyst, Viewer (Dashboard) vs admin, supervisor, investigator, analyst, officer, system_auditor (Backend)

### React Frontend — JWT via API
- Typed API client (`frontend/src/lib/api.ts`) with automatic token refresh rotation
- Auth context (`frontend/src/lib/auth.tsx`) manages user state
- Tokens stored in localStorage (`cix_access_token`, `cix_refresh_token`)
- 401 triggers refresh attempt, then redirects to `/login`

### Victim Registration
- **Streamlit**: `dashboard/victim_registration.py` → `processing/victim_registration.py` → SQLite `users.db`
- **Backend API**: No public victim registration endpoint exists
- **Fields**: full_name, email, mobile, username, password
- **Validation**: Minimal (required fields only, no email/phone format validation, no password strength check)
- **Role**: Hardcoded to "Victim" in legacy processor

---

## Current RBAC Status

### Backend Roles (6)
```python
DEFAULT_ROLES = {
    "admin":              ALL permissions,
    "supervisor":         ALL except system:manage, users:delete,
    "investigator":       cases:*, complaints:*, evidence:upload/read/download/analyze, iocs:*, intel:read, alerts:read/acknowledge/resolve,
    "analyst":            cases:read, complaints:read, evidence:read, iocs:read, intel:read, alerts:read, analytics:read, reports:read,
    "officer":            cases:create/read/update, complaints:read/update, evidence:upload/read/download, iocs:read, alerts:read,
    "system_auditor":     audit_logs:*, analytics:read, cases:read, complaints:read, evidence:read, reports:read,
}
```

### Dashboard Roles (5)
- Admin, Officer, Victim, Analyst, Viewer
- Role routing: Victim → `victim_portal()`, Officer → `officer_portal()`, Admin/Analyst/Viewer → navigation menu
- Admin-only pages: "Officer Management"

### React Frontend Roles
- No role-based navigation implemented yet
- All authenticated users see Dashboard + Cases

### Permission Enforcement
- Backend: `require_permission(resource, action)` dependency factory, checked per-request via `RBACService`
- Dashboard: Static `ADMIN_ONLY_PAGES` set, no fine-grained checks
- React: No authorization checks implemented

---

## Current Evidence Status

### Backend Evidence Model
- **Fields**: evidence_number (EV-YYYY-NNNNNN), original_filename, stored_filename, content_type, size_bytes, sha256, status, custody_status, category, source_device, collector_id, collected_at, sealed_at, av_status, analysis (JSONB)
- **Integrity**: SHA-256 computed on upload, re-verified on download (409 + DENIED audit row on mismatch)
- **Custody**: `evidence_custody` table (transfer tracking), `evidence_access` table (access logging), `evidence_examinations` (analysis records)
- **File Security**: Magic-byte validation (always-on), extension allowlist, ClamAV INSTREAM (fail-open), path traversal protection

### Dashboard Evidence
- **API-first pages**: `officer_portal.py`, `investigation_panel.py` use `/evidence/`, `/evidence/{id}/download`, `/evidence/{id}/custody`, `/evidence/{id}/access`
- **Legacy pages**: `chain_of_custody_dashboard.py` uses direct SQLite

---

## Current Threat Intelligence Status

### Collectors (working)
- **RSS Collector**: Parses RSS feeds, deduplicates by link hash
- **NVD Collector**: CVE ingestion from NVD API
- **CISA Collector**: CISA advisories
- **VirusTotal**: IOC enrichment (rate limited)
- All write to PostgreSQL `intel_events` table

### Threat Feed Model
- `threat_feed` table (migration 016): source, title, link, severity, confidence, threat_score, sentiment, raw_data, related_iocs, fingerprint
- `/threat-monitoring/feed` and `/threat-monitoring/feed/summary` endpoints

### Dashboard Intelligence Pages
- 30+ intelligence-related pages (IOC fusion, threat actors, campaigns, link analysis, etc.)
- **Most use legacy SQLite** (`cybercrime.db.intelligence_data`)
- **Migrated pages**: `threat_monitoring_dashboard.py`, `live_threat_feed.py`, `threat_wall.py`, `cyber_fusion_v2.py` use API

---

## Current Dashboard Status

### Streamlit Dashboard (Primary UI - Legacy)
- **114 pages** registered in `PAGES` dict in `dashboard/app.py`
- **Flat imports**: `sys.path.insert(0, ROOT_DIR)` at line 26
- **Lazy loading**: `importlib.import_module(f"dashboard.{module_name}")`
- **Navigation**: `dashboard/navigation.py` with operations centers
- **Theme**: `dashboard/cyber_theme.py` (Plotly/Streamlit theming)

### Migration Status (MIGRATION_MODE=true)
| Page | Status | API Endpoints Used |
|------|--------|-------------------|
| executive_dashboard.py | ✅ Migrated | `/analytics/complaints`, `/analytics/cases`, `/analytics/iocs` |
| officer_management.py | ✅ Migrated | `/admin/users` (create, list, update, reset-password) |
| officer_portal.py | ✅ Migrated | `/complaints/`, `/complaints/{id}/evidence`, `/complaints/{id}/status` |
| investigation_panel.py | ✅ Migrated | `/complaints/`, `/complaints/{id}/timeline`, `/complaints/{id}/evidence` |
| case_command_center.py | ✅ Migrated | `/analytics/cases`, `/cases/officers` |
| complaint_analytics.py | ✅ Migrated | `/analytics/complaints` |
| officer_assignment_dashboard.py | ✅ Migrated | `/cases/officers`, `/complaints/` |
| timeline_dashboard.py | ✅ Migrated | `/complaints/{id}/timeline` |
| threat_monitoring_dashboard.py | ✅ Migrated | `/threat-monitoring/feed`, `/threat-monitoring/feed/summary` |
| live_threat_feed.py | ✅ Migrated | `/threat-monitoring/feed` |
| threat_wall.py | ✅ Migrated | `/threat-monitoring/feed` |
| executive_situation_room.py | ✅ Migrated | `/analytics/*` |
| cyber_fusion_v2.py | ✅ Migrated | `/analytics/*`, `/threat-monitoring/*` |

### Legacy-Only Pages (60+ pages)
These pages use direct SQLite access and have NO API migration:
- `chain_of_custody_dashboard.py`, `alert_center.py`, `report_generator.py`, `report_center.py`
- `intelligence_report.py`, `ai_report_dashboard.py`, `ai_assistant_dashboard.py`
- And 50+ more in dashboard/

### Dashboard Architecture Issues
| Issue | Severity | Impact |
|-------|----------|--------|
| sys.path injection | Medium | Breaks standard Python imports |
| 100+ flat page modules | High | Maintenance burden, no modular structure |
| Dual code paths (API + SQLite) | High | Inconsistent behavior, double maintenance |
| No automated tests | High | Regression risk |
| Legacy SQLite for 60% of pages | High | Not production-ready |

---

## Current React Frontend Status

### Current Pages
| Page | Status | Features |
|------|--------|----------|
| Login.tsx | ✅ Basic | Email/password form, API integration |
| Dashboard.tsx | ✅ Basic | KPI cards from `/analytics/*` |
| Cases.tsx | ✅ Basic | Case list from `/cases/` |

### Missing (All Required for Production)
- Victim registration & portal
- Case detail workspace
- Evidence management UI
- Threat intelligence dashboard
- Global threat map/globe
- Officer management
- Admin command center
- Alert center
- Report builder
- Chain of custody viewer
- Search interface
- Notifications
- Profile/settings
- Role-based navigation
- Real-time updates (WebSocket/SSE)

### Technical Stack
- ✅ Vite + React 19 + TypeScript
- ✅ React Router v7
- ✅ Typed API client with auto-refresh
- ✅ Auth context
- ❌ No UI component library
- ❌ No state management (Redux/Zustand)
- ❌ No testing framework
- ❌ No 3D visualization (Three.js/React Three Fiber)
- ❌ No styling system (Tailwind/Styled Components)

---

## Current Legacy Architecture

### Processing Modules (100+ modules in `processing/` — NOT MIGRATED TO BACKEND SERVICES)

Key modules that duplicate backend functionality:
| Module | Backend Equivalent | Migrated |
|--------|-------------------|----------|
| Auth | AuthService | ✅ |
| Cases | CaseService | ✅ |
| Evidence | EvidenceService | ✅ |
| Complaints | ComplaintService | ✅ |
| Intel | IntelService | ✅ |
| IOCs | IOCService | ✅ |
| Alerts | AlertService | ✅ |
| Scoring | ScoringService | ✅ |
| Sentiment | SentimentService | ✅ |
| RBAC | RBACService | ✅ |
| Reports | ReportService | ✅ |

### Configuration
- Root `config/settings.py`: Simple constants (SQLite paths)
- Backend: `backend/app/core/config.py` — Pydantic Settings, fail-closed, env-driven
- Dashboard reads `.env` for `MIGRATION_MODE`

---

## Current Security Status

### Strengths
- ✅ Fail-closed configuration (no hardcoded secrets)
- ✅ bcrypt password hashing (12+ chars)
- ✅ JWT with token versioning (instant revocation)
- ✅ MFA (TOTP) support
- ✅ Account lockout with exponential backoff
- ✅ Rate limiting per role
- ✅ Security headers on all responses
- ✅ Magic-byte file validation (always-on)
- ✅ Path traversal protection
- ✅ ClamAV integration (fail-open)
- ✅ SHA-256 evidence integrity
- ✅ Chain of custody tracking
- ✅ Tamper-evident audit logs
- ✅ RBAC with fine-grained permissions
- ✅ CORS restricted to configured origins

### Weaknesses
- ⚠️ `SECRET_KEY` in `.env` (dev value)
- ⚠️ `ADMIN_PASSWORD` in `.env` (dev value)
- ⚠️ `DB_SSL=disable` (should be `require` in prod)
- ⚠️ EmailStr bypassed for `.local` domains (uses `str` instead)
- ⚠️ No CSP nonce (uses `'unsafe-inline'`)
- ⚠️ No automated dependency scanning in CI
- ⚠️ No secrets rotation documented

---

## Current Testing Status

| Component | Tests | Pass Rate | Coverage |
|-----------|-------|-----------|----------|
| Backend API | 228 | 100% | High (auth, cases, evidence, intel, alerts, analytics, RBAC, security) |
| Frontend Build | 1 | 100% | TypeScript compile + Vite build |
| Dashboard | 0 | N/A | None |
| E2E Integration | 0 | N/A | None |
| Database Migration | 10 | 100% | Legacy migration extractors |

---

## Current Deployment Status

| Component | Status | Blockers |
|-----------|--------|----------|
| Backend API | ✅ Ready | Rotate secrets, enable `DB_SSL=require` |
| PostgreSQL | ✅ Ready | Running on localhost:5432 (Phase 5.1 complete) |
| Dashboard | ⚠️ Conditional | 60% legacy SQLite, no tests |
| React Frontend | ❌ Not Ready | Only 3 pages, no production features |
| CI/CD | ⚠️ Defined | `.github/workflows/ci.yml` exists, not verified |
| Docker | ❌ Missing | No Dockerfile, no docker-compose |
| Production Config | ❌ Missing | No `production.env.example` |