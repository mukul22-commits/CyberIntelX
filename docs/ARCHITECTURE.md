# CyberIntelX ARCHITECTURE — Current State (v0.1)

**Generated:** 2026-08-17
**Status:** Phase 00 Audit Complete

---

## Current Directory Structure

```
CyberIntelX/
├── dashboard/              # Streamlit frontend (95 files)
│   ├── pages/             # 30+ page modules
│   ├── components/        # 20+ UI components
│   └── utils/             # 15+ utility modules
├── processing/            # Backend logic (117 files)
│   ├── evidence/          # 20 evidence processors
│   ├── ioc/               # 18 IOC analyzers
│   ├── intelligence/      # 15 intel modules
│   ├── collectors/        # 8 data collectors (also in root)
│   └── utils/             # 20+ utilities
├── database/              # Schema definitions (10 files)
│   ├── *.db               # 10 SQLite databases
│   └── schema_*.py        # Table definitions
├── collectors/            # Data collection (8 files)
│   ├── rss_collector.py
│   ├── nvd_collector.py
│   └── ...
├── config/                # Configuration
│   ├── settings.py        # Constants (dead code)
│   ├── database.py        # DB connections
│   └── api_keys.py        # Hardcoded keys (SECURITY RISK)
├── tests/                 # Root tests (4 files)
│   ├── test_nvd.py
│   ├── test_nvd2.py
│   ├── test_rss.py
│   └── test_setup.py
├── docs/                  # Documentation
│   ├── PROJECT_STATUS.md
│   ├── ARCHITECTURE.md
│   └── phases/
├── backend/               # (Phase 02 - FastAPI)
├── android/               # (Phase 11 - Kotlin)
├── scripts/               # (Phase 28 - Operations)
├── setup_project.py       # Initial setup script
├── requirements.txt       # Python dependencies
└── .gitignore             # Updated for full-stack
```

---

## Current Data Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    USER INTERFACE                           │
│                 (Streamlit Dashboard)                       │
│                      95 pages                               │
└─────────────────────────┬───────────────────────────────────┘
                          │ HTTP (Streamlit)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                  PROCESSING LAYER                           │
│                 117 Python modules                          │
│                                                             │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐      │
│  │ Evidence │  │   IOC   │  │   Intel │  │  Cases  │      │
│  │ Process  │  │ Analysis│  │  NLP    │  │  Mgmt   │      │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘      │
│       │            │            │            │              │
└───────┼────────────┼────────────┼────────────┼──────────────┘
        │            │            │            │
        ▼            ▼            ▼            ▼
