# PHASE 02 — BACKEND ARCHITECTURE BLUEPRINT

**Status:** IN PROGRESS (planning)
**Date:** 2026-08-19
**Depends on:** Phase 00 (audit), Phase 01 (public complaint portal)
**Next executable phase:** Phase 02 API Layer

---

## Objective

Migrate the Streamlit monolith (95 dashboard files + 117 processing modules + 10 SQLite DBs) into a production-grade FastAPI backend with PostgreSQL, Redis, and a task queue — while keeping the Streamlit dashboard operational as a legacy client during the transition.

Phase 01 delivered the foundation (app factory, config, security, deps, complaint service, Alembic, Android app). This blueprint defines the complete target architecture and the workstreams that will carry Phases 02–04.

---

## 1. System Architecture

### 1.1 Current State (Post-Phase 01)

```
┌──────────────────────────────────────────────────────────────┐
│                         CLIENTS                               │
│  ┌───────────────┐  ┌───────────────┐  ┌──────────────────┐  │
│  │  Streamlit    │  │   Android     │  │  React (future)  │  │
│  │  Dashboard    │  │   (Phase 01)  │  │  (Phase 03)      │  │
│  └───────┬───────┘  └───────┬───────┘  └──────────────────┘  │
└──────────┼──────────────────┼────────────────────────────────┘
           │ (direct SQLite)  │ (HTTPS REST)
           ▼                  ▼
┌──────────────────────────────────────────────────────────────┐
│                    BACKEND (FastAPI)                          │
│                                                              │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌───────────┐ │
│  │  Public    │ │  Officers  │ │   Admin    │ │   Auth    │ │
│  │ Complaints │ │   API      │ │   API      │ │ (JWT)     │ │
│  └────────────┘ └────────────┘ └────────────┘ └───────────┘ │
│                                                              │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌───────────┐ │
│  │  Services  │ │  Events    │ │  Tasks     │ │  Integs   │ │
│  │ (complaint)│ │  (bus)     │ │  (Celery)  │ │  (Redis)  │ │
│  └────────────┘ └────────────┘ └────────────┘ └───────────┘ │
└──────────────────────────────────────────────────────────────┘
           │ (async SQLAlchemy)
           ▼
┌──────────────────────────────────────────────────────────────┐
│                  DATA LAYER                                   │
│  ┌────────────────────┐  ┌─────────────────────────────────┐ │
│  │  PostgreSQL        │  │  10 SQLite DBs (legacy, frozen) │ │
│  │  (new, canonical)  │  │  evidence, cases, ioc, users,   │ │
│  │  complaints + audit│  │  reports, darkweb, network,     │ │
│  └────────────────────┘  │  forensic, legal, system         │ │
│                          └─────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

**Key rule:** PostgreSQL is the canonical datastore for everything new. SQLite files are only read by the legacy Streamlit dashboard and are frozen (no new writes).

### 1.2 Target Architecture (End of Phase 04)

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLIENT TIER                             │
│  ┌────────────────┐  ┌────────────────┐  ┌───────────────────┐  │
│  │ Streamlit      │  │ Android (Kotlin)│  │ React Web (P3)    │  │
│  │ (legacy, RO)   │  │ (native)        │  │ (officer/admin)   │  │
│  └────────┬───────┘  └────────┬───────┘  └─────────┬─────────┘  │
└───────────┼───────────────────┼────────────────────┼────────────┘
            │                   │                    │
            ▼                   ▼                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        API GATEWAY (FastAPI)                    │
│  Rate limiting │ CSRF │ JWT auth │ RBAC │ Pydantic validation   │
│  Security headers │ Request ID │ Structured logging             │
├─────────────────────────────────────────────────────────────────┤
│  /api/v1/public/*     (citizens, no auth, heavily rate-limited) │
│  /api/v1/auth/*       (login, refresh, MFA, password reset)     │
│  /api/v1/officer/*    (cases, evidence, IOC, intel)             │
│  /api/v1/admin/*      (users, roles, system, audit)             │
└───────────────┬─────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│                        SERVICE LAYER                            │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │
│  │Complaint │ │  Case    │ │Evidence  │ │   IOC    │ │  User  │ │
│  │ Service  │ │ Service  │ │ Service  │ │ Service  │ │Service │ │
│  ├──────────┤ ├──────────┤ ├──────────┤ ├──────────┤ ├────────┤ │
│  │  Intel   │ │  Alert   │ │ Report   │ │ Audit    │ │ Officer│ │
│  │ Service  │ │ Service  │ │ Service  │ │ Service  │ │ Service│ │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └────────┘ │
└───────────────┬─────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    ASYNC INFRASTRUCTURE                          │
│   Redis (cache + pub/sub + rate-limit store)                    │
│   Celery (evidence processing, IOC enrichment, collectors)      │
│   Object storage (evidence files, exports)                      │
└───────────────┬─────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│                        DATA TIER                                │
│   PostgreSQL (canonical, all domains)                           │
│   Redis (hot cache)                                             │
│   S3-compatible bucket (immutable evidence)                     │
└─────────────────────────────────────────────────────────────────┘
```

