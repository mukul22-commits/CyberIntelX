# CyberIntelX — Complete Architecture Audit

Generated: 2026-08-18 | Scope: Every Python module, all database schemas, all external integrations.

---

## 1. Current Architecture

### 1.1 Two Isolated Systems

| Aspect | Streamlit Dashboard | FastAPI Backend |
|--------|-------------------|-----------------|
| Entry point | `dashboard/app.py` | `backend/app/main.py` |
| Database | SQLite (10 `.db` files) | PostgreSQL (async, Alembic-managed) |
| ORM | None (raw `sqlite3`) | SQLAlchemy 2.0 async |
| Auth | `st.session_state` + SQLite `users.db` | JWT bearer tokens |
| Config | `config/settings.py` (hardcoded paths) | `backend/app/core/config.py` (Pydantic `.env`) |
| Shared code | None | None |

They share **zero code, zero database files, zero models, and zero configuration**. This separation is correctly implemented.

### 1.2 Dashboard Architecture

```
dashboard/app.py  (entry point, PAGES registry, role routing)
  ├── login.py / logout.py / navigation.py  (auth + nav)
  ├── cyber_theme.py  (450-line CSS theme)
  ├── ui_components.py  (shared HTML components)
  ├── notification_center.py
  └── 90+ page modules  (each exposes a single function)
        └── processing/*  (business logic, SQLite queries)
```

**Import mechanism:** `app.py` adds repo root to `sys.path` at line 26. Modules use flat imports (`from processing.foo import bar`). This is fragile and order-dependent.

**Page registration:** The `PAGES` dict in `app.py` maps display names to module names. ~95 pages are registered. The `navigation.py` module only surfaces ~60 of them in the sidebar — **~30+ pages are orphaned/unreachable** through normal navigation.

### 1.3 Backend Architecture

```
backend/app/main.py  (FastAPI app factory)
  ├── core/config.py   (Pydantic Settings, reads .env)
  ├── core/deps.py     (auth dependencies)
  ├── core/security.py (JWT + bcrypt)
  ├── db/session.py    (async engine, get_db)
  ├── db/models/       (SQLAlchemy ORM: complaints, updates, audit_logs)
  ├── api/v1/          (endpoints: only complaints.py exists)
  ├── services/        (ComplaintService class)
  └── events/          (stub event bus — no implementation)
```

### 1.4 Database Layout

| Database | Tables | Used By |
|----------|--------|---------|
| `cybercrime.db` | `intelligence_data` (6 cols) | Collectors, threat dashboard, alert engine |
| `complaints.db` | `complaints` (16 cols), `case_timeline` (4 cols) | All complaint/investigation pages |
| `officers.db` | `officers` (8 cols) | Officer management, assignment |
| `users.db` | `users` (7 cols) | Auth, login, registration |
| `audit.db` | `audit_logs` (5 cols) | Audit trail (barely used) |
| `session.db` | `sessions` (5 cols) | Session tracking (no expiry) |
| `chain_of_custody.db` | `custody` (7 cols) | **Orphaned** — runtime creates `custody_log` instead |
| `evidence.db` | `evidence` (4 cols) | Evidence registration |
| `timeline.db` | `timeline` (5 cols) | Duplicate of `case_timeline` in `complaints.db` |
| `threat_monitoring.db` | `threat_feed` (3 cols) | Threat feed collector, monitoring dashboard |

**Total: 10 SQLite databases, 11 tables. No FOREIGN KEY constraints anywhere. No indexes beyond PRIMARY KEYs.**

---

## 2. Current Data Flow

### 2.1 Threat Intelligence Collection

```
RSS feeds (2 sources)  ─┐
CISA advisory feed      ─┼── feedparser ──► feed_utils.insert_intelligence() ──► cybercrime.db / intelligence_data
NVD CVE API (REST)     ─┘
```

**Dedup is broken.** `INSERT OR IGNORE` requires a UNIQUE constraint on `link`, but the table schema has none. Every run duplicates all rows.

