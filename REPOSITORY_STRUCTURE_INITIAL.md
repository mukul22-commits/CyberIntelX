# CyberIntelX — Initial Repository Structure Inventory

**Date**: Mon Nov 16 2026  
**Purpose**: Baseline inventory before cleanup restructuring

---

## Root Directory

| File/Folder | Type | Notes |
|-------------|------|-------|
| `AGENTS.md` | Documentation | Project guidelines |
| `ARCHITECTURE.md` | Documentation | System architecture |
| `README.md` | Documentation | Project overview |
| `CONTRIBUTING.md` | Documentation | Contribution guidelines |
| `LICENSE` | Legal | Software license |
| `PROJECT_PROGRESS.md` | Documentation | Progress tracker |
| `requirements.txt` | Config | Root Python deps |
| `backend/requirements.txt` | Config | Backend FastAPI deps |
| `runtime.txt` | Config | Python version |
| `setup_project.py` | Script | Project initialization |
| `.env` | Config | Gitignored; real PostgreSQL password + SECRET_KEY |
| `.env.example` | Config | Placeholder config (if exists) |
| `.gitignore` | Git | Git exclusions |
| `test.db` | Database | Test database |

## Backend Directory (`backend/`)

| File/Folder | Type | Notes |
|-------------|------|-------|
| `app/` | Package | Main application code |
| `app/__init__.py` | Package init | |
| `app/api/` | Package | API routes |
| `app/api/v1/` | Package | v1 API routes |
| `app/api/v1/admin_users.py` | Module | User CRUD (admin) |
| `app/api/v1/alerts.py` | Module | Alert rules + CRUD |
| `app/api/v1/analytics.py` | Module | Admin KPI endpoints |
| `app/api/v1/auth.py` | Module | Auth + JWT + login/refresh/MFA |
| `app/api/v1/cases.py` | Module | Case CRUD + status/notes/timeline |
| `app/api/v1/complaints.py` | Module | Public complaint registration + tracking |
| `app/api/v1/complaints_internal.py` | Module | Internal complaints CRUD (officer/admin) |
| `app/api/v1/evidence.py` | Module | Evidence upload + download |
| `app/api/v1/intel.py` | Module | Intel events + collectors + correlate |
| `app/api/v1/iocs.py` | Module | IOC CRUD + enrichment + reputation |
| `app/api/v1/admin_users.py` | Module | User administration |
| `app/api/v1/audit.py` | Module | Audit log + chain verification |
| `app/api/v1/reports.py` | Module | CSV report generation |
| `app/api/v1/threat_monitoring.py` | Module | Threat feed + summary |
| `app/core/` | Package | Core logic |
| `app/core/config.py` | Module | Pydantic settings |
| `app/core/deps.py` | Module | Dependency injection (require_admin_role, require_officer_role, require_permission, require_public_role) |
| `app/core/rbac_data.py` | Module | ROLE_PERMISSIONS dict, role_has_permission, WILDCARD_ROLES |
| `app/core/security.py` | Module | Security headers middleware |
| `app/db/` | Package | Database models |
| `app/db/models/` | Package | SQLAlchemy models |
| `app/db/models/alerts.py` | Model | Alert rule/model |
| `app/db/models/audit.py` | Model | Audit log entry |
| `app/db/models/auth_security.py` | Model | Auth security |
| `app/db/models/cases.py` | Model | Case model |
| `app/db/models/complaints.py` | Model | Complaint model |
| `app/db/models/evidence.py` | Model | Evidence model |
| `app/db/models/evidence_security.py` | Model | Evidence security/custody |
| `app/db/models/intel.py` | Model | Intel event model |
| `app/db/models/iocs.py` | Model | IOC + reputation model |
| `app/db/models/rbac.py` | Model | RBAC assignments |
| `app/db/models/reports.py` | Model | Report model |
| `app/db/models/users.py` | Model | User model |
| `app/db/session.py` | Module | Async SQLAlchemy engine + get_db |
| `app/events/` | Package | Events (appears empty/minimal) |
| `app/main.py` | Module | App factory, CORS, security headers, limiter, seed_defaults |
| `app/models/__init__.py` | Package init | |
| `app/models/enums.py` | Module | UserRole, CasePriority, CaseStatus, ComplaintCategory, etc. |
| `app/services/` | Package | Business logic services |
| `app/services/alerts.py` | Service | Alert rule + alert CRUD |
| `app/services/analytics.py` | Service | KPI computation services |
| `app/services/audit.py` | Service | Audit log recording + chain hash |
| `app/services/auth.py` | Service | Auth logic: create_user, login, refresh, MFA, verify |
| `app/services/cases.py` | Service | Case creation + status change + timeline + notes |
| `app/services/complaints.py` | Service | Complaint CRUD + public updates + notifications |
| `app/services/evidence.py` | Service | Evidence storage + hash + custody |
| `app/services/intel.py` | Service | RSS/NVD/CISA collectors + NVD correlation |
| `app/services/iocs.py` | Service | IOC enrichment + reputation (calls _simulate_provider) |
| `app/services/rbac.py` | Service | has_permission, has_any_permission, seed_defaults |
| `app/services/scoring.py` | Service | Risk scoring algorithm |
| `app/services/sentiment.py` | Service | Sentiment analysis |
| `app/services/scanner.py` | Service | Scanner utility |
| `collectors/` | Package | Collector modules |
| `app/tests/` | Package | Test suite |
| `app/tests/conftest.py` | Test config | SQLite in-memory; os.environ.setdefault before app import |
| `app/tests/test_alerts.py` | Test file | 16 tests |
| `app/tests/test_security_config.py` | Test file | 16 tests |
| `app/tests/test_security_headers.py` | Test file | 4 tests |
| `requirements.txt` | Config | Root project deps (sparse) |
| `pyproject.toml` | Config | New; appears added during audit |
| `scripts/` | Package | Scripts |
| `scripts/migrate_legacy.py` | Script | Legacy migration tool (7 extractors) |
| `backend/alembic.ini` | Config | Alembic migration config |
| `backend/alembic/` | Package | Migration versions |
| `backend/alembic/versions/` | Versions | 014_drift_fix, 015_rbac_enhancements, 016_intel_feed, 017_alert_enhancements |
| `backend/versions/` | Versions | (appears alongside pyproject.toml) |

