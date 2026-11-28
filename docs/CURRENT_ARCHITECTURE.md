# CyberIntelX — Current Architecture Analysis

## Overview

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

## Streamlit Dashboard (Legacy Primary)

### Structure
```
dashboard/
├── app.py                    # Entry point, sys.path injection, page registry
├── api_client.py             # HTTP client for FastAPI backend (API-first mode)
├── login.py                  # Dual-mode auth (API + legacy SQLite)
├── navigation.py             # Sidebar navigation with operations centers
├── cyber_theme.py            # Plotly/Streamlit theming
├── pages/                    # Modular page directories
│   ├── admin/
│   ├── analytics/
│   ├── complaints/
│   ├── evidence/
│   ├── intelligence/
│   ├── investigations/
│   └── operations/
└── *.py                      # 100+ individual page modules
```

### Key Characteristics
- **Flat imports**: `dashboard/app.py` injects repo root into `sys.path` (line 26)
- **Page registry**: 114 pages registered in `PAGES` dict, lazy-loaded via `importlib`
- **Role routing**: Victim → `victim_portal()`, Officer → `officer_portal()`, Admin/Analyst/Viewer → navigation menu
- **MIGRATION_MODE**: Environment variable toggle (`MIGRATION_MODE=true`) enables API-first mode with legacy fallback
- **Direct SQLite access**: Most pages use `sqlite3` connections directly to `database/*.db` files
- **Processing modules**: Business logic in `processing/` (100+ modules)

### Database Files (SQLite)
| File | Purpose |
|------|---------|
| `cybercrime.db` | Intelligence data, sentiment |
| `complaints.db` | Complaints, evidence, timeline |
| `officers.db` | Officer registry |
| `threat_monitoring.db` | Threat feeds |
| `users.db` | User accounts, sessions, audit |

## FastAPI Backend (Modern API Layer)

### Structure
```
backend/
├── app/
│   ├── main.py               # App factory, middleware, routers
│   ├── api/v1/               # 13 route modules
│   │   ├── auth.py           # Login, MFA, refresh, logout
│   │   ├── cases.py          # Case CRUD, assignment, timeline
│   │   ├── complaints.py     # Public complaint submission
│   │   ├── complaints_internal.py  # Officer complaint mgmt
│   │   ├── evidence.py       # Evidence upload, custody, integrity
│   │   ├── intel.py          # Threat intel ingestion, correlation
│   │   ├── iocs.py           # IOC management, enrichment
│   │   ├── alerts.py         # Alert rules, evaluation, mgmt
│   │   ├── analytics.py      # KPI endpoints
│   │   ├── audit.py          # Audit logs, chain verification
│   │   ├── reports.py        # CSV report generation
│   │   ├── admin_users.py    # User admin (create, update, reset)
│   │   └── threat_monitoring.py  # Threat feed endpoints
│   ├── core/
│   │   ├── config.py         # Pydantic Settings (env-driven)
│   │   ├── security.py       # JWT, bcrypt, headers middleware
│   │   ├── deps.py           # Auth dependencies, RBAC factory
│   │   ├── rate_limit.py     # SlowAPI limiter (per-role)
│   │   ├── rbac_data.py      # Role/permission seed data
│   │   └── totp.py           # MFA TOTP
│   ├── db/
│   │   ├── session.py        # Async SQLAlchemy engine + session
│   │   ├── models/           # 15 SQLAlchemy models
│   │   └── types.py          # UUID, JSONB types
│   ├── services/             # 15 business logic services
│   └── models/enums.py       # 20+ enum definitions
├── alembic/                  # 17 migrations (001-017)
├── tests/                    # 228 pytest tests
├── scripts/
│   └── migrate_legacy.py     # SQLite → PostgreSQL migration
└── requirements.txt          # 19 pinned dependencies
```

### Key Characteristics
- **Async PostgreSQL**: `asyncpg` driver, SQLAlchemy 2.0 async
- **JWT Authentication**: Access (60min) + Refresh (7d) tokens, token versioning for revocation
- **MFA Support**: TOTP enrollment, verification, disable
- **Rate Limiting**: Per-role limits (AUTH=5/min, PUBLIC=10/min, OFFICER=120/min, ADMIN=60/min)
- **Security Headers**: CSP, X-Frame-Options, Referrer-Policy, X-Content-Type-Options
- **RBAC**: 6 roles, fine-grained permissions via `require_permission(resource, action)`
- **Audit Trail**: Tamper-evident chain with block hashes
- **File Security**: Magic-byte validation, ClamAV integration (fail-open), path sanitization
- **Evidence Integrity**: SHA-256 verification on download, chain of custody tracking