┌─────────────────────────────────────────────────────────────┐
│                  DATA LAYER                                 │
│              10 SQLite databases                            │
│                                                             │
│  evidence.db │ cases.db │ ioc.db │ users.db │ reports.db   │
│  darkweb.db  │ network.db │ forensic.db │ legal.db │ system.db │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│               EXTERNAL APIS                                 │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                 │
│  │VirusTotal│  │   NVD    │  │  GeoIP   │                 │
│  │   API    │  │   API    │  │   API    │                 │
│  └──────────┘  └──────────┘  └──────────┘                 │
└─────────────────────────────────────────────────────────────┘
```

**Key Characteristics:**
- Monolithic Streamlit application (single process)
- All 10 SQLite databases accessed directly
- Synchronous processing (no task queue)
- No caching layer
- No message queue
- Direct API calls (no rate limiting)

---

## Target Directory Structure (Phase 01+)

```
CyberIntelX/
├── backend/               # FastAPI REST API
│   ├── app/
│   │   ├── api/          # Route handlers
│   │   ├── core/         # Security, config
│   │   ├── models/       # SQLAlchemy models
│   │   ├── schemas/      # Pydantic schemas
│   │   ├── services/     # Business logic
│   │   └── utils/        # Helpers
│   ├── migrations/       # Alembic migrations
│   └── tests/            # pytest suite
├── frontend/              # React/Next.js
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── services/
│   └── public/
├── android/               # Kotlin Android app
│   ├── app/src/main/
│   └── build.gradle
├── processing/            # Standalone services
│   ├── evidence/         # Evidence processor
│   ├── ioc/              # IOC analyzer
│   ├── intelligence/     # Intel gatherer
│   └── collectors/       # Data collectors
├── database/              # Centralized DB
│   ├── migrations/
│   └── seeds/
├── config/                # Centralized config
├── scripts/               # Operations
├── tests/                 # Integration tests
├── docs/                  # Documentation
└── docker-compose.yml
```

---

## Target Data Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    USER INTERFACES                          │
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │   React     │  │  Android    │  │   Streamlit │        │
│  │   (Web)     │  │   (Mobile)  │  │  (Legacy)   │        │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘        │
└─────────┼────────────────┼────────────────┼─────────────────┘
          │                │                │
          ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────┐
│                  API GATEWAY                                │
│              FastAPI + Rate Limiting                        │
│              Authentication + Authorization                 │
│              CSRF Protection + Input Validation             │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                  SERVICE LAYER                              │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │ Evidence │  │   IOC    │  │  Intel   │  │  Cases   │  │
│  │ Service  │  │ Service  │  │ Service  │  │ Service  │  │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘  │
└───────┼──────────────┼──────────────┼──────────────┼────────┘
        │              │              │              │
        ▼              ▼              ▼              ▼
┌─────────────────────────────────────────────────────────────┐
│              MESSAGE QUEUE (Redis/Celery)                    │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                 │
│  │  Async   │  │  Retry   │  │ Scheduled│                 │
│  │  Tasks   │  │  Logic   │  │  Jobs    │                 │
│  └──────────┘  └──────────┘  └──────────┘                 │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                  DATA LAYER                                 │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                 │
│  │PostgreSQL│  │  Redis   │  │   S3     │                 │
│  │ (Main DB)│  │ (Cache)  │  │(Evidence)│                 │
│  └──────────┘  └──────────┘  └──────────┘                 │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│               EXTERNAL APIS (with rate limiting)            │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                 │
│  │VirusTotal│  │   NVD    │  │  GeoIP   │                 │
│  └──────────┘  └──────────┘  └──────────┘                 │
└─────────────────────────────────────────────────────────────┘
```

**Target Characteristics:**
- Microservices architecture (FastAPI + React + Android)
- Centralized PostgreSQL database
- Redis caching + message queue
- Celery for async task processing
- S3-compatible storage for evidence files
- Rate limiting on all external APIs
- Comprehensive security (CSRF, XSS prevention, input validation)

---

## External API Integrations

| API | Purpose | Current Status | Rate Limit |
|-----|---------|----------------|------------|
| VirusTotal | Malware/URL analysis | Working | 4 req/min (free) |
| NVD | CVE vulnerability data | Working | 5 req/30s |
| GeoIP | IP geolocation | Working | None |

**Current Issues:**
- No rate limiting implementation
- No retry logic (except NVD)
- API keys hardcoded in source
- No API key rotation mechanism

---

## Database Schema Map

```
┌─────────────────────────────────────────────────────────────┐
│                    SQLite Databases                         │
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │ evidence.db │  │  cases.db   │  │   ioc.db    │        │
│  │             │  │             │  │             │        │
│  │ evidence    │◄─┤ cases       │◄─┤ iocs        │        │
│  │ hashes      │  │ assignments │  │ reputation  │        │
│  │ metadata    │  │ status      │  │ enrichment  │        │
│  │ analysis    │  │ notes       │  │ sources     │        │
│  └─────────────┘  └─────────────┘  │ tags        │        │
│                                     └─────────────┘        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │  users.db   │  │ reports.db  │  │  darkweb.db │        │
│  │             │  │             │  │             │        │
│  │ users       │  │ reports     │  │ sites       │        │
│  │ roles       │  │ templates   │  │ alerts      │        │
│  │ sessions    │  │ history     │  │ mentions    │        │
│  └─────────────┘  └─────────────┘  │ keywords    │        │
│                                     └─────────────┘        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │ network.db  │  │forensic.db  │  │  legal.db   │        │
│  │             │  │             │  │             │        │
│  │ traffic     │  │ timelines   │  │ cases       │        │
│  │ connections │  │ artifacts   │  │ compliance  │        │
│  │ packets     │  │ evidence    │  │ evidence    │        │
│  │ logs        │  │ analysis    │  │ reports     │        │
│  └─────────────┘  └─────────────┘  └─────────────┘        │
│                                                             │
│  ┌─────────────┐                                           │
│  │  system.db  │                                           │
│  │             │                                           │
│  │ config      │                                           │
│  │ logs        │                                           │
│  │ audit       │                                           │
│  │ metrics     │                                           │
│  └─────────────┘                                           │
└─────────────────────────────────────────────────────────────┘
```