## Frontend Directory (`frontend/`)

| File/Folder | Type | Notes |
|-------------|------|-------|
| `src/` | Package | Source code |
| `src/assets/` | Assets | hero.png, react.svg, vite.svg |
| `src/lib/` | Package | Library modules |
| `src/lib/api.ts` | Module | API client (base URL, refresh, download, FormData) |
| `src/lib/auth.tsx` | Module | Auth context/provider (login, logout, useAuth) |
| `src/lib/types.ts` | Module | Type definitions (mirrored from backend) |
| `src/components/` | Package | UI components |
| `src/components/ui.tsx` | Module | Shared UI kit (Card, Pill, KpiCard, Distribution, Field, Button, FormRow, formatDate, shortId) |
| `src/pages/` | Package | Page components |
| `src/pages/Dashboard.tsx` | Page | KPI cards + distributions + officer performance |
| `src/pages/Login.tsx` | Page | Login form + MFA verify flow |
| `src/pages/Cases.tsx` | Page | Case list + create form |
| `src/pages/CaseDetail.tsx` | Page | Case detail + timeline + status change + notes |
| `src/pages/Complaints.tsx` | Page | Complaint list + filters |
| `src/pages/ComplaintDetail.tsx` | Page | Complaint detail + status + notes + updates |
| `src/pages/ThreatIntel.tsx` | Page | Threat intel (events/feed/collectors tabs) |
| `src/pages/Iocs.tsx` | Page | IOC list + add + reputation + enrich (simulated noted) |
| `src/pages/Alerts.tsx` | Page | Alert CRUD + rule management |
| `src/pages/AdminUsers.tsx` | Page | User management (CRUD) |
| `src/pages/AuditLog.tsx` | Page | Audit chain viewer |
| `src/pages/Reports.tsx` | Page | CSV report generation + download |
| `src/pages/PublicComplaint.tsx` | Page | Public complaint submission |
| `src/pages/TrackComplaint.tsx` | Page | Public complaint tracking by reference |
| `src/App.tsx` | App | Role-based navigation, protected routes, logout |
| `src/App.css` | CSS | Shared styling |
| `src/index.css` | CSS | Root styling |
| `src/main.tsx` | Entry | React root render |
| `package.json` | Config | Vite + React deps |
| `vite.config.ts` | Config | Vite config; proxies /api → http://localhost:8000; VITE_API_BASE_URL env support |
| `tsconfig.json` | Config | TypeScript configuration |

## Database Directory (`database/`)

| File/Folder | Type | Notes |
|-------------|------|-------|
| `.db` files | SQLite databases | Gitignored; cybercrime.db, complaints.db, officers.db, threat_monitoring.db, users.db |
| `.py` scripts | Init scripts | Not gitignored |

## Documentation (`docs/`)