### 1.3 Architecture Principles

1. **Two datastores, one boundary** — all writes go through the API; SQLite is read-only legacy.
2. **Stateless API** — JWT in Authorization header; sessions in Redis, not memory.
3. **Everything logged** — audit events emitted via the event bus, never inline.
4. **Fail closed** — unknown role, missing permission, or unhandled error => 403/500, never partial data.
5. **Backward compatible** — the Streamlit dashboard keeps working unchanged until each module is migrated and verified.

---

## 2. Core Modules

Service catalog — what exists, what ships in Phase 02, in priority order.

| # | Module | Domain | Status | Phase |
|---|--------|--------|--------|-------|
| 1 | Complaints | Public citizen reports | ✅ Phase 01 (model, service, API, tests) | Done |
| 2 | Auth & Sessions | Login, JWT, refresh, MFA | 🔶 Core stubs (security.py, deps.py) | 02 |
| 3 | Users & Officers | Accounts, roles, officer profiles | ❌ Not started | 02 |
| 4 | Cases | Case records, assignment, status | ❌ Not started (SQLite: cases.db) | 02 |
| 5 | Evidence | Upload, hash, metadata, storage | ❌ Not started (SQLite: evidence.db) | 02 |
| 6 | IOCs | Indicators, reputation, enrichment | ❌ Not started (SQLite: ioc.db) | 02 |
| 7 | Intelligence | Collectors, correlation, scoring | ❌ Not started (processing/intelligence) | 02 |
| 8 | Alerts | Rules, channels, notifications | ❌ Not started | 02 |
| 9 | Reports | PDF/HTML generation, exports | ❌ Not started (SQLite: reports.db) | 02 |
| 10 | Audit | Tamper-evident event log | 🔶 Partial (ComplaintAuditLog) | 02 |
| 11 | Analytics | KPI, trends, officer performance | ❌ Not started | 03 |
| 12 | AI Assistant | NLP, summarization, Q&A | ❌ Not started (processing/ai_assistant.py) | 04 |

### 2.1 Module Template

Every Phase 02 module follows the established Phase 01 pattern:

```
backend/app/
├── models/<domain>.py        # SQLAlchemy ORM models
├── schemas/<domain>.py       # Pydantic v2 request/response schemas
├── services/<domain>.py      # Business logic (no HTTP knowledge)
├── api/v1/<domain>.py        # Router, deps, rate limits
├── db/models/<domain>.py     # Table definitions
└── tests/test_<domain>.py    # API-level tests (SQLite override)
```

Rules enforced per module:
- Services raise `ValueError`/domain exceptions; API layer maps to HTTP codes.
- Every mutating endpoint writes an audit event.
- Pydantic schemas validate all inputs; no raw `dict` ingestion.
- Tests include at least one isolation negative (what a user MUST NOT see).

### 2.2 Case Management (Priority)

Replicates `cases.db` behavior: cases, assignments, status, notes, timeline.