### 2.2 Complaint Lifecycle

```
Victim submits form ──► complaint_risk_score.calculate_risk() ──► INSERT complaints.db/complaints
                     ──► auto_assign_officer() ──► UPDATE (2 hardcoded officers)
                     ──► evidence file saved to disk (unsanitized filename)
                     ──► timeline logged

Officer portal ──► update status / notes ──► UPDATE complaints.db
                  ──► log timeline ──► timeline.db (separate from case_timeline)
                  ──► chain of custody ──► chain_of_custody.db (different table than init script)
```

### 2.3 IOC Analysis

```
User enters IOC string
  ├──► ioc_reputation.evaluate_ioc()     (local keyword matching — 8 keywords, 3 TLDs)
  ├──► virustotal_lookup.lookup_domain() (real API, no timeout, no rate limiting)
  ├──► whois_lookup.get_whois()          (real WHOIS query, no timeout)
  └──► geoip_lookup.lookup_ip()          (HTTP not HTTPS, ip-api.com free tier)
```

### 2.4 IOC Fusion (Batch)

```
build_ioc_fusion():
  1. Load ALL complaints + ALL threats into memory
  2. Extract IOCs via regex from every row
  3. For EACH unique IOC: call virustotal_lookup (N+1 problem, no batching/caching)
  4. Compute risk score with hardcoded formula
```

**Performance bomb:** 1000 complaints × average 5 IOCs each × 1 VT API call each = 5000 sequential API calls with no rate limiting.

---

## 3. Feature Inventory

### 3.1 Fully Functional Features

| Feature | Implementation Quality |
|---------|----------------------|
| Complaint submission with risk scoring | Real — keyword-based risk scoring, auto-assignment to 2 officers |
| Login/logout with bcrypt auth | Real — but no brute-force protection, no session expiry |
| Officer case management | Real — status updates, notes, evidence viewing |
| Threat intelligence collection (RSS, CISA, NVD) | Real — but dedup is broken, threat scores are hardcoded |
| PDF report generation (case-level) | Real — ReportLab-based |
| Evidence file upload + SHA-256 hashing | Real — but filenames not sanitized, no path validation |
| Chain of custody logging | Real — but writes to a different table than the init script creates |
| Timeline/audit trail | Real — but split across two databases with different schemas |
| GeoIP lookup | Real — but uses HTTP not HTTPS |
| WHOIS domain lookup | Real — functional |
| VirusTotal integration | Real — but no timeout, no rate limiting, API key may be None |
| Complaint CSV export | Real — but exports all PII without access control |
| Executive dashboards (KPIs, charts) | Real — functional visualizations |
| Backend REST API (complaint creation, tracking) | Real — well-designed with Pydantic validation, status state machine |
| Backend tests (19 test cases) | Real — good isolation via SQLite test DB |

### 3.2 Stub / Mock / Fake Implementations