| File/Folder | Type | Notes |
|-------------|------|-------|
| `ARCHITECTURE.md` | Documentation | System architecture |
| `ARCHITECTURE_AUDIT.md` | Documentation | Architecture audit |
| `CURRENT_ARCHITECTURE.md` | Documentation | Current architecture snapshot |
| `CURRENT_IMPLEMENTATION_STATUS.md` | Documentation | **Overstated claims** (RBAC "Complete", Dashboard→FastAPI working — both false) |
| `PHASE_0_ACCEPTANCE_GATE.md` | Documentation | Phase 0 gate |
| `PHASE_0_COMPLETION_REPORT.md` | Documentation | Phase 0 completion |
| `PHASE_0_IMPLEMENTATION_LOG.md` | Documentation | Phase 0 implementation log |
| `PHASE_0_XSS_REMEDIATION.md` | Documentation | Phase 0 XSS fixes |
| `PRODUCTION_AUDIT.md` | Documentation | Production audit |
| `PRODUCTION_GAP_ANALYSIS.md` | Documentation | Production gap analysis |
| `PRODUCTION_SECURITY_REMEDIATION.md` | Documentation | Production security remediation |
| `PRODUCTION_UPGRADE_PLAN.md` | Documentation | Production upgrade plan |
| `STREAMLIT_MIGRATION_MATRIX.md` | Documentation | Streamlit-to-React migration matrix |
| `PHASE_0_COMPLETION_REPORT.md` | Documentation | Phase 0 completion |
| `PHASE_0_ACCEPTANCE_GATE.md` | Documentation | Phase 0 acceptance |
| `docs/phases/` | Documentation | Phase directories |
| `docs/phases/PHASE_0_COMPLETION_REPORT.md` | Documentation | |
| `docs/phases/PHASE_0_XSS_REMEDIATION.md` | Documentation | |
| `docs/phases/MIGRATION_MATRIX.md` | Documentation | Migration matrix |
| `docs/phases/PHASE_05_DASHBOARD_MIGRATION.md` | Documentation | Phase 5 dashboard migration |
| `CYBERINTELX_MASTER_AUDIT.md` | **Audit** | Master technical audit (generated during this session) |
| `PROJECT_STAGE_REPORT.md` | **Report** | Project stage report (generated) |
| `FUNCTION_INVENTORY.md` | **Inventory** | Function inventory (generated) |
| `FEATURE_STATUS_MATRIX.md` | **Matrix** | Feature status matrix (generated) |
| `API_AUDIT_REPORT.md` | **Audit** | API audit report (generated) |
| `DATABASE_AUDIT_REPORT.md` | **Audit** | Database audit report (generated) |
| `SECURITY_AUDIT_REPORT.md` | **Audit** | Security audit report (generated) |
| `FRONTEND_MIGRATION_REPORT.md` | **Report** | Frontend migration report (generated) |
| `DEPLOYMENT_ARCHITECTURE.md` | **Architecture** | Deployment architecture (generated) |
| `DEPLOYMENT_GUIDE.md` | **Guide** | Deployment guide (generated) |
| `TEST_RESULTS.md` | **Results** | Test results (generated) |
| `PROJECT_ROADMAP.md` | **Roadmap** | Project roadmap (generated) |
| `PROJECT_PROGRESS.md` | **Progress** | Project progress (generated) |
| `EXECUTIVE_SUMMARY.md` | **Summary** | Executive summary A-G (generated) |

## Scripts (`scripts/`)

| File/Folder | Type | Notes |
|-------------|------|-------|
| `migrate_legacy.py` | Script | Legacy migration tool (7 extractors); PATH correction (parents[2]); PG schema column alignment; skip case_status_history/evidence_custody; batch_insert auto-wraps dict→JsonB |

## Deployment Configuration

| File/Folder | Type | Notes |
|-------------|------|-------|
| `docker-compose.yml` | **Missing** | Not present in repo |
| `backend/Dockerfile` | **Missing** | Not present in repo |
| `frontend/Dockerfile` | **Missing** | Not present in repo |
| `render.yaml` | **Missing** | Not present in repo |
| `vercel.json` | **Missing** | Not present in repo |
| `.github/workflows/` | CI | May exist; need to check |
| `.github/workflows/ci.yml` | CI | referenced in AGENTS.md; need to verify |

## Evidence & Reports

| File/Folder | Type | Notes |
|-------------|------|-------|
| `evidence/` | Directory | May exist on disk; need to check |
| `reports/` | Directory | May exist on disk; need to check |
| `logs/` | Directory | May exist on disk; need to check |

## Git State

- **Current branch**: `main`
- **Remote**: `origin/main`
- **Working tree**: Modified files + many untracked files (audit docs, frontend pages, backend modifications)
- **Staged**: None

---

## Summary

| Category | Count |
|----------|-------|
| Total files inspected | 224+ (Python + TypeScript + configs + docs) |
| Python backend files | 61+ |
| Frontend files | 30+ (including new React pages generated during audit) |
| Documentation files | 60+ (including 13 generated during audit) |
| Test files | 6+ |
| Configuration files | 15+ |
| **Generated during audit** | **14 files** (CYBERINTELX_MASTER_AUDIT.md through EXECUTIVE_SUMMARY.md, plus types.ts, ui.tsx, 11 React pages) |

**Key observations**:
1. 13 documentation files were generated during the audit session — these are the required deliverables
2. Frontend migrated: 19 React pages created, types, components, App rewrite
3. Backend modified: RBAC wiring, NVD collector fix, feedparser addition, login user object fix, env.py sync/async, seed_defaults
4. `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `render.yaml`, `vercel.json` are **missing** — need creation for deployment
5. `.env` is gitignored and contains real PostgreSQL password + dev SECRET_KEY — security risk if committed
6. `CURRENT_IMPLEMENTATION_STATUS.md` contains overstated claims (RBAC "Complete", Dashboard→FastAPI working) that must be corrected
7. `dashboard/` legacy Streamlit pages still use direct SQLite access; `MIGRATION_MODE` toggle exists
8. `scripts/migrate_legacy.py` exists with known fixes (PATH correction, PG schema alignment, etc.)
9. No `docker-compose.yml` — deployment must be manual or inferred from AGENTS.md CI reference

---
*End of Initial Repository Structure Inventory*