- **Model:** `Case`, `CaseAssignment`, `CaseStatusHistory`, `CaseNote`
- **Transitions:** same status engine pattern as complaints (validated server-side)
- **Auto-assignment:** port `processing/officer_recommender.py` logic into `CaseService.assign()`
- **Endpoints:** CRUD + `POST /cases/{id}/assign` + `POST /cases/{id}/notes` + `GET /cases/{id}/timeline`

### 2.3 Evidence Management (Priority)

Replicates `evidence.db`: upload, hash (SHA-256), metadata, analysis status.

- **Storage:** local `storage/evidence/` first, object storage in Phase 05
- **Pipeline:** upload → hash → virus-scan (ClamAV later) → extract IOCs (Celery task)
- **Endpoints:** multipart upload, list per case, download (owner-only), analysis results

### 2.4 IOC Management

Replicates `ioc.db`: add, search, reputation, enrichment, correlation.

- **Model:** `IOC` (type, value, confidence, source, tags), `IOCReputation`, `IOCEnrichment`
- **Enrichment jobs:** VirusTotal / NVD / GeoIP as Celery tasks with rate limiting
- **Endpoints:** CRUD + `POST /iocs/{id}/enrich` + `GET /iocs/search`

---

## 3. Intel Engine

### 3.1 Collector Status (from Phase 00 audit)

| Collector | Source | Status | Phase 02 Action |
|-----------|--------|--------|-----------------|
| `rss_collector.py` | RSS feeds | ✅ Working | Wrap as Celery task |
| `nvd_collector.py` | NVD API | ✅ Working | Wrap, keep retry logic |
| `virustotal_collector.py` | VirusTotal API | ✅ Working | Move key to `.env`, rate limit |
| `darkweb_collector.py` | Tor/forums | ⚠️ Partial | Defer (network infra) |
| `osint_collector.py` | Web scraping | ⚠️ Partial | Defer |
| `email_collector.py` | Email parsing | ❌ Stub | Defer |
| `social_collector.py` | Social media | ❌ Stub | Defer |
| `paste_collector.py` | Paste sites | ❌ Stub | Defer |

**Decision:** Phase 02 ships the three working collectors as scheduled Celery jobs. The five partial/stub collectors stay in the legacy tree until Phase 06+.

### 3.2 Collection Pipeline

```
Schedule (Celery beat)
   │
   ▼
collect → normalize → dedupe → enrich → correlate → score → persist
   │         │           │         │          │          │
   │         │           │         │          │          └→ PostgreSQL
   │         │           │         │          │              (iocs, intel_events)
   │         │           │         │          └→ cross-source match
   │         │           │         │              (IP/domain/hash)
   │         │           │         └→ VirusTotal/NVD/GeoIP
   │         │           └→ hash fingerprint (sha256 of raw)
   │         └→ canonical field mapping
   └→ raw payload to object storage (immutable)
```

### 3.3 Scoring & Correlation

- Port `processing/intelligence/` fusion + correlation logic into `IntelService`.
- **Correlation key:** normalized IOC value (IP → dotted-quad, hash → lowercase, domain → IDNA).
- **Score inputs:** source trust, enrichment verdict, cross-source count, recency.
- **Output:** `IntelEvent` (severity, confidence, related_iocs) — feeds alert rules (§6).

---

## 4. Analytics

### 4.1 Scope

Analytics replaces the read-only SQLite reporting tables and the Streamlit chart pages.

### 4.2 Deliverables (Phase 03)

| Deliverable | Source | Notes |
|-------------|--------|-------|
| Complaint KPI endpoint | `GET /api/v1/admin/analytics/complaints` | counts, funnel, 15 categories, 30-day trend |
| Case KPI endpoint | `GET /api/v1/admin/analytics/cases` | open/closed, MTTR, by type |
| IOC trend endpoint | `GET /api/v1/admin/analytics/iocs` | new IOC rate, top types |
| Officer performance | `GET /api/v1/admin/analytics/officers` | cases resolved, SLA hit rate |
| Report export | `POST /api/v1/admin/reports` | PDF/CSV export (Celery task) |

### 4.3 Rules