| Feature | What It Claims | What It Actually Does |
|---------|---------------|----------------------|
| `ai_report_generator.py` | "AI Intelligence Report" | Returns a **hardcoded static string**. Reads no data. |
| `threat_forecast_engine.py` | "Threat Forecast" | Multiplies current counts by **1.15**. Not a forecast. |
| `threat_actor_engine.py` | "Threat Actor Identification" | 7-entry keyword dictionary (not real APT groups). |
| `threat_actor_attribution.py` | "Threat Actor Attribution" | 3 hardcoded IOCs mapped to fictional attributions. |
| `threat_actor_mapper.py` | "Threat Actor Mapping" | 5 hardcoded actor profiles. |
| `hash_intelligence.py` | "Hash Intelligence" | 2-entry dict (one is MD5 of "hello"). |
| `domain_intelligence.py` | "Domain Intelligence" | 2-entry dict. |
| `email_intelligence.py` | "Email Intelligence" | 3-entry suspicious domain list. |
| `reputation_lookup.py` | "Reputation Lookup" | 3 hardcoded IOCs. |
| `intelligence_correlation_engine.py` | "Intelligence Correlation" | 3 hardcoded IOC-to-finding mappings. |
| `verification_engine.py` | "IOC Verification" | 4 hardcoded IOC-to-source mappings. |
| `case_summary.py` | "AI Investigation Summary" | String template with boilerplate "Recommended Action". |
| `fraud_ring_detector.py` | "Fraud Ring Detection" | Groups complaints by email, flags duplicates. |
| `campaign_detector.py` | "Campaign Detection" | Groups complaints by category, filters count >= 2. |
| `case_intelligence.py` | "Case Intelligence" | Adds +20 to risk_score. |
| `case_prioritizer.py` | "Case Prioritization" | Threshold labels on risk_score. |
| `sector_risk_engine.py` | "Sector Risk Analysis" | Renames `category` column to `sector`. |
| `attack_surface_engine.py` | "Attack Surface Analysis" | Complaints grouped by category. |
| `threat_cluster_engine.py` | "Threat Clustering" | Word co-occurrence without stop-word filtering. |
| `ioc_watchlist.py` | "IOC Watchlist" | 6-element hardcoded list. |
| `events/__init__.py` | "Event Bus" | Logs messages. No actual pub/sub. |
| `investigation_confidence.py` | "Investigation Confidence" | Weighted sum with opaque hardcoded weights. |
| `intelligence_score.py` | "Intelligence Scoring" | risk_score + (linked_cases * 10). `linked_cases` hardcoded to 1. |
| `fraud_prediction.py` | "Fraud Trend Prediction" | Shows most frequent category (historical mode, not prediction). |

### 3.3 Claimed But Not Implemented

| Claimed Feature | Status |
|----------------|--------|
| Officer assignment dashboard ("Review and assign cases") | Page exists but has **no assignment UI** — read-only table |
| Real-time threat monitoring | `threat_feed` table exists but no auto-refresh, no WebSocket, no polling |
| Role-based access control enforcement | `rbac.py` exists but is **never imported or called** by any module |
| Rate limiting | Config values defined (`PUBLIC_RATE_LIMIT`, `OFFICER_RATE_LIMIT`) but **no middleware enforces them** | ✅ Fixed Phase 02.9 — slowapi per-route limits (auth/public/officer/admin), settings-driven, in-memory or Redis storage; security headers middleware added |
| Redis caching / event bus | `redis[hiredis]` in requirements, `REDIS_URL` in config, event stubs exist — **nothing implemented** |
| MISP / OpenCTI / Shodan integration | Config fields defined (`MISP_URL`, `OPENCTI_URL`, `SHODAN_API_KEY`) — **no code uses them** |
| Session expiry / TTL | `sessions` table exists but no cleanup, no expiry check |
| Account lockout | No implementation |
| CAPTCHA | No implementation |
| Geographic heatmap | `threat_heatmap.py` renders a **bar chart**, not a map |
| Real-time live feed | `live_threat_feed.py` shows static table, no auto-refresh |

---

## 4. Missing Functionality

### 4.1 Security Gaps (Ordered by Severity)