### Database Schema (PostgreSQL - 33 tables)
```
Core: users, refresh_tokens, credentials, mfa_secrets, login_history
RBAC: rbac_roles, rbac_permissions, rbac_role_permissions, rbac_user_roles
Cases: cases, case_status_history, case_notes, case_assignments
Complaints: complaints, complaint_updates, complaint_audit_logs
Evidence: evidence, evidence_access, evidence_custody, evidence_examinations
Intel: intel_events, collector_runs, threat_feed
IOCs: iocs, ioc_reputation, ioc_enrichments
Alerts: alert_rules, alerts, alert_hits
Reports: reports
Audit: audit_logs, security_events, legacy_migration_ledger
```

## Frontend (React + TypeScript - Separate App)

### Structure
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

### Current State
- **Minimal implementation**: Only 3 pages (Login, Dashboard, Cases)
- **API client**: Typed with automatic token refresh rotation
- **Auth context**: React context for auth state
- **Build**: `npm run build` succeeds (tsc + vite)
- **No tests**: No test framework configured

## Data Flow

### Legacy Mode (MIGRATION_MODE=false)
```
User → Streamlit (port 8501) → SQLite databases → UI
```

### API-First Mode (MIGRATION_MODE=true)
```
User → Streamlit (port 8501) → api_client.py → FastAPI (port 8000) → PostgreSQL
         ↓
         Falls back to SQLite on API errors
```

### React Frontend (Independent)
```
User → React (port 3000) → Vite proxy → FastAPI (port 8000) → PostgreSQL
```

## Configuration

### Environment Variables (.env)
```bash
DATABASE_URL=postgresql+asyncpg://postgres:xxx@localhost:5432/cyberintelx
DATABASE_URL_SYNC=postgresql://postgres:xxx@localhost:5432/cyberintelx
SECRET_KEY=dev-secret-key-change-in-production-2026
DB_SSL=disable
ADMIN_EMAIL=admin@cyberintelx.local
ADMIN_PASSWORD=AdminSecure123!
ENV=development
MIGRATION_MODE=true
```

### Key Settings (backend/app/core/config.py)
- `SECRET_KEY`: Required, no default (fail-closed)
- `DATABASE_URL`: Required, no default
- `DB_SSL`: disable|prefer|require (require enforced in production)
- `MIGRATION_MODE`: Dashboard toggle for API-first mode
- Rate limits: Configurable per-role via env

## Migration Status

### Legacy → PostgreSQL Migration (backend/scripts/migrate_legacy.py)
- 7 extractors: Users, Complaints, Intel Events, Audit Logs, Login History, Case Status, Evidence Custody
- **Completed**: 4 users + 11 logins + 13 audit + 9 complaints + 79 intel = 116 rows
- **Skipped**: `case_status_history`, `evidence_custody` (unresolvable FKs)
- **ID Mapping**: JSON files preserve legacy ↔ new UUID mappings

### Alembic Migrations (17 applied)
- 001-010: Core schema (complaints, users, cases, evidence, IOCs, intel, alerts, audit, reports)
- 011: Auth security (lockout, MFA, credentials)
- 012: Evidence security (custody, access, examinations)
- 013: Audit extensions
- 014: Model reconciliation (drift fix)
- 015: RBAC (roles, permissions)
- 016: Threat feed model
- 017: Alert enhancements (case_id, assigned_to, dismissed_at, DISMISSED status)

## Test Coverage

### Backend (228 tests passing)
- Authentication: login, MFA, refresh, logout, lockout
- Authorization: RBAC, role enforcement, permission checks
- Cases: CRUD, assignment, status transitions, notes, timeline
- Complaints: Public + internal, status funnel, timeline
- Evidence: Upload, download, integrity, custody, sealing
- IOCs: CRUD, enrichment, reputation, search
- Intel: Ingestion, deduplication, correlation
- Alerts: Rules, evaluation, deduplication, status mgmt
- Analytics: KPIs for complaints, cases, IOCs, officers
- Reports: CSV generation, download
- Security: File validation, rate limiting, headers, config
- Migration: ID mapping, checksums, extractors

### Frontend
- Build verification only (`npm run build`)

### Dashboard
- No automated tests