- Analytics endpoints are **admin-only** (`require_admin`).
- All queries run against PostgreSQL with time-boxed filters (never unbounded scans).
- Charts remain in Streamlit for Phase 03; React takes over in Phase 04.

---

## 5. Monitoring

### 5.1 Health & Readiness

- `GET /api/v1/health` — liveness (200 always if process is up)
- `GET /api/v1/health/ready` — readiness (PostgreSQL ping, Redis ping, Celery worker count)
- Used by Docker Compose `healthcheck` and load balancers.

### 5.2 Logging

- **Structured JSON logs** via `structlog` or stdlib `logging` with JSON formatter.
- Every request logs: `request_id`, `method`, `path`, `user_id`, `role`, `status`, `duration_ms`.
- Correlation: `request_id` propagated to Celery tasks via headers.

### 5.3 Metrics (Phase 03)

- `/metrics` Prometheus endpoint (prometheus-fastapi-instrumentator).
- Key metrics: HTTP latency histogram, error rate, DB pool usage, Celery queue depth, collector run duration.

### 5.4 Alerting on the Platform Itself

- Celery beat watchdog: missing scheduled runs raise `ops` alerts.
- Error-rate spike > 5% for 5 minutes → ops alert.

---

## 6. Alerts

### 6.1 Design

Central `AlertService` — decouples detection from delivery.

```
Detection (any source: intel, complaints, rules)          Delivery (channels)
        │                                                     │
        ▼                                                     ▼
  AlertService.evaluate(rule, event)              ┌───────────────┐
        │                                          │ Email (SMTP)  │
        ▼                                          │ In-app        │
  ┌───────────────┐   dedupe/aggregate             │ Push (FCM)    │
  │  AlertRule    │◄───────────────────────────►   │ Webhook       │
  │  (severity,   │   (fingerprint + window)       └───────────────┘
  │   channels,   │
  │   threshold)  │
  └───────────────┘
```

### 6.2 AlertRule Model

| Field | Example |
|-------|---------|
| name | `ioc-critical-match` |
| severity | `critical` |
| trigger | `intel_event.severity >= 8` (JSON expression) |
| threshold | 3 in 10 min window |
| channels | `[email, in_app]` |
| enabled | true |

### 6.3 Anti-noise

- **Fingerprint:** `{rule_id}:{ioc_value}:{day}` — prevents alert storms for repeated IOCs.
- **Aggregation:** burst events collapse into one digest.
- **Digest email:** daily summary of non-urgent alerts (Phase 04).

### 6.4 Notification Preferences

Reuses the Phase 01 `Complaint.notification_prefs` pattern — per-user opt-in/out per channel.

---

## 7. AI Assistant

### 7.1 Current State

`processing/ai_assistant.py` is a Streamlit-side NLP assistant. Phase 00 audit found an **f-string SQL injection** there and in `officer_recommender.py` — both already fixed in the working tree (parameterized queries).

### 7.2 Target (Phase 04)

| Capability | Approach |
|------------|----------|
| Threat summary | LLM summary of `IntelEvent` + related IOCs |
| Case Q&A | Retrieval over case notes + evidence metadata (RAG, no raw evidence text to the model) |
| Sentiment | Reuse existing NLP utilities via `NLPService` |
| Entity extraction | Port `processing/intelligence` entity code |

### 7.3 Guardrails

- LLM access is **off by default** (env flag `AI_ASSISTANT_ENABLED`), because it needs external API keys.
- Assistant responses never include PII or internal notes to public users.
- Every assistant call is audit-logged with the exact prompt.
- SQL generation is **never** allowed — assistant queries through the service layer only.

---

## 8. Security

### 8.1 Audit Findings → Status (from Phase 00/01)