| # | Gap | Impact |
|---|-----|--------|
| 1 | **SQL injection in `ai_assistant.py`** (line 11-15): `f"SELECT * FROM complaints WHERE id = {case_id}"` | Arbitrary SQL execution |
| 2 | **SQL injection in `officer_recommender.py`** (line 25-29): `f"SELECT * FROM officers WHERE specialization='{specialization}'"` | Arbitrary SQL execution (safe by coincidence — input is hardcoded) |
| 3 | **Hardcoded JWT SECRET_KEY** (`"CHANGE-ME-IN-PRODUCTION"`) | Any attacker can forge valid tokens |
| 4 | **Hardcoded admin password** (`"Admin123"` in `create_admin.py`) | Default admin accessible |
| 5 | **No authentication on any dashboard page** | Any visitor can access all data and functions |
| 6 | **No authorization enforcement** (`rbac.py` is dead code) | Any logged-in user can perform any action |
| 7 | **XSS via `unsafe_allow_html=True`** in `ui_components.py` (9 functions) | HTML injection from database content, especially `threat_ticker.py` |
| 8 | **Evidence path traversal** in `complaint_form.py` (unsanitized filename) | Write files outside `evidence/` directory |
| 9 | **Arbitrary file read** in `evidence_manager.py` and `evidence_verifier.py` | Hash any file on the system |
| 10 | **GeoIP uses HTTP not HTTPS** | IP addresses being investigated sent in cleartext |
| 11 | **No brute-force protection** on login | Unlimited password attempts |
| 12 | **No rate limiting** anywhere (dashboard or API) | DoS via complaint flood, API exhaustion |
| 13 | **Non-cryptographic PRNG** for password generation (`random.choices` in `officer_account_generator.py`) | Predictable passwords |
| 14 | **PII stored in plaintext** in PostgreSQL backend (name, phone, email) | Data protection violation risk |
| 15 | **Full PII export** via `export_complaints.py` without access control | Data leakage |

### 4.2 Data Integrity Gaps

| # | Gap | Impact |
|---|-----|--------|
| 1 | **Dedup broken** — `INSERT OR IGNORE` without UNIQUE constraint on `intelligence_data.link` | Duplicate rows on every feed collection |
| 2 | **Two competing timeline systems** — `case_timeline` in `complaints.db` vs `timeline` in `timeline.db` | Timeline data fragmented across databases |
| 3 | **Chain of custody schema mismatch** — init script creates `custody` table, runtime creates `custody_log` | Init-script table is orphaned, never written to |
| 4 | **No FOREIGN KEY constraints** anywhere | Referential integrity not enforced |
| 5 | **No database indexes** beyond PRIMARY KEYs | Full table scans on all queries |
| 6 | **`timeline_logger.py` writes to `case_timeline` in `complaints.db`** (no timestamp, no username) | Audit trail incomplete |
| 7 | **`case_timeline.py` writes to `timeline.db`** (with timestamp and username) | Parallel system, data split |
| 8 | **NVD CVE scores ignored** — all CVEs stored with `threat_score=90` | Actual severity discarded |
| 9 | **CISA entries all scored 80** regardless of actual severity | Misleading threat data |

### 4.3 Architectural Gaps

| # | Gap | Impact |
|---|-----|--------|
| 1 | **No centralized DB path management** — every module hardcodes its own `"database/xxx.db"` path | Breaks if CWD differs; 3 DBs have no config constants at all |
| 2 | **No connection management** — no `try/finally`, no context managers, no pooling | DB connections leak on every exception |
| 3 | **No error handling** — zero `try/except` in any processing module | Every DB error crashes the page |
| 4 | **No input validation** — user strings passed directly to APIs and libraries | Garbage data, API waste, potential injection |
| 5 | **No request timeouts** on VirusTotal API calls | Streamlit server hangs on slow responses |
| 6 | **No caching** — identical API calls repeated on every page render | Redundant API usage, rate limit exhaustion |
| 7 | **No async support** in dashboard processing layer | All operations are synchronous/blocking |
| 8 | **`SELECT *` everywhere** | Full table loads, PII exposure, memory waste |
| 9 | **No test framework for dashboard** — `tests/` directory is empty | Zero test coverage for 90+ dashboard pages |
| 10 | **No CI/CD pipeline** | No automated quality gates |
| 11 | **No linting/formatting config** | No code style enforcement |

---

## 5. Security Weaknesses

### 5.1 Critical (Fix Immediately)