**Cross-Database References:**
- `cases.db.cases` → `evidence.db.evidence` (via case_id)
- `cases.db.cases` → `ioc.db.iocs` (via case_id)
- `users.db.users` → `cases.db.assignments` (via user_id)
- `cases.db.cases` → `reports.db.reports` (via case_id)

---

## Security Posture

### Current Vulnerabilities

| Severity | Issue | Location | Impact |
|----------|-------|----------|--------|
| **CRITICAL** | SQL Injection | ai_assistant.py, officer_recommender.py | Data breach |
| **CRITICAL** | Hardcoded Secrets | create_admin.py, auto_assign_officer.py | Unauthorized access |
| **HIGH** | No CSRF Protection | All forms | Cross-site request forgery |
| **HIGH** | XSS Risk | `unsafe_allow_html=True` | Script injection |
| **MEDIUM** | No Rate Limiting | Login, API endpoints | Brute force |
| **MEDIUM** | No Input Validation | All forms | Data corruption |
| **LOW** | Predictable File Paths | Evidence storage | Path traversal |

### Security Controls Present

- ✅ Password hashing (bcrypt)
- ✅ Role-based access control
- ✅ Session management
- ❌ HTTPS enforcement
- ❌ Content Security Policy
- ❌ Security headers

---

## Migration Path

### Phase 01: Foundation
- [ ] Set up FastAPI backend structure
- [ ] Configure PostgreSQL database
- [ ] Implement Alembic migrations
- [ ] Create basic auth system

### Phase 02: API Layer
- [ ] REST API for all entities
- [ ] Authentication endpoints
- [ ] Rate limiting middleware
- [ ] Input validation with Pydantic

### Phase 03: Frontend
- [ ] React application setup
- [ ] Authentication UI
- [ ] Dashboard components
- [ ] Responsive design

### Phase 04: Processing Services
- [ ] Evidence processor service
- [ ] IOC analyzer service
- [ ] Intel gatherer service
- [ ] Celery task queue

### Phase 05-30: (Remaining phases)
- See full migration plan in docs/phases/

---

## Key Technical Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Backend Framework | FastAPI | Async support, auto-docs, type hints |
| Database | PostgreSQL | ACID, JSON support, full-text search |
| Cache/Queue | Redis | Fast, supports pub/sub, Celery backend |
| Frontend | React | Component-based, large ecosystem |
| Mobile | Kotlin | Native Android, official support |
| Task Queue | Celery | Mature, Redis backend, monitoring |
| Migrations | Alembic | SQLAlchemy integration, rollback support |
| Testing | pytest | Fixtures, plugins, good DX |

---

## Performance Baseline

| Metric | Current | Target |
|--------|---------|--------|
| Response Time | 2-5s (Streamlit) | <200ms (API) |
| Concurrent Users | 10-20 | 100+ |
| Database Queries | N+1 problem | Optimized joins |
| Caching | None | Redis (80% hit rate) |
| Uptime | Manual restart | 99.9% (Docker) |

---

*This document reflects the current state as of Phase 00 audit completion. Updates will be made as migration progresses through phases.*