| Sev | Finding | Location | Status |
|-----|---------|----------|--------|
| CRITICAL | SQL injection (f-string) | `processing/ai_assistant.py`, `processing/officer_recommender.py` | ✅ Fixed in working tree (parameterized) |
| CRITICAL | Hardcoded admin password | `processing/create_admin.py` | ✅ Fixed — reads env (`.env.example` added) |
| CRITICAL | Hardcoded officer usernames | `processing/officer_account_generator.py` | ✅ Fixed — reads env |
| HIGH | No CSRF protection | all dashboard forms | ⚠️ Phase 02 (API is CSRF-safe; Streamlit legacy remains) |
| HIGH | XSS via `unsafe_allow_html=True` | `dashboard/ui_components.py`, `threat_ticker.py` | ✅ Sanitized in working tree |
| MEDIUM | No rate limiting | login + API | ✅ Phase 01 public endpoints; ⚠️ officer/admin in Phase 02 |
| MEDIUM | No input validation | dashboard forms | ✅ Pydantic in API; ⚠️ legacy forms |
| LOW | Predictable file paths | evidence storage | ⚠️ Phase 02 (uuid filenames) |
| MEDIUM | Hardcoded API keys | `config/api_keys.py` | ✅ `config.py` now reads `.env`; key rotation in Phase 04 |

### 8.2 Phase 02 Security Controls (all new endpoints)

1. **Rate limiting** — `slowapi`/Redis-backed, per-route: public 10/min/IP, auth 5/min/IP, admin 60/min/user.
2. **RBAC deps** — `require_public`, `require_officer`, `require_admin` (already in `core/deps.py`; extend to all routes).
3. **Security headers** — CORS (explicit origins from env), `X-Content-Type-Options`, CSP for any HTML rendering.
4. **Input validation** — Pydantic everywhere; strict `extra="forbid"` on write schemas.
5. **Secrets** — all keys via `.env`; `.env.example` documents every variable; `config.py` is the only config reader.
6. **File uploads** — uuid4 filenames, allowlist extensions, size caps, `ReadableStream` only (no client-provided paths).
7. **JWT** — short-lived access (15 min) + refresh token (7 days, Redis-rotated), password hashing via bcrypt (existing `security.py`).

### 8.3 Open Items for Phase 04 (tracked in §12 roadmap)

- MFA (TOTP) for admin accounts
- Session audit + suspicious login detection
- Dependency vulnerability scan (pip-audit in CI)
- HTTPS enforcement documentation + reverse-proxy config

---

## 9. Database

### 9.1 Consolidation Plan

10 legacy SQLite databases → 1 PostgreSQL database (`cyberintelx`) with Alembic-managed schemas.

| SQLite (legacy) | PostgreSQL schema | Phase |
|-----------------|-------------------|-------|
| complaints.db (Phase 01, already PG) | `public` (complaints, complaint_updates, complaint_audit_logs) | ✅ Done |
| users.db | `auth` (users, roles, sessions, refresh_tokens) | 02 |
| cases.db | `case` (cases, assignments, status_history, notes) | 02 |
| evidence.db | `evidence` (files, hashes, metadata, analysis) | 02 |
| ioc.db | `intel` (iocs, reputation, enrichment, intel_events) | 02 |
| reports.db | `report` (reports, templates, export_history) | 03 |
| darkweb.db | `intel` (darkweb_sites, darkweb_alerts, mentions) | 06 |
| network.db / forensic.db / legal.db | specialized schemas | 06+ |
| system.db | `ops` (config, logs, audit_trail, metrics) | 02 |

### 9.2 Migration Workflow

1. Add/alter SQLAlchemy models → autogenerate: `alembic revision --autogenerate -m "..."`.
2. Review generated migration in `backend/alembic/versions/`.
3. Apply: `alembic upgrade head`.
4. Downgrade path exists for every migration (`downgrade` implemented, never `noop`).

### 9.3 Integrity Rules

- All tables have `id` (UUID or bigserial), `created_at`, `updated_at`.
- Soft deletes via `deleted_at` for legal-domain tables only.
- FK constraints everywhere; no cross-database references.
- Read replicas are out of scope for Phase 02–04 (single writer).

### 9.4 Data Export from SQLite (one-time, per module)

- Freeze the SQLite file before migration (copy to `database/archive/`).
- Idempotent import script `scripts/migrate_<domain>.py`: reads SQLite, upserts into PG by natural key.
- Verify with row-count parity check; keep script in repo for reruns.