| ID | Vulnerability | Location | CVSS |
|----|--------------|----------|------|
| **SEC-01** | SQL Injection (f-string in SQL) | `processing/ai_assistant.py:11` | 9.8 |
| **SEC-02** | SQL Injection (f-string in SQL) | `processing/officer_recommender.py:25` | 9.8 |
| **SEC-03** | Hardcoded JWT signing key | `backend/app/core/config.py:16` | 9.1 |
| **SEC-04** | Hardcoded admin credentials | `processing/create_admin.py` | 8.1 |
| **SEC-05** | Stored XSS via `unsafe_allow_html` | `dashboard/threat_ticker.py:34` | 7.6 |

### 5.2 High

| ID | Vulnerability | Location |
|----|--------------|----------|
| **SEC-06** | Path traversal in evidence upload | `dashboard/complaint_form.py:103` |
| **SEC-07** | Arbitrary file read via evidence hashing | `processing/evidence_manager.py`, `evidence_hash.py` |
| **SEC-08** | Cleartext HTTP for GeoIP queries | `processing/geoip_lookup.py:32` |
| **SEC-09** | No authentication on dashboard pages | All `dashboard/*.py` |
| **SEC-10** | No rate limiting | `dashboard/login.py`, `backend/app/api/v1/complaints.py` |
| **SEC-11** | Non-cryptographic PRNG for passwords | `processing/officer_account_generator.py:18` |
| **SEC-12** | Full PII export without access control | `dashboard/export_complaints.py` |
| **SEC-13** | No brute-force protection | `processing/login_manager.py` |
| **SEC-14** | PII stored in plaintext | `backend/app/db/models/complaints.py` |

### 5.3 Medium

| ID | Vulnerability | Location |
|----|--------------|----------|
| **SEC-15** | Connection leak on every DB error | All processing modules (no try/finally) |
| **SEC-16** | Exception info leaked to users | Multiple dashboard pages (`st.error(str(exc))`) |
| **SEC-17** | User existence disclosure via audit logs | `processing/login_manager.py` (different messages for user-not-found vs wrong-password) |
| **SEC-18** | No input length/content validation | All form submissions |
| **SEC-19** | XSS via `case_summary.py` (unescaped user text) | `processing/case_summary.py` |
| **SEC-20** | Evidence filename collision (no UUID/hashing) | `dashboard/complaint_form.py:103` |
| **SEC-21** | `contact_consent` never enforced | `backend/app/api/v1/complaints.py` |
| **SEC-22** | No token revocation | `backend/app/core/security.py` |

---

## 6. Technical Debt

### 6.1 Duplicate / Dead Code

| Category | Files | Issue |
|----------|-------|-------|
| **Triplicate prioritizer** | `case_prioritizer.py`, `incident_engine.py`, `incident_intelligence.py` | Three modules doing identical risk_score → priority mapping |
| **Duplicate timeline systems** | `timeline_logger.py` → `complaints.db/case_timeline` vs `case_timeline.py` → `timeline.db/timeline` | Different databases, different schemas, no reconciliation |
| **Duplicate schema viewer** | `database/show_all_columns.py`, `database/show_complaint_schema.py` | 100% identical code |
| **Duplicate fusion dashboard** | `cyber_fusion_center.py`, `cyber_fusion_v2.py`, `case_command_center.py` | Overlapping complaint-display pages with near-identical logic |
| **Duplicate victim pages** | `my_complaints.py`, `track_complaint.py`, `victim_dashboard.py` | Three pages showing victim's own complaints |
| **Duplicate officer workspace** | `officer_portal.py`, `officer_case_workspace.py` | Portal has more features; workspace is a subset |
| **Duplicate scoring** | `threat_score.py` vs `threat_score_v2.py`, `intelligence_score.py` vs `threat_confidence.py` | Overlapping scoring logic |
| **Duplicate trend/forecast SQL** | `threat_trend_engine.py`, `threat_forecast_engine.py` | Identical SQL queries |
| **Duplicate IOCs dict lookup** | `hash_intelligence.py`, `domain_intelligence.py`, `email_intelligence.py`, `reputation_lookup.py` | Four modules following same hardcoded-dict-return-DataFrame pattern |
| **Orphaned init table** | `create_chain_db.py` creates `custody` table; `chain_of_custody.py` creates `custody_log` | Different names, different schemas, same DB file |
| **Dead RBAC module** | `rbac.py` | Defined but never imported or called |
| **Dead backup logic** | `backup_manager.py` | Only backs up `cybercrime.db`, not other databases |
| **Dead test script** | `collectors/test_cve_feed.py` | Test in wrong directory, uses deprecated NVD RSS |
| **Dead backup collector** | `collectors/rss_collector_backup.py` | No error handling, no dedup, no function encapsulation |
| **Dead full_system_check** | `processing/full_system_check.py` | Runs at module import, prints hardcoded "[PASS]" labels |
| **Dead project_audit** | `processing/project_audit.py` | Runs at module import, walks directory |
| **Dead `__main__` imports** | `entity_extractor.py:23` | Circular self-import crashes module on load |
| **~30 orphaned pages** | `dashboard/*.py` | Registered in `PAGES` dict but absent from `navigation.py` |

