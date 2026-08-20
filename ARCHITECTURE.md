# CyberIntelX — Production Architecture

## Table of Contents

1. [Current Architecture Evaluation](#1-current-architecture-evaluation)
2. [Target Architecture](#2-target-architecture)
3. [Database Schema](#3-database-schema)
4. [Module Organization & Service Layer](#4-module-organization--service-layer)
5. [Incremental Migration Plan](#5-incremental-migration-plan)
6. [API Design](#6-api-design)
7. [Background Workers & Scheduled Collectors](#7-background-workers--scheduled-collectors)
8. [Search](#8-search)
9. [Real-time Notifications](#9-real-time-notifications)
10. [Disaster Recovery](#10-disaster-recovery)

---

## 1. Current Architecture Evaluation

### 1.1 What Exists Today

Two completely isolated applications share a single Git repo but share zero code:

| | Streamlit Dashboard | FastAPI Backend |
|---|---|---|
| Entry | `dashboard/app.py` | `backend/app/main.py` |
| Database | 10 SQLite files | PostgreSQL (async) |
| Auth | Session-state + bcrypt | JWT + bearer tokens |
| Dependencies | `requirements.txt` (106 pkgs) | `backend/requirements.txt` (16 pkgs) |
| Tests | None | 19 pytest tests |

### 1.2 Current Strengths

| Strength | Details |
|----------|---------|
| Real complaint pipeline | Victim submission → risk scoring → officer assignment → timeline → evidence chain works end-to-end |
| Real threat collection | RSS, CISA, and CVE collectors fetch live data from The Hacker News, Bleeping Computer, CISA, and NVD |
| Real external APIs | VirusTotal, WHOIS, and GeoIP lookups are properly implemented |
| PDF report generation | `reportlab`-based reports generated from real database data |
| Backend service layer | `ComplaintService` has proper status transition validation, audit logging, evidence upload |
| Backend test suite | 19 tests covering complaints, status transitions, rate limiting, isolation |
| Bcrypt password hashing | Both systems properly hash passwords |
| Audit logging | `audit.db` tracks user actions |

### 1.3 Current Weaknesses — Critical

| # | Weakness | Impact |
|---|----------|--------|
| 1 | **10 SQLite databases with zero foreign keys** | No referential integrity. Orphaned records accumulate. Cascade deletes impossible. |
| 2 | **Two parallel complaint systems** | Complaints filed via Streamlit never appear in PostgreSQL and vice versa. Data is permanently fragmented. |
| 3 | **No connection management** | Every function opens/closes its own `sqlite3.connect()`. In Streamlit's rerun model, a single page load opens 5-15 connections. No pooling. |
| 4 | **Schema drift via ad-hoc ALTER TABLE scripts** | 7 migration scripts (`add_status_column.py`, `add_case_fields.py`, etc.) must be run manually and in order. Re-running `init_db.py` creates a stale schema. |
| 5 | **Duplicate tables for same data** | `timeline.db.timeline` AND `complaints.db.case_timeline` both exist. `chain_of_custody.db.custody` AND `chain_of_custody.db.custody_log` both exist. |
| 6 | **No ORM for dashboard** | 96 raw `sqlite3.connect()` calls across ~50 files. Every SQL string is hand-written. No type safety. No schema validation. |
| 7 | **37+ dead/orphaned modules** | Never imported by anything. Waste developer attention. |
| 8 | **Import gymnastics** | `sys.path.insert(0, ROOT_DIR)` and `sys.path.append("processing")` make dependency graph invisible to tools. |
| 9 | **No background job system** | Collectors run as subprocesses via `subprocess.run()`. No retry, no scheduling, no monitoring, no queue. |
| 10 | **No full-text search** | Every search is `LIKE '%term%'` on SQLite. No indexing, no ranking, no search across complaint + intelligence data. |

### 1.4 Current Weaknesses — High

| # | Weakness | Impact |
|---|----------|--------|
| 11 | **No RBAC enforcement** | `processing/rbac.py` exists but is never imported. Only `ADMIN_ONLY_PAGES` set in `app.py`. |
| 12 | **No real-time anything** | No WebSocket, no SSE, no push notifications. Users must refresh pages. |
| 13 | **No evidence integrity verification** | Evidence is stored as files with SHA-256 hashes, but no automated verification that files haven't been tampered with. |
| 14 | **No disaster recovery** | No backup automation, no point-in-time recovery, no replication. |
| 15 | **Flat processing directory** | 118 files in a single directory with no categorization. Near-duplicates everywhere (`ioc_reputation.py`, `ioc_reputation_v2.py`, `ioc_reputation_engine.py`). |
| 16 | **All scoring is fake** | Keyword counting, hardcoded lookups, static templates. No ML, no NLP, no real threat intelligence. |
| 17 | **`config/settings.py` is dead** | Defines DB paths but no module imports it. Every file hardcodes `"database/cybercrime.db"`. |
| 18 | **No API for dashboard** | Streamlit is the only interface. No programmatic access to dashboard functionality. |

### 1.5 Dependency Conflicts

The two `requirements.txt` files pin conflicting versions:
- `uvicorn`: 0.49.0 (dashboard) vs 0.30.0 (backend)
- `httpx`: 0.28.1 (dashboard) vs 0.27.0 (backend)
- `pydantic`: 2.13.4 (dashboard) vs 2.9.0 (backend)

These must remain in separate virtualenvs until unified.

---

## 2. Target Architecture

### 2.1 Architecture Principles

1. **Single database** — PostgreSQL as the sole datastore. SQLite eliminated entirely.
2. **Single API** — FastAPI serves both the dashboard (via internal calls) and external clients.
3. **Service layer** — All business logic in service classes. Dashboard and API are thin wrappers.
4. **Event-driven** — Decoupled components communicate via events (complaint created → auto-assign, alert generated → notify officer).
5. **Incremental** — Each phase delivers working software. No Big Bang rewrite.

### 2.2 Target System Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PRESENTATION LAYER                           │
│                                                                     │
│  ┌──────────────────┐    ┌──────────────────┐    ┌──────────────┐  │
│  │  Streamlit UI     │    │  FastAPI REST    │    │  CLI Tools   │  │
│  │  (dashboard/)     │    │  (backend/api/)  │    │  (scripts/)  │  │
│  └────────┬─────────┘    └────────┬─────────┘    └──────┬───────┘  │
│           │                       │                      │          │
└───────────┼───────────────────────┼──────────────────────┼──────────┘
            │                       │                      │
            ▼                       ▼                      ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         SERVICE LAYER                               │
│                                                                     │
│  ┌─────────────┐ ┌──────────────┐ ┌──────────────┐ ┌────────────┐ │
│  │ Complaint    │ │ Intelligence │ │ Investigation│ │ User &     │ │
│  │ Service      │ │ Service      │ │ Service      │ │ Auth Svc   │ │
│  └──────┬──────┘ └──────┬───────┘ └──────┬───────┘ └─────┬──────┘ │
│         │                │                │                │        │
│  ┌──────┴──────┐ ┌──────┴───────┐ ┌──────┴───────┐ ┌─────┴──────┐ │
│  │ Evidence     │ │ Threat       │ │ Case         │ │ Alert      │ │
│  │ Service      │ │ Intel Svc    │ │ Mgmt Svc     │ │ Service    │ │
│  └──────┬──────┘ └──────┬───────┘ └──────┬───────┘ └─────┬──────┘ │
│         │                │                │                │        │
│  ┌──────┴──────┐ ┌──────┴───────┐ ┌──────┴───────┐ ┌─────┴──────┐ │
│  │ Report       │ │ Analytics    │ │ Search       │ │ Graph      │ │
│  │ Service      │ │ Service      │ │ Service      │ │ Service    │ │
│  └─────────────┘ └──────────────┘ └──────────────┘ └────────────┘ │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        EVENT BUS                                    │
│                                                                     │
│  complaint.created → auto_assign + timeline + audit                 │
│  evidence.uploaded → hash_verify + chain_of_custody                 │
│  alert.generated   → notify_officer + audit                         │
│  intel.collected   → score + classify + alert_check                 │
│  status.changed    → timeline + audit + notify_victim               │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        DATA LAYER                                   │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                    PostgreSQL                                │   │
│  │                                                              │   │
│  │  users  │ officers  │ complaints │ investigations │ evidence  │   │
│  │  sessions│ audit_log │ timeline   │ iocs          │ intel_data│   │
│  │  alerts  │ campaigns │ threat_actors │ relationships │ ...   │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                     │
│  ┌──────────────────┐  ┌──────────────────┐  ┌─────────────────┐   │
│  │  Redis            │  │  File Storage     │  │  Full-Text      │   │
│  │  (cache, queue,   │  │  (evidence files, │  │  Search Index   │   │
│  │   sessions, pub/  │  │   reports, exports)│  │  (PostgreSQL    │   │
│  │   sub)            │  │                   │  │   tsvector)     │   │
│  └──────────────────┘  └──────────────────┘  └─────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      BACKGROUND WORKERS                             │
│                                                                     │
│  ┌─────────────┐ ┌──────────────┐ ┌──────────────┐ ┌────────────┐ │
│  │  RSS/CISA/   │ │  Score       │ │  Alert       │ │  Report    │ │
│  │  CVE         │ │  Computation │ │  Evaluation  │ │  Generation│ │
│  │  Collectors  │ │  Worker      │ │  Worker      │ │  Worker    │ │
│  └─────────────┘ └──────────────┘ └──────────────┘ └────────────┘ │
│                                                                     │
│  ┌─────────────┐ ┌──────────────┐ ┌──────────────┐                 │
│  │  Entity      │ │  Campaign    │ │  Cleanup &   │                 │
│  │  Resolution  │ │  Detection   │ │  Maintenance │                 │
│  │  Worker      │ │  Worker      │ │  Worker      │                 │
│  └─────────────┘ └──────────────┘ └──────────────┘                 │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.3 Key Architectural Decisions

| Decision | Rationale |
|----------|-----------|
| **PostgreSQL over SQLite** | Foreign keys, concurrent access, full-text search (tsvector), JSONB, array types, LISTEN/NOTIFY for real-time, mature backup ecosystem |
| **Single database** | Eliminates the 10-DB fragmentation. All relationships are enforceable. Cross-domain queries are trivial. |
| **FastAPI as the sole API** | Streamlit calls services through FastAPI's internal client (httpx.AsyncClient). External integrations use the same API. One auth layer. |
| **Service layer pattern** | Business logic lives in service classes, not in Streamlit pages or API routes. Enables testing, reuse, and the eventual migration from Streamlit to a proper frontend. |
| **Event bus for decoupling** | `complaint.created` triggers auto-assignment, timeline logging, and audit without tight coupling. New subscribers can be added without modifying the publisher. |
| **PostgreSQL tsvector for search** | No external search engine (Elasticsearch) needed at this scale. PostgreSQL's built-in full-text search handles complaint text, intelligence articles, and IOC lookups. |
| **Redis for caching + pub/sub** | Session cache, rate limiting, dashboard KPI cache, real-time notifications via pub/sub, and background job queue. |

---

## 3. Database Schema

### 3.1 Schema Overview — 14 Core Tables

All tables use PostgreSQL. UUID primary keys for cross-system compatibility. Timestamps are `TIMESTAMPTZ`. Soft deletes via `deleted_at` column.

```sql
-- ============================================================
-- DOMAIN 1: USERS & ACCESS
-- ============================================================

CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username        VARCHAR(100) UNIQUE NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(50) NOT NULL CHECK (role IN (
                        'admin', 'officer', 'analyst', 'victim', 'viewer'
                    )),
    full_name       VARCHAR(255),
    email           VARCHAR(255),
    mobile          VARCHAR(20),
    is_active       BOOLEAN DEFAULT TRUE,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ
);

CREATE TABLE sessions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    token_hash      VARCHAR(255) NOT NULL,
    ip_address      INET,
    user_agent      TEXT,
    expires_at      TIMESTAMPTZ NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    revoked_at      TIMESTAMPTZ
);

CREATE TABLE audit_logs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID REFERENCES users(id),
    action          VARCHAR(100) NOT NULL,
    resource_type   VARCHAR(100),
    resource_id     UUID,
    details         JSONB,
    ip_address      INET,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_audit_user ON audit_logs(user_id);
CREATE INDEX idx_audit_action ON audit_logs(action);
CREATE INDEX idx_audit_created ON audit_logs(created_at);
CREATE INDEX idx_audit_resource ON audit_logs(resource_type, resource_id);

-- ============================================================
-- DOMAIN 2: OFFICERS & ORGANIZATION
-- ============================================================

CREATE TABLE officers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID UNIQUE REFERENCES users(id),
    name            VARCHAR(255) NOT NULL,
    rank            VARCHAR(100),
    department      VARCHAR(100),
    specialization  VARCHAR(100),
    badge_number    VARCHAR(50) UNIQUE,
    phone           VARCHAR(20),
    email           VARCHAR(255),
    status          VARCHAR(50) DEFAULT 'active' CHECK (status IN (
                        'active', 'inactive', 'on_leave', 'suspended'
                    )),
    max_cases       INTEGER DEFAULT 20,
    current_cases   INTEGER DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE teams (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(255) NOT NULL UNIQUE,
    description     TEXT,
    lead_officer_id UUID REFERENCES officers(id),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE team_members (
    team_id         UUID REFERENCES teams(id) ON DELETE CASCADE,
    officer_id      UUID REFERENCES officers(id) ON DELETE CASCADE,
    role            VARCHAR(50) DEFAULT 'member',
    joined_at       TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (team_id, officer_id)
);

-- ============================================================
-- DOMAIN 3: COMPLAINTS & CASES
-- ============================================================

CREATE TABLE complaints (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reference_number VARCHAR(20) UNIQUE NOT NULL,  -- CIX-2026-000001

    -- Victim info
    victim_user_id  UUID REFERENCES users(id),
    victim_name     VARCHAR(255) NOT NULL,
    victim_email    VARCHAR(255),
    victim_phone    VARCHAR(20),
    victim_state    VARCHAR(100),

    -- Complaint details
    category        VARCHAR(100) NOT NULL,
    sub_category    VARCHAR(100),
    description     TEXT NOT NULL,
    risk_score      INTEGER DEFAULT 0 CHECK (risk_score BETWEEN 0 AND 100),

    -- Status & assignment
    status          VARCHAR(50) DEFAULT 'submitted' CHECK (status IN (
                        'submitted', 'under_review', 'verified',
                        'case_opened', 'investigating', 'evidence_review',
                        'escalated', 'resolved', 'closed', 'rejected'
                    )),
    priority        VARCHAR(20) DEFAULT 'medium' CHECK (priority IN (
                        'critical', 'high', 'medium', 'low'
                    )),
    assigned_officer_id UUID REFERENCES officers(id),
    assigned_team_id    UUID REFERENCES teams(id),

    -- Metadata
    source          VARCHAR(50) DEFAULT 'web',  -- web, api, email, phone
    is_duplicate    BOOLEAN DEFAULT FALSE,
    duplicate_of    UUID REFERENCES complaints(id),

    -- Full-text search
    search_vector   TSVECTOR,

    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    closed_at       TIMESTAMPTZ,
    deleted_at      TIMESTAMPTZ
);

CREATE INDEX idx_complaints_status ON complaints(status);
CREATE INDEX idx_complaints_category ON complaints(category);
CREATE INDEX idx_complaints_officer ON complaints(assigned_officer_id);
CREATE INDEX idx_complaints_risk ON complaints(risk_score DESC);
CREATE INDEX idx_complaints_created ON complaints(created_at DESC);
CREATE INDEX idx_complaints_ref ON complaints(reference_number);
CREATE INDEX idx_complaints_search ON complaints USING GIN(search_vector);

-- Trigger to auto-update search_vector
CREATE OR REPLACE FUNCTION complaints_search_trigger() RETURNS trigger AS $$
BEGIN
    NEW.search_vector :=
        setweight(to_tsvector('english', COALESCE(NEW.victim_name, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(NEW.category, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(NEW.description, '')), 'B') ||
        setweight(to_tsvector('english', COALESCE(NEW.victim_state, '')), 'C');
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_complaints_search
    BEFORE INSERT OR UPDATE ON complaints
    FOR EACH ROW EXECUTE FUNCTION complaints_search_trigger();

-- ============================================================
-- DOMAIN 4: EVIDENCE & FORENSICS
-- ============================================================

CREATE TABLE evidence (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    complaint_id    UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    filename        VARCHAR(500) NOT NULL,
    original_name   VARCHAR(500) NOT NULL,
    mime_type       VARCHAR(100),
    file_size       BIGINT,
    sha256_hash     VARCHAR(64) NOT NULL,
    sha1_hash       VARCHAR(40),
    md5_hash        VARCHAR(32),
    storage_path    TEXT NOT NULL,
    uploaded_by     UUID REFERENCES users(id),
    description     TEXT,
    is_verified     BOOLEAN DEFAULT FALSE,
    verified_at     TIMESTAMPTZ,
    verified_by     UUID REFERENCES users(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ
);

CREATE INDEX idx_evidence_complaint ON evidence(complaint_id);

CREATE TABLE chain_of_custody (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    evidence_id     UUID NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
    complaint_id    UUID NOT NULL REFERENCES complaints(id),
    action          VARCHAR(100) NOT NULL,  -- collected, transferred, analyzed, stored
    actor_id        UUID REFERENCES users(id),
    actor_name      VARCHAR(255),
    notes           TEXT,
    location        VARCHAR(255),
    hash_at_time    VARCHAR(64),  -- hash when this action occurred
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_custody_evidence ON chain_of_custody(evidence_id);
CREATE INDEX idx_custody_complaint ON chain_of_custody(complaint_id);

CREATE TABLE forensic_analyses (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    evidence_id     UUID NOT NULL REFERENCES evidence(id),
    complaint_id    UUID NOT NULL REFERENCES complaints(id),
    analyst_id      UUID REFERENCES users(id),
    analysis_type   VARCHAR(100) NOT NULL,  -- hash_analysis, metadata_extraction, malware_scan, etc.
    tool_used       VARCHAR(100),
    result          JSONB,
    summary         TEXT,
    status          VARCHAR(50) DEFAULT 'pending',
    started_at      TIMESTAMPTZ,
    completed_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- DOMAIN 5: TIMELINE & CASE MANAGEMENT
-- ============================================================

CREATE TABLE case_timeline (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    complaint_id    UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    event_type      VARCHAR(100) NOT NULL,  -- status_change, note_added, evidence_uploaded, etc.
    title           VARCHAR(255) NOT NULL,
    description     TEXT,
    actor_id        UUID REFERENCES users(id),
    actor_name      VARCHAR(255),
    old_value       TEXT,
    new_value       TEXT,
    metadata        JSONB,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_timeline_complaint ON case_timeline(complaint_id);
CREATE INDEX idx_timeline_created ON case_timeline(created_at);

CREATE TABLE investigation_notes (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    complaint_id    UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    author_id       UUID REFERENCES users(id),
    author_name     VARCHAR(255),
    note_type       VARCHAR(50) DEFAULT 'general',  -- general, finding, hypothesis, conclusion
    content         TEXT NOT NULL,
    is_confidential BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    deleted_at      TIMESTAMPTZ
);

CREATE INDEX idx_notes_complaint ON investigation_notes(complaint_id);

-- ============================================================
-- DOMAIN 6: IOCs & THREAT INTELLIGENCE
-- ============================================================

CREATE TABLE iocs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    value           TEXT NOT NULL,
    type            VARCHAR(50) NOT NULL CHECK (type IN (
                        'ip', 'domain', 'url', 'hash_md5', 'hash_sha1',
                        'hash_sha256', 'email', 'filename', 'mutex', 'registry'
                    )),
    threat_score    INTEGER DEFAULT 0 CHECK (threat_score BETWEEN 0 AND 100),
    confidence      INTEGER DEFAULT 0 CHECK (confidence BETWEEN 0 AND 100),
    is_malicious    BOOLEAN,
    first_seen      TIMESTAMPTZ DEFAULT NOW(),
    last_seen       TIMESTAMPTZ DEFAULT NOW(),
    source          VARCHAR(100),
    tags            TEXT[],
    metadata        JSONB,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (value, type)
);

CREATE INDEX idx_iocs_type ON iocs(type);
CREATE INDEX idx_iocs_score ON iocs(threat_score DESC);
CREATE INDEX idx_iocs_value ON iocs USING GIN(to_tsvector('english', value));

CREATE TABLE ioc_complaint_links (
    ioc_id          UUID REFERENCES iocs(id) ON DELETE CASCADE,
    complaint_id    UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    context         TEXT,  -- where in the complaint this IOC was found
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (ioc_id, complaint_id)
);

CREATE TABLE ioc_intel_links (
    ioc_id          UUID REFERENCES iocs(id) ON DELETE CASCADE,
    intelligence_id UUID NOT NULL REFERENCES intelligence_data(id) ON DELETE CASCADE,
    context         TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (ioc_id, intelligence_id)
);

-- ============================================================
-- DOMAIN 7: INTELLIGENCE DATA
-- ============================================================

CREATE TABLE intelligence_data (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source          VARCHAR(100) NOT NULL,  -- RSS, CISA, NVD, OSINT
    source_url      TEXT,
    title           TEXT NOT NULL,
    link            TEXT,
    description     TEXT,
    category        VARCHAR(100),  -- vulnerability, malware, phishing, etc.
    severity        VARCHAR(20),  -- critical, high, medium, low, info
    threat_score    INTEGER DEFAULT 0 CHECK (threat_score BETWEEN 0 AND 100),
    sentiment       VARCHAR(20),
    confidence      INTEGER DEFAULT 0,
    tags            TEXT[],
    cve_ids         TEXT[],
    mitre_techniques TEXT[],
    ioc_values      TEXT[],
    raw_data        JSONB,

    -- Full-text search
    search_vector   TSVECTOR,

    collected_at    TIMESTAMPTZ DEFAULT NOW(),
    published_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (link)
);

CREATE INDEX idx_intel_source ON intelligence_data(source);
CREATE INDEX idx_intel_severity ON intelligence_data(severity);
CREATE INDEX idx_intel_score ON intelligence_data(threat_score DESC);
CREATE INDEX idx_intel_collected ON intelligence_data(collected_at DESC);
CREATE INDEX idx_intel_search ON intelligence_data USING GIN(search_vector);
CREATE INDEX idx_intel_cve ON intelligence_data USING GIN(cve_ids);
CREATE INDEX idx_intel_tags ON intelligence_data USING GIN(tags);

CREATE OR REPLACE FUNCTION intel_search_trigger() RETURNS trigger AS $$
BEGIN
    NEW.search_vector :=
        setweight(to_tsvector('english', COALESCE(NEW.title, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(NEW.description, '')), 'B') ||
        setweight(to_tsvector('english', COALESCE(NEW.category, '')), 'C');
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_intel_search
    BEFORE INSERT OR UPDATE ON intelligence_data
    FOR EACH ROW EXECUTE FUNCTION intel_search_trigger();

-- ============================================================
-- DOMAIN 8: THREAT ACTORS & CAMPAIGNS
-- ============================================================

CREATE TABLE threat_actors (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(255) NOT NULL UNIQUE,
    aliases         TEXT[],
    country         VARCHAR(100),
    motivation      VARCHAR(100),  -- espionage, financial, hacktivism, etc.
    severity        VARCHAR(20),
    mitre_group_id  VARCHAR(20),  -- G0007, G0016, etc.
    description     TEXT,
    first_activity  DATE,
    last_activity   DATE,
    is_active       BOOLEAN DEFAULT TRUE,
    tags            TEXT[],
    source          VARCHAR(100),
    metadata        JSONB,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE campaigns (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(255) NOT NULL,
    threat_actor_id UUID REFERENCES threat_actors(id),
    description     TEXT,
    status          VARCHAR(50) DEFAULT 'active',
    severity        VARCHAR(20),
    target_sectors  TEXT[],
    target_countries TEXT[],
    start_date      DATE,
    end_date        DATE,
    tags            TEXT[],
    metadata        JSONB,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE campaign_iocs (
    campaign_id     UUID REFERENCES campaigns(id) ON DELETE CASCADE,
    ioc_id          UUID REFERENCES iocs(id) ON DELETE CASCADE,
    confidence      INTEGER DEFAULT 50,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (campaign_id, ioc_id)
);

-- ============================================================
-- DOMAIN 9: RELATIONSHIPS & GRAPH
-- ============================================================

CREATE TABLE relationships (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_type     VARCHAR(50) NOT NULL,  -- complaint, ioc, threat_actor, campaign, officer, etc.
    source_id       UUID NOT NULL,
    target_type     VARCHAR(50) NOT NULL,
    target_id       UUID NOT NULL,
    relationship    VARCHAR(100) NOT NULL,  -- uses, attributed_to, linked_to, part_of, etc.
    confidence      INTEGER DEFAULT 50,
    weight          REAL DEFAULT 1.0,
    metadata        JSONB,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (source_type, source_id, target_type, target_id, relationship)
);

CREATE INDEX idx_rel_source ON relationships(source_type, source_id);
CREATE INDEX idx_rel_target ON relationships(target_type, target_id);
CREATE INDEX idx_rel_type ON relationships(relationship);

-- ============================================================
-- DOMAIN 10: ALERTS & NOTIFICATIONS
-- ============================================================

CREATE TABLE alerts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    alert_type      VARCHAR(100) NOT NULL,  -- ioc_match, threshold, anomaly, scheduled
    severity        VARCHAR(20) NOT NULL,
    title           VARCHAR(255) NOT NULL,
    description     TEXT,
    source          VARCHAR(100),

    -- Polymorphic reference
    reference_type  VARCHAR(50),  -- complaint, ioc, intelligence_data, etc.
    reference_id    UUID,

    -- Assignment
    assigned_to     UUID REFERENCES users(id),
    acknowledged_at TIMESTAMPTZ,
    resolved_at     TIMESTAMPTZ,
    status          VARCHAR(50) DEFAULT 'open' CHECK (status IN (
                        'open', 'acknowledged', 'investigating', 'resolved', 'dismissed'
                    )),
    metadata        JSONB,

    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_alerts_status ON alerts(status);
CREATE INDEX idx_alerts_severity ON alerts(severity);
CREATE INDEX idx_alerts_assigned ON alerts(assigned_to);
CREATE INDEX idx_alerts_created ON alerts(created_at DESC);

CREATE TABLE notifications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    title           VARCHAR(255) NOT NULL,
    message         TEXT NOT NULL,
    notification_type VARCHAR(50) NOT NULL,
    reference_type  VARCHAR(50),
    reference_id    UUID,
    is_read         BOOLEAN DEFAULT FALSE,
    read_at         TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_notif_user ON notifications(user_id, is_read);

-- ============================================================
-- DOMAIN 11: RISK & SCORING CONFIGURATION
-- ============================================================

CREATE TABLE scoring_rules (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rule_type       VARCHAR(50) NOT NULL,  -- keyword, weight, external_api, ml_model
    category        VARCHAR(100),  -- complaint, intelligence, ioc
    name            VARCHAR(255) NOT NULL,
    description     TEXT,
    config          JSONB NOT NULL,  -- flexible config per rule type
    weight          REAL DEFAULT 1.0,
    is_active       BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE severity_thresholds (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    context         VARCHAR(100) NOT NULL,  -- complaint_risk, ioc_score, intel_score, etc.
    level           VARCHAR(20) NOT NULL,
    min_score       INTEGER NOT NULL,
    max_score       INTEGER NOT NULL,
    color           VARCHAR(7),
    description     TEXT,
    UNIQUE (context, level)
);

-- ============================================================
-- DOMAIN 12: SEARCH & ANALYTICS MATERIALIZED VIEWS
-- ============================================================

CREATE MATERIALIZED VIEW mv_complaint_stats AS
SELECT
    category,
    status,
    priority,
    DATE_TRUNC('day', created_at) AS day,
    COUNT(*) AS total,
    AVG(risk_score) AS avg_risk,
    MAX(risk_score) AS max_risk,
    COUNT(DISTINCT assigned_officer_id) AS officers_involved
FROM complaints
WHERE deleted_at IS NULL
GROUP BY category, status, priority, DATE_TRUNC('day', created_at);

CREATE UNIQUE INDEX idx_mv_complaint_stats ON mv_complaint_stats(category, status, priority, day);

CREATE MATERIALIZED VIEW mv_intel_trends AS
SELECT
    source,
    category,
    severity,
    DATE_TRUNC('day', collected_at) AS day,
    COUNT(*) AS total,
    AVG(threat_score) AS avg_score
FROM intelligence_data
GROUP BY source, category, severity, DATE_TRUNC('day', collected_at);

CREATE UNIQUE INDEX idx_mv_intel_trends ON mv_intel_trends(source, category, severity, day);
```

### 3.2 Schema — What Changed From Current

| Current (10 SQLite DBs) | Target (1 PostgreSQL) | Change |
|---|---|---|
| `users.db.users` | `users` | Added UUID PK, soft delete, timestamps |
| `users.db.sessions` | `sessions` | Added `token_hash`, `ip_address`, `expires_at` |
| `audit.db.audit_logs` | `audit_logs` | Added `resource_type/id`, JSONB details |
| `officers.db.officers` | `officers` | Added `user_id` FK, `max_cases`, `current_cases` |
| *(doesn't exist)* | `teams`, `team_members` | New — team-based assignment |
| `complaints.db.complaints` | `complaints` | UUID PK, status enum, FK to officers, search_vector |
| `complaints.db.case_timeline` + `timeline.db.timeline` | `case_timeline` | **Merged** — single timeline table |
| `chain_of_custody.db.custody` + `custody_log` | `chain_of_custody` | **Merged** — single custody table |
| `evidence.db.evidence` | `evidence` | Added hashes, verification, MIME type |
| `cybercrime.db.intelligence_data` | `intelligence_data` | Added category, severity, FTS, tags, CVEs |
| *(doesn't exist)* | `iocs`, `ioc_complaint_links`, `ioc_intel_links` | New — proper IOC management |
| *(doesn't exist)* | `threat_actors`, `campaigns`, `campaign_iocs` | New — proper attribution |
| *(doesn't exist)* | `relationships` | New — graph/relationship analysis |
| `alert_engine` (computed, not stored) | `alerts`, `notifications` | New — persistent alerts & notifications |
| *(hardcoded in code)* | `scoring_rules`, `severity_thresholds` | New — configurable scoring |
| *(doesn't exist)* | `mv_complaint_stats`, `mv_intel_trends` | New — materialized views for analytics |

---

## 4. Module Organization & Service Layer

### 4.1 Directory Structure (Target)

```
CyberIntelX/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI app factory
│   │   ├── core/
│   │   │   ├── config.py              # Pydantic settings
│   │   │   ├── security.py            # JWT, password hashing
│   │   │   ├── deps.py                # FastAPI dependency injection
│   │   │   └── events.py              # Event bus (real implementation)
│   │   ├── db/
│   │   │   ├── session.py             # Async SQLAlchemy engine
│   │   │   └── models/
│   │   │       ├── base.py            # Base model, mixins
│   │   │       ├── user.py            # User, Session models
│   │   │       ├── complaint.py       # Complaint model
│   │   │       ├── evidence.py        # Evidence, ChainOfCustody models
│   │   │       ├── intelligence.py    # IntelligenceData, IOC models
│   │   │       ├── threat_actor.py    # ThreatActor, Campaign models
│   │   │       ├── alert.py           # Alert, Notification models
│   │   │       └── relationship.py    # Relationship model
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── complaints.py      # Complaint CRUD + status
│   │   │       ├── evidence.py        # Evidence upload/download
│   │   │       ├── intelligence.py    # Intel queries + search
│   │   │       ├── iocs.py            # IOC CRUD + enrichment
│   │   │       ├── alerts.py          # Alert management
│   │   │       ├── search.py          # Full-text search endpoint
│   │   │       ├── analytics.py       # Dashboard aggregations
│   │   │       ├── reports.py         # Report generation
│   │   │       ├── users.py           # User management
│   │   │       └── admin.py           # Admin-only endpoints
│   │   ├── services/
│   │   │   ├── complaint_service.py   # Complaint business logic
│   │   │   ├── evidence_service.py    # Evidence + chain of custody
│   │   │   ├── intel_service.py       # Intelligence CRUD + scoring
│   │   │   ├── ioc_service.py         # IOC management + enrichment
│   │   │   ├── alert_service.py       # Alert generation + routing
│   │   │   ├── threat_actor_service.py # Actor + campaign management
│   │   │   ├── search_service.py      # Full-text search
│   │   │   ├── analytics_service.py   # Aggregations + materialized views
│   │   │   ├── report_service.py      # PDF/HTML report generation
│   │   │   ├── scoring_service.py     # Configurable risk scoring
│   │   │   ├── graph_service.py       # Relationship/graph queries
│   │   │   ├── notification_service.py # Push + in-app notifications
│   │   │   └── auth_service.py        # Auth + session management
│   │   └── workers/
│   │       ├── scheduler.py           # APScheduler / cron orchestration
│   │       ├── collectors/
│   │       │   ├── rss_collector.py
│   │       │   ├── cisa_collector.py
│   │       │   ├── cve_collector.py
│   │       │   └── osint_collector.py
│   │       ├── processors/
│   │       │   ├── scoring_worker.py
│   │       │   ├── entity_resolver.py
│   │       │   ├── campaign_detector.py
│   │       │   ├── fraud_ring_detector.py
│   │       │   └── ioc_enricher.py
│   │       └── jobs/
│   │           ├── refresh_materialized_views.py
│   │           ├── cleanup_expired_sessions.py
│   │           └── backup_database.py
│   ├── alembic/                       # PostgreSQL migrations
│   ├── tests/                         # pytest suite
│   └── requirements.txt
│
├── dashboard/                         # Streamlit UI (thin wrapper)
│   ├── app.py                         # Entry point — routes to pages
│   ├── pages/                         # One file per page
│   │   ├── __init__.py
│   │   ├── home.py
│   │   ├── complaints/
│   │   │   ├── submit.py
│   │   │   ├── list.py
│   │   │   ├── detail.py
│   │   │   └── investigation.py
│   │   ├── intelligence/
│   │   │   ├── feed.py
│   │   │   ├── threat_wall.py
│   │   │   ├── ioc_workbench.py
│   │   │   └── reports.py
│   │   ├── analytics/
│   │   │   ├── executive.py
│   │   │   ├── trends.py
│   │   │   └── forecasts.py
│   │   ├── operations/
│   │   │   ├── officer_portal.py
│   │   │   ├── alerts.py
│   │   │   └── evidence.py
│   │   └── admin/
│   │       ├── users.py
│   │       ├── settings.py
│   │       └── audit.py
│   ├── components/                    # Shared Streamlit components
│   │   ├── __init__.py
│   │   ├── cards.py                   # KPI cards, metric cards
│   │   ├── charts.py                  # Plotly chart wrappers
│   │   ├── tables.py                  # Data table components
│   │   ├── forms.py                   # Reusable form patterns
│   │   └── layout.py                  # Headers, footers, sidebars
│   ├── api_client.py                  # httpx client → FastAPI backend
│   └── auth.py                        # Login/session handling
│
├── shared/                            # Shared code (importable by both)
│   ├── __init__.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── complaint.py               # Pydantic models for complaints
│   │   ├── evidence.py                # Pydantic models for evidence
│   │   ├── intelligence.py            # Pydantic models for intel
│   │   ├── ioc.py                     # Pydantic models for IOCs
│   │   ├── user.py                    # Pydantic models for users
│   │   ├── alert.py                   # Pydantic models for alerts
│   │   └── common.py                  # Shared types, enums, base models
│   ├── enums/
│   │   ├── __init__.py
│   │   └── types.py                   # All enums (ComplaintStatus, Role, etc.)
│   └── constants/
│       ├── __init__.py
│       ├── severity.py                # Severity thresholds
│       └── categories.py              # Complaint categories
│
├── config/
│   └── settings.py                    # Now imports from shared
│
├── evidence/                          # Evidence file storage
├── reports/                           # Generated reports
├── logs/                              # Application logs
├── alembic.ini                        # PostgreSQL migration config
├── setup_project.py                   # One-time project setup
├── requirements.txt                   # Unified dependencies
└── .env.example                       # Environment template
```

### 4.2 Service Layer Pattern

Every service follows the same contract:

```python
# Example: complaint_service.py

class ComplaintService:
    """All complaint business logic lives here.
    Called by: API routes, Streamlit pages, background workers.
    Never called directly by collectors or UI components.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_complaint(self, data: ComplaintCreate) -> Complaint:
        """Create complaint → assign risk → generate reference → emit event."""
        ...

    async def assign_officer(self, complaint_id: UUID) -> Officer | None:
        """Query officers by specialization + workload. Emit event."""
        ...

    async def update_status(
        self, complaint_id: UUID, new_status: str, actor_id: UUID
    ) -> Complaint:
        """Validate transition → update → timeline → audit → notify."""
        ...

    async def get_complaint(self, complaint_id: UUID) -> ComplaintDetail:
        """Full complaint with evidence, timeline, IOCs, notes."""
        ...
```

**Rules:**
- Services receive a database session via constructor injection
- Services never import Streamlit or FastAPI — they are framework-agnostic
- Services emit events via the event bus for cross-cutting concerns (audit, timeline, notifications)
- Services are tested with a real PostgreSQL test database

### 4.3 Event Bus

```python
# backend/app/core/events.py

class EventBus:
    """In-process event bus. Redis pub/sub for multi-worker in future."""

    def __init__(self):
        self._handlers: dict[str, list[Callable]] = {}

    def subscribe(self, event_type: str, handler: Callable):
        self._handlers.setdefault(event_type, []).append(handler)

    async def publish(self, event_type: str, payload: dict):
        for handler in self._handlers.get(event_type, []):
            await handler(payload)

# Usage:
event_bus = EventBus()

# In complaint_service.py:
await self.event_bus.publish("complaint.created", {
    "complaint_id": complaint.id,
    "category": complaint.category,
    "risk_score": complaint.risk_score,
})

# In handlers:
event_bus.subscribe("complaint.created", auto_assign_handler)
event_bus.subscribe("complaint.created", timeline_handler)
event_bus.subscribe("complaint.created", audit_handler)
event_bus.subscribe("complaint.created", notification_handler)
```

### 4.4 Streamlit → API Client

```python
# dashboard/api_client.py

import httpx
from shared.schemas.complaint import ComplaintCreate, ComplaintResponse

class CyberIntelXClient:
    """Thin client for Streamlit pages to call FastAPI services."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.client = httpx.AsyncClient(base_url=base_url)

    async def create_complaint(self, data: ComplaintCreate) -> ComplaintResponse:
        resp = await self.client.post("/api/v1/complaints", json=data.model_dump())
        resp.raise_for_status()
        return ComplaintResponse(**resp.json())

    async def search(self, query: str, filters: dict = None) -> list:
        resp = await self.client.get("/api/v1/search", params={"q": query, **(filters or {})})
        resp.raise_for_status()
        return resp.json()["results"]
```

---

## 5. Incremental Migration Plan

### Phase 0: Foundation (No Breaking Changes)

**Goal:** Set up PostgreSQL, shared schemas, and the event bus without touching any existing code.

| Step | Action | Risk | Effort |
|------|--------|------|--------|
| 0.1 | Install PostgreSQL locally. Create `cyberintelx` database. | None | 1 hr |
| 0.2 | Create `shared/` directory with Pydantic schemas and enums. These are new files, imported by nothing yet. | None | 1 day |
| 0.3 | Add `backend/app/db/models/` with SQLAlchemy models matching the target schema. Create Alembic migration `002_core_tables.py`. | None | 1 day |
| 0.4 | Add `backend/app/core/events.py` with the real EventBus implementation. | None | 0.5 day |
| 0.5 | Write a migration script `scripts/sqlite_to_postgres.py` that reads from all 10 SQLite DBs and inserts into PostgreSQL. Run it. Verify row counts match. | Low — read-only on SQLite | 1 day |

**Deliverable:** PostgreSQL running with full schema, populated from existing SQLite data. Old system untouched.

---

### Phase 1: Service Layer (Parallel to Current System)

**Goal:** Implement service classes that use PostgreSQL. Wire them to the FastAPI backend. Keep Streamlit pointing at SQLite.

| Step | Action | Risk | Effort |
|------|--------|------|--------|
| 1.1 | Implement `ComplaintService` against PostgreSQL models. | None | 1 day |
| 1.2 | Implement `EvidenceService` with chain of custody. | None | 1 day |
| 1.3 | Implement `AuthService` (users, sessions, JWT). | None | 1 day |
| 1.4 | Wire API routes to services. Run existing backend tests — they should pass against PostgreSQL. | Low | 1 day |
| 1.5 | Implement `IntelService`, `IOCService`, `AlertService`. | None | 2 days |
| 1.6 | Add new API routes for intelligence, IOCs, alerts, search. | None | 1 day |

**Deliverable:** FastAPI backend fully functional against PostgreSQL. All 19 existing tests pass. New endpoints available.

---

### Phase 2: Dashboard Dual-Read

**Goal:** Streamlit pages read from PostgreSQL (via API) while still writing to SQLite during transition.

| Step | Action | Risk | Effort |
|------|--------|------|--------|
| 2.1 | Create `dashboard/api_client.py` — httpx client for FastAPI. | None | 0.5 day |
| 2.2 | Migrate one read-only page (e.g., `threat_wall.py`) to read via API instead of direct SQLite. | Low | 0.5 day |
| 2.3 | Migrate `fusion_center_home.py` (executive dashboard) to read via API. | Low | 1 day |
| 2.4 | Migrate `complaint_analytics.py` to read via API. | Low | 0.5 day |
| 2.5 | Migrate all remaining read-only dashboard pages to API reads. | Low | 2 days |
| 2.6 | Migrate `complaint_form.py` to write via API (POST to `/api/v1/complaints`). SQLite write removed. | Medium | 1 day |
| 2.7 | Migrate `officer_portal.py` to write via API. | Medium | 1 day |
| 2.8 | Migrate `investigation_panel.py` to write via API. | Medium | 1 day |

**Deliverable:** Streamlit dashboard reads AND writes through FastAPI. SQLite is no longer written to. Old `processing/` modules are bypassed.

---

### Phase 3: Replace Fake Intelligence (Core Functionality)

**Goal:** Replace hardcoded IOC lookups, fake scoring, and static reports with real implementations.

| Step | Action | Effort |
|------|--------|--------|
| 3.1 | `ioc_service.py`: IOC CRUD + enrichment via VirusTotal API. | 2 days |
| 3.2 | `scoring_service.py`: Load rules from `scoring_rules` table. Replace keyword counting with configurable weighted scoring. | 1 day |
| 3.3 | Collector scoring: CVE collector reads CVSS from NVD response. CISA collector parses severity. RSS collector uses TextBlob sentiment. | 1 day |
| 3.4 | `report_service.py`: Dynamic report generation from DB aggregates. | 1 day |
| 3.5 | Campaign detection: Temporal clustering + shared IOC analysis (replace `GROUP BY category`). | 1 day |
| 3.6 | Fraud ring detection: Graph-based analysis using `relationships` table. | 1 day |
| 3.7 | Threat actor management: CRUD against `threat_actors` table. MITRE ATT&CK STIX import script. | 2 days |
| 3.8 | Relationship/graph service: Build and query the `relationships` table. | 1 day |

**Deliverable:** All intelligence features backed by real data and real APIs. No more hardcoded IOC lists.

---

### Phase 4: Background Workers & Scheduling

**Goal:** Replace subprocess-based collectors with a proper worker system.

| Step | Action | Effort |
|------|--------|--------|
| 4.1 | Add APScheduler or Celery with Redis broker. | 0.5 day |
| 4.2 | Implement `scheduler.py` — schedules collector runs, scoring refreshes, materialized view refresh. | 1 day |
| 4.3 | Migrate `rss_collector.py`, `cisa_collector.py`, `cve_collector.py` to worker functions. | 1 day |
| 4.4 | Implement `scoring_worker.py` — recalculates scores when new intel arrives. | 1 day |
| 4.5 | Implement `entity_resolver.py` — links IOCs to complaints and intelligence articles. | 1 day |
| 4.6 | Implement `campaign_detector.py` — scheduled job detects new campaigns from complaint clusters. | 1 day |
| 4.7 | Implement `refresh_materialized_views.py` — periodic refresh of analytics views. | 0.5 day |

**Deliverable:** All collection, scoring, and analysis runs as background workers. Dashboard shows fresh data without manual triggers.

---

### Phase 5: Search, Real-time, RBAC

**Goal:** Add full-text search, real-time notifications, and proper access control.

| Step | Action | Effort |
|------|--------|--------|
| 5.1 | `search_service.py`: PostgreSQL full-text search across complaints + intelligence + IOCs. API endpoint `/api/v1/search?q=...` | 1 day |
| 5.2 | Streamlit search page that calls the search API. | 0.5 day |
| 5.3 | WebSocket endpoint for real-time notifications. Streamlit `st.experimental_connection` or polling. | 1 day |
| 5.4 | `notification_service.py`: Push notifications on alert assignment, status changes. | 1 day |
| 5.5 | RBAC middleware: Role-based route protection in FastAPI. Permission checks in services. | 1 day |
| 5.6 | Audit logging middleware: Every API call logged to `audit_logs`. | 0.5 day |

**Deliverable:** Full-text search, real-time alerts, proper RBAC, complete audit trail.

---

### Phase 6: Disaster Recovery & Production Hardening

**Goal:** Make the system production-ready.

| Step | Action | Effort |
|------|--------|--------|
| 6.1 | Automated PostgreSQL backups (pg_dump cron + WAL archiving). | 0.5 day |
| 6.2 | Evidence file integrity verification job (re-hash stored files, compare to `sha256_hash`). | 0.5 day |
| 6.3 | Redis caching layer for dashboard KPIs and frequent queries. | 1 day |
| 6.4 | Rate limiting middleware (Redis-backed). | 0.5 day |
| 6.5 | Health check endpoints (`/health`, `/ready`). | 0.5 day |
| 6.6 | Structured logging (JSON logs → file + stdout). | 0.5 day |
| 6.7 | Docker Compose: PostgreSQL + Redis + FastAPI + Streamlit + worker. | 1 day |
| 6.8 | Remove all dead code (37+ files). Remove old SQLite DBs. Remove `sys.path` hacks. | 1 day |

**Deliverable:** Production-deployable system with backups, monitoring, containerization, and clean codebase.

---

## 6. API Design

### 6.1 Endpoint Summary

```
# Authentication
POST   /api/v1/auth/login              → JWT token
POST   /api/v1/auth/logout             → Invalidate session
GET    /api/v1/auth/me                  → Current user profile

# Complaints
POST   /api/v1/complaints              → Create complaint
GET    /api/v1/complaints              → List (filtered, paginated)
GET    /api/v1/complaints/{ref}        → Get by reference number
PUT    /api/v1/complaints/{ref}        → Update complaint
PUT    /api/v1/complaints/{ref}/status → Transition status
POST   /api/v1/complaints/{ref}/assign → Assign officer
GET    /api/v1/complaints/{ref}/timeline → Full timeline
GET    /api/v1/complaints/{ref}/notes  → Investigation notes
POST   /api/v1/complaints/{ref}/notes  → Add note

# Evidence
POST   /api/v1/complaints/{ref}/evidence       → Upload evidence
GET    /api/v1/complaints/{ref}/evidence        → List evidence
GET    /api/v1/evidence/{id}/download           → Download file
GET    /api/v1/evidence/{id}/custody            → Chain of custody
POST   /api/v1/evidence/{id}/verify             → Verify integrity
POST   /api/v1/complaints/{ref}/evidence/{id}/analyze → Forensic analysis

# Intelligence
POST   /api/v1/intelligence              → Ingest article
GET    /api/v1/intelligence              → List (filtered, paginated)
GET    /api/v1/intelligence/{id}         → Get article
PUT    /api/v1/intelligence/{id}         → Update (re-score, re-classify)

# IOCs
POST   /api/v1/iocs                      → Create/lookup IOC
GET    /api/v1/iocs                      → List (filtered, paginated)
GET    /api/v1/iocs/{id}                 → Get IOC with enrichment
POST   /api/v1/iocs/{id}/enrich          → Trigger enrichment
GET    /api/v1/iocs/{id}/links           → Linked complaints + intel
POST   /api/v1/iocs/extract              → Extract from text

# Threat Actors & Campaigns
GET    /api/v1/threat-actors             → List
POST   /api/v1/threat-actors             → Create
GET    /api/v1/threat-actors/{id}        → Get with IOCs + campaigns
PUT    /api/v1/threat-actors/{id}        → Update
GET    /api/v1/campaigns                 → List
POST   /api/v1/campaigns                 → Create
GET    /api/v1/campaigns/{id}            → Get with IOCs + actors

# Alerts
GET    /api/v1/alerts                    → List (filtered)
PUT    /api/v1/alerts/{id}/acknowledge   → Acknowledge
PUT    /api/v1/alerts/{id}/resolve       → Resolve
GET    /api/v1/alerts/stats              → Alert statistics

# Search
GET    /api/v1/search?q=...&type=...     → Full-text search
GET    /api/v1/search/suggest?q=...      → Autocomplete

# Analytics
GET    /api/v1/analytics/overview        → Dashboard KPIs
GET    /api/v1/analytics/trends          → Threat trends
GET    /api/v1/analytics/complaints      → Complaint statistics
GET    /api/v1/analytics/forecasts       → Threat forecasts
GET    /api/v1/analytics/graph           → Relationship graph data

# Reports
POST   /api/v1/reports/generate          → Generate report
GET    /api/v1/reports/{id}/download     → Download report
GET    /api/v1/reports/daily-brief       → Generate daily brief

# Users & Admin
GET    /api/v1/users                     → List users (admin)
POST   /api/v1/users                     → Create user (admin)
PUT    /api/v1/users/{id}                → Update user
GET    /api/v1/officers                  → List officers
POST   /api/v1/officers                  → Create officer
PUT    /api/v1/officers/{id}             → Update officer
GET    /api/v1/audit                     → Audit log (admin)

# System
GET    /api/v1/health                    → Health check
GET    /api/v1/health/ready              → Readiness check
POST   /api/v1/workers/trigger/{job}     → Trigger background job (admin)
```

### 6.2 Authentication Flow

```
POST /api/v1/auth/login
  Request:  { "username": "officer1", "password": "..." }
  Response: { "access_token": "eyJ...", "token_type": "bearer", "expires_in": 3600 }

GET /api/v1/complaints
  Header:   Authorization: Bearer eyJ...
  Response: { "items": [...], "total": 42, "page": 1, "pages": 5 }
```

### 6.3 Role Permissions Matrix

| Endpoint Group | admin | officer | analyst | victim | viewer |
|---------------|-------|---------|---------|--------|--------|
| Auth (login/logout) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Complaints (CRUD) | ✓ | ✓ (own) | ✓ (read) | ✓ (own) | read |
| Complaints (status) | ✓ | ✓ (assigned) | ✗ | ✗ | ✗ |
| Evidence (upload) | ✓ | ✓ (assigned) | ✗ | ✓ (own) | ✗ |
| Evidence (download) | ✓ | ✓ (assigned) | ✓ (read) | ✓ (own) | ✗ |
| Intelligence | ✓ | ✓ | ✓ | ✗ | read |
| IOCs | ✓ | ✓ | ✓ | ✗ | read |
| Threat Actors | ✓ | ✗ | ✓ | ✗ | read |
| Alerts | ✓ | ✓ (assigned) | ✓ | ✗ | read |
| Search | ✓ | ✓ | ✓ | ✓ (own) | ✓ |
| Reports | ✓ | ✓ | ✓ | ✓ (own) | read |
| Users (management) | ✓ | ✗ | ✗ | ✗ | ✗ |
| Audit Log | ✓ | ✗ | ✗ | ✗ | ✗ |
| Workers (trigger) | ✓ | ✗ | ✗ | ✗ | ✗ |

---

## 7. Background Workers & Scheduled Collectors

### 7.1 Scheduler Configuration

```python
# backend/app/workers/scheduler.py

from apscheduler.schedulers.asyncio import AsyncIOScheduler

scheduler = AsyncIOScheduler()

# Collectors — every 30 minutes
scheduler.add_job(rss_collector.run, 'interval', minutes=30, id='rss_collector')
scheduler.add_job(cisa_collector.run, 'interval', hours=1, id='cisa_collector')
scheduler.add_job(cve_collector.run, 'interval', hours=2, id='cve_collector')

# Scoring — every 15 minutes (after collectors run)
scheduler.add_job(scoring_worker.run, 'interval', minutes=15, id='scoring_worker')

# Entity resolution — every hour
scheduler.add_job(entity_resolver.run, 'interval', hours=1, id='entity_resolver')

# Campaign detection — every 6 hours
scheduler.add_job(campaign_detector.run, 'interval', hours=6, id='campaign_detector')

# Materialized view refresh — every 5 minutes
scheduler.add_job(refresh_views.run, 'interval', minutes=5, id='refresh_views')

# Session cleanup — daily at 3 AM
scheduler.add_job(cleanup_sessions.run, 'cron', hour=3, id='cleanup_sessions')

# Database backup — daily at 2 AM
scheduler.add_job(backup_database.run, 'cron', hour=2, id='backup_database')

# Evidence integrity check — weekly
scheduler.add_job(verify_evidence.run, 'cron', day_of_week='sun', hour=4, id='verify_evidence')
```

### 7.2 Worker Pattern

```python
# Example: scoring_worker.py

async def run():
    """Recalculate threat scores for un-scored intelligence articles."""
    async with get_db_session() as db:
        # Find articles with score = 0 (just collected)
        unscored = await db.execute(
            select(IntelligenceData).where(IntelligenceData.threat_score == 0)
        )

        scoring_service = ScoringService(db)
        for article in unscored.scalars():
            score = await scoring_service.score_intelligence(article)
            article.threat_score = score
            await db.commit()

            # Check if score triggers an alert
            if score >= 70:
                await alert_service.check_threshold(article)
```

---

## 8. Search

### 8.1 Full-Text Search Implementation

```python
# backend/app/services/search_service.py

class SearchService:
    """Unified search across complaints, intelligence, and IOCs."""

    async def search(
        self,
        query: str,
        search_types: list[str] = None,  # ["complaints", "intelligence", "iocs"]
        filters: dict = None,
        page: int = 1,
        page_size: int = 20,
    ) -> SearchResults:
        tsquery = func.plainto_tsquery('english', query)

        results = []

        if not search_types or "complaints" in search_types:
            complaint_results = await self._search_complaints(tsquery, filters, page, page_size)
            results.extend(complaint_results)

        if not search_types or "intelligence" in search_types:
            intel_results = await self._search_intelligence(tsquery, filters, page, page_size)
            results.extend(intel_results)

        if not search_types or "iocs" in search_types:
            ioc_results = await self._search_iocs(query, filters, page, page_size)
            results.extend(ioc_results)

        # Rank by ts_rank
        results.sort(key=lambda r: r.rank, reverse=True)
        return SearchResults(items=results[page_size*(page-1):page_size*page], total=len(results))

    async def _search_complaints(self, tsquery, filters, page, page_size):
        query = (
            select(
                Complaint,
                func.ts_rank(Complaint.search_vector, tsquery).label('rank')
            )
            .where(Complaint.search_vector.op('@@')(tsquery))
            .where(Complaint.deleted_at.is_(None))
            .order_by(text('rank DESC'))
            .limit(page_size).offset(page_size * (page - 1))
        )
        # ... execute and return
```

### 8.2 Search API

```
GET /api/v1/search?q=phishing+upi&type=complaints,iocs&page=1

Response:
{
    "query": "phishing upi",
    "total": 23,
    "page": 1,
    "pages": 2,
    "results": [
        {
            "type": "complaint",
            "id": "uuid",
            "reference": "CIX-2026-000042",
            "title": "UPI phishing scam targeting bank customers",
            "snippet": "...victim reported receiving <mark>phishing</mark> links via WhatsApp for <mark>UPI</mark>...",
            "rank": 0.85,
            "url": "/complaints/CIX-2026-000042"
        },
        {
            "type": "ioc",
            "id": "uuid",
            "value": "paytm-security.xyz",
            "title": "Domain IOC",
            "snippet": "Malicious domain linked to <mark>phishing</mark> campaign targeting <mark>UPI</mark> users",
            "rank": 0.72
        }
    ]
}
```

---

## 9. Real-time Notifications

### 9.1 WebSocket Endpoint

```python
# backend/app/api/v1/websocket.py

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.app.core.security import verify_token

router = APIRouter()

class ConnectionManager:
    def __init__(self):
        self.active: dict[str, list[WebSocket]] = {}  # user_id → [ws]

    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        self.active.setdefault(user_id, []).append(websocket)

    async def disconnect(self, websocket: WebSocket, user_id: str):
        self.active.get(user_id, []).remove(websocket)

    async def send_to_user(self, user_id: str, message: dict):
        for ws in self.active.get(user_id, []):
            await ws.send_json(message)

manager = ConnectionManager()

@router.websocket("/ws/notifications")
async def websocket_notifications(websocket: WebSocket):
    token = websocket.query_params.get("token")
    user_id = verify_token(token)
    if not user_id:
        await websocket.close(code=4001)
        return

    await manager.connect(websocket, user_id)
    try:
        while True:
            await websocket.receive_text()  # keep alive
    except WebSocketDisconnect:
        await manager.disconnect(websocket, user_id)
```

### 9.2 Notification Events

| Event | Recipients | Payload |
|-------|-----------|---------|
| `complaint.created` | Assigned officer, admin | complaint ref, category, risk_score |
| `status.changed` | Victim, assigned officer | old_status, new_status |
| `alert.generated` | Alert assignee, admin | alert severity, title, reference |
| `evidence.uploaded` | Assigned officer | complaint ref, filename, hash |
| `evidence.verified` | Assigned officer, analyst | verification status |
| `campaign.detected` | All analysts | campaign name, IOC count, severity |
| `intel.collected` | Analysts (if score > 80) | article title, source, score |

### 9.3 Streamlit Integration

```python
# dashboard/notifications.py

import streamlit as st
import websocket  # websocket-client

def notification_listener():
    """Connect to WebSocket and display toast notifications."""
    if "ws" not in st.session_state:
        token = st.session_state.get("auth_token")
        ws = websocket.WebSocketApp(
            f"ws://localhost:8000/ws/notifications?token={token}",
            on_message=lambda ws, msg: st.toast(msg["title"], icon="🔔"),
        )
        st.session_state.ws = ws
        # Run in background thread
        import threading
        threading.Thread(target=ws.run_forever, daemon=True).start()
```

---

## 10. Disaster Recovery

### 10.1 Backup Strategy

| Component | Method | Frequency | Retention |
|-----------|--------|-----------|-----------|
| PostgreSQL | `pg_dump` full backup | Daily at 2 AM | 30 days |
| PostgreSQL | WAL archiving (point-in-time recovery) | Continuous | 7 days |
| Evidence files | rsync to backup storage | Daily | 90 days |
| Redis | RDB snapshot + AOF | Every 5 min | 24 hours |
| Configuration | Git repository | Every change | Indefinite |

### 10.2 Backup Script

```python
# backend/app/workers/jobs/backup_database.py

import subprocess
from datetime import datetime
from backend.app.core.config import get_settings

async def run():
    settings = get_settings()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"/backups/postgres/cyberintelx_{timestamp}.sql.gz"

    subprocess.run([
        "pg_dump",
        settings.DATABASE_URL_SYNC,
        "--format=custom",
        f"--file={backup_path}",
    ], check=True)

    # Cleanup backups older than 30 days
    subprocess.run([
        "find", "/backups/postgres", "-name", "*.sql.gz",
        "-mtime", "+30", "-delete",
    ])
```

### 10.3 Recovery Procedures

| Scenario | Procedure | RTO | RPO |
|----------|-----------|-----|-----|
| Database corruption | Restore from latest `pg_dump` backup | 30 min | 24 hrs |
| Accidental data deletion | Point-in-time recovery from WAL | 15 min | 0 (no data loss) |
| Evidence file tampering | Re-verify SHA-256 hashes; restore from backup if mismatch | 1 hr | 24 hrs |
| Full system failure | Restore PostgreSQL + Redis + files from backups | 2 hr | 24 hrs |
| Region failure | Replicate to secondary region (future) | 4 hr | 1 hr |

### 10.4 Health Checks

```
GET /api/v1/health
{
    "status": "healthy",
    "timestamp": "2026-08-19T10:30:00Z",
    "checks": {
        "database": { "status": "up", "latency_ms": 2 },
        "redis": { "status": "up", "latency_ms": 1 },
        "workers": { "status": "up", "active": 3 },
        "disk": { "status": "ok", "usage_percent": 45 },
        "last_backup": "2026-08-19T02:00:00Z"
    }
}

GET /api/v1/health/ready
# Returns 200 if database is reachable and migrations are current
# Returns 503 during migration or database outage
```

---

## Appendix A: Migration Mapping — Old Module → New Location

| Old Module | New Location | What Changed |
|-----------|-------------|-------------|
| `processing/complaint_risk_score.py` | `backend/app/services/scoring_service.py` | Rules loaded from `scoring_rules` table |
| `processing/auto_assign_officer.py` | `backend/app/services/complaint_service.py` → `assign_officer()` | Queries `officers` table, load-balances |
| `processing/case_status_manager.py` | `backend/app/services/complaint_service.py` → `update_status()` | Validates transitions via enum |
| `processing/case_notes.py` | `backend/app/services/complaint_service.py` → `add_note()` | Writes to `investigation_notes` table |
| `processing/case_timeline.py` + `timeline_logger.py` | `backend/app/services/complaint_service.py` → event handler | Writes to single `case_timeline` table |
| `processing/chain_of_custody.py` | `backend/app/services/evidence_service.py` → `log_custody()` | Writes to single `chain_of_custody` table |
| `processing/evidence_manager.py` | `backend/app/services/evidence_service.py` | Writes to `evidence` table |
| `processing/evidence_hash.py` | `backend/app/services/evidence_service.py` → `compute_hashes()` | Computes SHA-256, SHA-1, MD5 |
| `processing/virustotal_lookup.py` | `backend/app/services/ioc_service.py` → `enrich_with_vt()` | Called by IOC enrichment |
| `processing/whois_lookup.py` | `backend/app/services/intel_service.py` → `lookup_whois()` | Called by domain analysis |
| `processing/geoip_lookup.py` | `backend/app/services/intel_service.py` → `lookup_geoip()` | Country blacklist removed |
| `processing/ioc_extractor.py` | `backend/app/services/ioc_service.py` → `extract_from_text()` | Same regex, moved to service |
| `processing/ioc_fusion_engine.py` | `backend/app/services/ioc_service.py` → `fuse_iocs()` | Real enrichment instead of hardcoded |
| `processing/threat_score.py` + `v2` | `backend/app/services/scoring_service.py` | Configurable rules from DB |
| `processing/threat_forecast_engine.py` | `backend/app/services/analytics_service.py` → `forecast()` | Time-series model |
| `processing/fraud_ring_detector.py` | `backend/app/services/analytics_service.py` → `detect_rings()` | Graph-based analysis |
| `processing/campaign_detector.py` | `backend/app/workers/processors/campaign_detector.py` | Background worker |
| `processing/threat_actor_engine.py` | `backend/app/services/threat_actor_service.py` | DB-backed actors |
| `processing/mitre_mapper.py` | `backend/app/services/intel_service.py` → `map_mitre()` | STIX/TAXII integration |
| `processing/national_threat_score.py` | `backend/app/services/analytics_service.py` → `national_score()` | Real calibrated scoring |
| `processing/alert_engine.py` | `backend/app/services/alert_service.py` | Configurable thresholds from DB |
| `processing/report_generator.py` | `backend/app/services/report_service.py` | Dynamic from DB |
| `processing/daily_brief_generator.py` | `backend/app/services/report_service.py` → `daily_brief()` | Dynamic recommendations |
| `collectors/rss_collector.py` | `backend/app/workers/collectors/rss_collector.py` | Scheduled via APScheduler |
| `collectors/cisa_collector.py` | `backend/app/workers/collectors/cisa_collector.py` | Scheduled via APScheduler |
| `collectors/cve_collector.py` | `backend/app/workers/collectors/cve_collector.py` | Reads CVSS scores |
| `processing/login_manager.py` | `backend/app/services/auth_service.py` | JWT-based sessions |
| `processing/session_manager.py` | `backend/app/services/auth_service.py` | Redis-backed sessions |
| `processing/audit_logger.py` | Event handler on every API call | Middleware-based |
| `processing/rbac.py` | `backend/app/core/deps.py` | Actually enforced |
| All 37 dead modules | **Deleted** | Removed from codebase |

## Appendix B: Dependency Unification

Current `requirements.txt` (106 pkgs) and `backend/requirements.txt` (16 pkgs) will be unified into a single file:

```
# Core
fastapi>=0.115.0
uvicorn[standard]>=0.49.0
pydantic[email]>=2.13.0
pydantic-settings>=2.5.0

# Database
sqlalchemy[asyncio]>=2.0.35
asyncpg>=0.29.0
alembic>=1.13.0
redis[hiredis]>=5.1.0

# Auth
python-jose[cryptography]>=3.3.0
passlib[bcrypt]>=1.7.4
bcrypt>=5.0.0

# Dashboard
streamlit>=1.58.0
plotly>=6.8.0

# Data
pandas>=3.0.0
numpy>=2.4.0
networkx>=3.6.0

# NLP
spacy>=3.8.0
textblob>=0.20.0
nltk>=3.9.0

# Intel
shodan>=1.31.0
python-whois>=0.9.6
feedparser>=6.0.0
requests>=2.34.0
httpx>=0.28.0

# Reports
reportlab>=4.5.0
xlsxwriter>=3.2.0

# Workers
apscheduler>=3.10.0

# Testing
pytest>=8.3.0
pytest-asyncio>=0.24.0
aiosqlite>=0.20.0
httpx>=0.28.0
```