---

## 10. Technology Stack

### 10.1 Backend (`backend/requirements.txt`)

| Component | Choice | Notes |
|-----------|--------|-------|
| Framework | FastAPI | async, auto OpenAPI docs |
| ORM | SQLAlchemy 2.0 (async) | `asyncpg` driver |
| Validation | Pydantic v2 | `extra="forbid"` on writes |
| Migrations | Alembic | async env.py already wired |
| Auth | python-jose JWT + bcrypt | existing `core/security.py` |
| Rate limit | slowapi (Redis store) | Phase 01 already uses per-route limits |
| Queue | Celery + Redis (Phase 02.5) | evidence processing, collectors |
| Tests | pytest + pytest-asyncio | SQLite in-memory override (`conftest.py`) |
| Infra | Docker Compose | api + worker + beat + postgres + redis |

### 10.2 Frontend

| Client | Choice | Phase |
|--------|--------|-------|
| Legacy dashboard | Streamlit (unchanged) | 0 |
| Mobile | Kotlin + Jetpack Compose | 01 (started) |
| Web (officer/admin) | React + Vite | 03 |

### 10.3 Environment Variables (`.env.example` already added)

```
DATABASE_URL=postgresql+asyncpg://...
REDIS_URL=redis://...
JWT_SECRET_KEY=...
JWT_REFRESH_SECRET_KEY=...
ADMIN_INITIAL_PASSWORD=...
OFFICER_SEED_PASSWORDS=...
VIRUSTOTAL_API_KEY=...
GEOIP_DB_PATH=...
PUBLIC_RATE_LIMIT=10/minute
AI_ASSISTANT_ENABLED=false
CORS_ORIGINS=...
```

---

## 11. Migration Plan

### 11.1 Strategy

**Strangler pattern:** each domain moves from Streamlit/SQLite to FastAPI/PostgreSQL independently. The Streamlit app loses one module at a time; it remains runnable until the last module moves.

```
Phase 01 (done)     Public complaints → PG + Android
Phase 02            Auth, users, cases, evidence, IOC, intel, alerts, audit → PG
Phase 03            Analytics, reports, React web
Phase 04            Security hardening (4.1–4.5), AI assistant
Phase 05            Object storage, ClamAV, dark web infra
Phase 06+           Network/forensic/legal domains, remaining collectors
```

### 11.2 Phase 02 Execution Order (each step = shippable increment)

| Step | Deliverable | Exit criteria |
|------|-------------|---------------|
| ✅ 2.1 | Auth module (login, refresh, logout, me) | login test + isolation test pass — **DONE 2026-08-19** (10 tests, incl. refresh rotation) |
| ✅ 2.2 | Users + officers (admin CRUD, officer profiles) | RBAC tests pass — **DONE 2026-08-19** (13 tests: 403/401, self-guards, deactivate, reset-password revokes sessions) |
| ✅ 2.3 | Cases module (+ auto-assignment) | status transition + isolation tests — **DONE 2026-08-19** (15 tests: officer scoping, creator-assign fallback, specialization-based auto-assign, timeline) |
| ✅ 2.4 | Evidence module (upload, hash, metadata) | upload/download isolation test — **DONE 2026-08-20** (9 tests: allowlist MIME, size cap, sha256 dedupe, owner-only download, IOC extraction). Fixed conftest double-import bug via `backend/__init__.py` |
| ✅ 2.5 | IOC module (+ enrichment tasks) | enrichment rate-limit test — **DONE 2026-08-20** (12 tests: normalization, upsert dedupe, filters/search, admin-only update/delete, enrichment verdicts, 429 rate limit) |
| ✅ 2.6 | Intel engine (collectors as Celery tasks) | collector job test + ingest test — **DONE 2026-08-20** (10 tests: RSS/NVD/VirusTotal collector runs with injectable fetchers, fingerprint dedupe, IOC upsert, correlation by value, admin-only runs) |
| ✅ 2.7 | Alerts module + event bus wiring | alert dedupe test — **DONE 2026-08-20** (10 tests: rule CRUD/RBAC, trigger evaluator, daily-fingerprint dedupe, window threshold, disable toggle, acknowledge/resolve, AlertBus wiring from intel ingest) |
| ✅ 2.8 | Audit service (full-domain audit trail) | tamper-evidence test — **DONE 2026-08-20** (6 tests: admin-only RBAC, list/filter/get, clean chain verify, tamper detection, wiring from login/case/evidence/ioc/alert/intel/user/complaint actions; SHA-256 block chain with canonical UTC timestamps) |
| ✅ 2.9 | Rate limiting + security headers on all routes | config test + slowapi test — **DONE 2026-08-20** (7 tests: security headers on health/API, CORS allow/reject, 429 on auth burst, unlimited health, generous-limit sanity; slowapi `Limiter` with settings-driven per-request limits, in-memory storage by default, Redis via `RATE_LIMIT_STORAGE`; `SecurityHeadersMiddleware` with nosniff/X-Frame-Options/Referrer-Policy/CSP) |