### 6.2 Anti-Patterns

| Pattern | Occurrences | Fix |
|---------|------------|-----|
| Hardcoded relative DB paths | Every processing module | Centralize in `config/settings.py` |
| `SELECT * FROM complaints` | ~40 modules | Select only needed columns |
| `conn.close()` without `try/finally` | Every DB module | Use `with sqlite3.connect() as conn:` |
| `iterrows()` on DataFrames | ~20 modules | Vectorize with pandas operations |
| Bare `except:` or `except Exception` | ~30 locations | Catch specific exceptions |
| `unsafe_allow_html=True` with f-strings | `ui_components.py` (9 functions) | HTML-escape all interpolated values |
| f-string SQL queries | `ai_assistant.py`, `officer_recommender.py` | Use parameterized queries |
| Module-level code execution | `full_system_check.py`, `project_audit.py` | Wrap in `main()` with `__main__` guard |

---

## 7. Priority Classification

### CRITICAL — Must Fix Before Any Production Use

| # | Item | Type | Effort |
|---|------|------|--------|
| C1 | Fix SQL injection in `ai_assistant.py` | Security | 5 min |
| C2 | Fix SQL injection in `officer_recommender.py` | Security | 5 min |
| C3 | Replace hardcoded JWT `SECRET_KEY` with env-based secret | Security | 30 min |
| C4 | Change default admin password, add password strength validation | Security | 1 hr |
| C5 | Fix XSS in `threat_ticker.py` (HTML-escape titles) | Security | 15 min |
| C6 | Fix XSS in `ui_components.py` (HTML-escape all interpolated values) | Security | 2 hrs |
| C7 | Sanitize evidence filenames (UUID prefix, path validation) | Security | 1 hr |
| C8 | Fix broken dedup — add UNIQUE constraint on `intelligence_data.link` | Data Integrity | 30 min |
| C9 | Fix `entity_extractor.py` circular self-import (module crashes on load) | Bug | 5 min |
| C10 | Fix `investigation_panel.py` broken `report_generator` import | Bug | 15 min |

### HIGH — Fix Before Extended Use

| # | Item | Type | Effort |
|---|------|------|--------|
| H1 | Add authentication to all dashboard pages | Security | 1-2 days |
| H2 | Add role-based authorization enforcement (actually call `rbac.py`) | Security | 1 day |
| H3 | Add rate limiting (login, complaint creation, API) | Security | 1 day |
| H4 | Switch GeoIP to HTTPS | Security | 15 min |
| H5 | Add `try/finally` or context managers to all DB connections | Reliability | 2 hrs |
| H6 | Add error handling to all processing modules | Reliability | 4 hrs |
| H7 | Add request timeouts to VirusTotal API calls | Reliability | 30 min |
| H8 | Centralize DB paths in `config/settings.py` | Architecture | 2 hrs |
| H9 | Reconcile duplicate timeline systems | Data Integrity | 2 hrs |
| H10 | Fix chain-of-custody schema mismatch | Data Integrity | 1 hr |
| H11 | Add FOREIGN KEY constraints | Data Integrity | 2 hrs |
| H12 | Replace `SELECT *` with specific columns in all queries | Performance | 4 hrs |
| H13 | Fix O(n²) IOC correlation algorithms | Performance | 4 hrs |
| H14 | Use `secrets` instead of `random` for password generation | Security | 15 min |
| H15 | Add proper tests for dashboard pages | Quality | 1 week |

### MEDIUM — Improve Quality and Maintainability

| # | Item | Type | Effort |
|---|------|------|--------|
| M1 | Remove duplicate modules (3 prioritizers, 2 scoring, 2 trend engines) | Debt | 2 hrs |
| M2 | Remove dead/orphaned code (`rbac.py`, `rss_collector_backup.py`, etc.) | Debt | 1 hr |
| M3 | Remove or fix stub modules (20+ fake "intelligence" features) | Clarity | 2 hrs |
| M4 | Add missing pages to navigation or remove orphaned page registrations | UX | 1 hr |
| M5 | Use `config/settings.py` constants in `threat_matrix.py` and other pages | Consistency | 1 hr |
| M6 | Add input validation to all user-facing forms | Security | 4 hrs |
| M7 | Add NVD API key support and use actual CVSS scores | Data Quality | 2 hrs |
| M8 | Add connection pooling or at least reuse connections | Performance | 4 hrs |
| M9 | Vectorize `iterrows()` loops with pandas operations | Performance | 1 day |
| M10 | Add proper logging throughout (replace bare excepts) | Observability | 1 day |
| M11 | Add `.env` template with all required variables | DevOps | 30 min |
| M12 | Fix inconsistent risk thresholds across modules | Consistency | 2 hrs |

### LOW — Nice to Have

| # | Item | Type | Effort |
|---|------|------|--------|
| L1 | Add CI/CD pipeline (lint, typecheck, test) | Quality | 1 day |
| L2 | Add pre-commit hooks (ruff, mypy) | Quality | 2 hrs |
| L3 | Add `pytest-cov` and coverage reporting | Quality | 2 hrs |
| L4 | Migrate dashboard to proper Python package structure | Architecture | 1 week |
| L5 | Add async support to processing layer | Performance | 1 week |
| L6 | Implement Redis caching for API results | Performance | 2 days |
| L7 | Implement real ML/NLP for threat classification | Feature | 2 weeks |
| L8 | Implement real forecasting (time-series models) | Feature | 1 week |
| L9 | Implement real fraud ring detection (graph analysis) | Feature | 1 week |
| L10 | Add geographic heatmap (real choropleth, not bar chart) | UX | 2 hrs |
| L11 | Add auto-refresh for live threat feed | UX | 1 day |
| L12 | Migrate SQLite → PostgreSQL for dashboard (match backend) | Architecture | 1 week |

---

## 8. Recommended Upgrade Roadmap

### Phase 1: Security Hardening (Week 1-2)

**Goal:** Eliminate critical vulnerabilities before any production deployment.

1. Fix SQL injections (C1, C2) — 10 minutes
2. Fix XSS vulnerabilities (C5, C6) — 1 day
3. Fix evidence path traversal (C7) — 1 hour
4. Replace hardcoded secrets (C3, C4) — 1 hour
5. Switch GeoIP to HTTPS (H4) — 15 minutes
6. Use `secrets` for password generation (H14) — 15 minutes
7. Add authentication gate to all dashboard pages (H1) — 1-2 days
8. Add rate limiting (H3) — 1 day
9. Add `.env` template (M11) — 30 minutes

### Phase 2: Data Integrity (Week 2-3)

**Goal:** Fix broken data flows and schema mismatches.