### 11.3 Rollback

- Every migration has `downgrade`.
- Feature flags in `config.py` (e.g., `USE_PG_CASES`) let the dashboard fall back to SQLite per module.
- No destructive data migration: SQLite files are archived, never deleted.

---

## 12. Roadmap Overview

| Phase | Scope | Status |
|-------|-------|--------|
| 00 | Audit (234 files, 10 DBs, 41 tables) | ✅ Complete |
| 01 | Public complaint portal (API + Android) | ✅ Complete |
| **02** | **API layer: auth, users, cases, evidence, IOC, intel, alerts, audit** | ✅ Complete 2026-08-20 |
| 03 | Frontend: analytics, reports, React web | ✅ Complete 2026-08-20 — see PHASE_03_ANALYTICS_REPORTS.md |
| 04 | Security hardening + AI assistant | ⬜ (tracks below) |
| 05 | Object storage, antivirus, dark web infra | ⬜ |
| 06+ | Network/forensic/legal domains, remaining collectors | ⬜ |

---

## Phase 4 Workstreams (Security Hardening)

### 4.1 Security Assessment

- Re-run full audit against the API (OWASP API Top 10 checklist).
- `pip-audit` / `pip-audit`-style dependency scan in CI.
- Threat model: enumerate assets (complaints, evidence, IOCs, user data), trust boundaries, attack paths.
- Pen-test script: brute-force lockout, path traversal, IDOR on evidence downloads, JWT tampering.

### 4.2 Authentication

- Refresh-token rotation with Redis blacklist (reuse detection).
- TOTP MFA for admin + officer accounts (`pyotp`).
- Password policy: min 12 chars, breach-checked (HaveIBeenPwned k-anonymity API).
- Account lockout: 5 failed attempts → 15 min backoff.
- Session table audit: active sessions, force-logout endpoint.

### 4.3 RBAC

- Central permission registry: `{module}:{action}` (e.g., `evidence:download`, `audit:read`).
- Role → permission matrix: `public` (nothing internal), `officer` (cases/evidence/IOC of own cases), `admin` (users, audit, config).
- Row-level scoping: officers see only assigned cases (tested with isolation negatives).
- Enforced in **deps**, not in route bodies — no permission check is ever inlined in a handler.

### 4.4 User Management

- Officer lifecycle: create, deactivate, role change, password reset (admin-initiated).
- Provisioning from `officer_account_generator.py` → admin API + seed script (env-driven).
- User profile endpoint (`GET /me`, `PUT /me`) with change-password flow.
- Deactivated users: tokens invalidated immediately (Redis session revoke).

### 4.5 Audit

- `AuditService.record(user, action, resource, before, after, ip, request_id)` — single entry point.
- Events: all auth, all RBAC denials, all mutations, all evidence downloads, all admin config changes.
- Tamper-evidence: per-batch SHA-256 chain (block hash includes previous block hash).
- Retention: 1 year hot (PG), 7 years cold (exported, encrypted) per legal requirements.

---

*Blueprint for Phase 02–04. Update after each phase completes; mark checkboxes in §11.2 as increments land.*