1. Fix dedup by adding UNIQUE constraint on `intelligence_data.link` (C8) — 30 min
2. Reconcile timeline systems (H9) — 2 hours
3. Fix chain-of-custody schema mismatch (H10) — 1 hour
4. Add FOREIGN KEY constraints (H11) — 2 hours
5. Centralize DB paths (H8) — 2 hours
6. Fix NVD CVE scoring to use actual CVSS (M7) — 2 hours
7. Fix inconsistent risk thresholds (M12) — 2 hours

### Phase 3: Reliability & Error Handling (Week 3-4)

**Goal:** Make the system robust enough for daily use.

1. Add `try/finally` to all DB connections (H5) — 2 hours
2. Add error handling to all processing modules (H6) — 4 hours
3. Add request timeouts (H7) — 30 minutes
4. Fix `entity_extractor.py` import crash (C9) — 5 min
5. Fix `investigation_panel.py` import (C10) — 15 min
6. Add logging throughout (M10) — 1 day
7. Remove orphaned/dead code (M1, M2, M3) — 1 day

### Phase 4: Performance & Scalability (Week 4-6)

**Goal:** System can handle real-world data volumes.

1. Replace `SELECT *` with specific columns (H12) — 4 hours
2. Fix O(n²) correlation algorithms (H13) — 4 hours
3. Vectorize `iterrows()` loops (M9) — 1 day
4. Add connection management/pooling (H8) — 4 hours
5. Add API response caching (L6) — 2 days

### Phase 5: Quality & Testing (Week 6-8)

**Goal:** Automated quality assurance.

1. Add pytest for processing modules (H15) — 1 week
2. Add linting (ruff) and typechecking (mypy) (L1, L2) — 1 day
3. Add CI pipeline (L1) — 1 day
4. Add coverage reporting (L3) — 2 hours

### Phase 6: Feature Completion (Month 3+)

**Goal:** Replace stubs with real implementations.

1. Replace hash/domain/email intelligence stubs with real API integrations
2. Implement real threat clustering (NLP/ML)
3. Implement real fraud ring detection (graph analysis)
4. Implement real forecasting (time-series)
5. Add real-time monitoring (WebSocket auto-refresh)
6. Implement MISP/OpenCTI integrations (already configured but unused)
7. Migrate dashboard to proper package structure

---

## Appendix A: Module Count Summary

| Directory | Total Files | Functional | Stubs/Mocks | Dead Code |
|-----------|------------|------------|-------------|-----------|
| `dashboard/` | 95 | ~60 | ~5 | ~30 orphaned |
| `processing/` | 118 | ~50 | ~25 | ~10 |
| `collectors/` | 9 | 5 | 0 | 4 |
| `backend/app/` | 14 | 8 | 2 | 4 |
| `backend/tests/` | 6 | 6 | 0 | 0 |
| `database/` | 11 | 6 | 0 | 5 |
| **Total** | **253** | **~135** | **~32** | **~53** |

Approximately **53% of modules are functional, 13% are stubs, and 21% are dead/orphaned code.**

## Appendix B: All External API Dependencies

| API | Module | Auth | Timeout | Rate Limit | Status |
|-----|--------|------|---------|------------|--------|
| VirusTotal v3 | `virustotal_lookup.py` | API key (env) | **None** | **Not enforced** | Configured but key may be None |
| ip-api.com | `geoip_lookup.py` | None (free tier) | 10s | 45/min (free) | Working (HTTP only) |
| python-whois | `whois_lookup.py` | N/A (protocol) | **None** | Server-dependent | Working |
| NVD REST API 2.0 | `cve_collector.py` | None (unauthenticated) | 60s | 5/30s (unauth) | Working but throttled |
| CISA news feed | `cisa_collector.py` | None | **None** | None | Working |
| The Hacker News RSS | `rss_collector.py` | None | **None** | None | Working |
| BleepingComputer RSS | `rss_collector.py` | None | **None** | None | Working |
| MISP | (not implemented) | API key (config) | N/A | N/A | Config only |
| OpenCTI | (not implemented) | Token (config) | N/A | N/A | Config only |
| Shodan | (not implemented) | API key (config) | N/A | N/A | Config only |
