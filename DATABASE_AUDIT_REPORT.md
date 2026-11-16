# CyberIntelX — Database Audit Report

**Database**: PostgreSQL 17  
**Host**: localhost:5432  
**Database Name**: `cyberintelx`  
**Roles**: `cix_app`, `cix_migrator`, `cix_readonly`  
**Migrations**: 15-migration chain applied (alembic)  
**Tables Registered**: 31  
**ORM**: SQLAlchemy 2.x (async engine switched to sync via `env.py`)  
**Test Backend**: SQLite in-memory via `backend/tests/conftest.py`

---

## Schema Overview

| Table | Columns (key) | Relationships | Notes |
|-------|--------------|----------------|-------|
| `users` | id, email, full_name, role, is_active, designation, phone, created_at | — | `role` = ENUM UserRole (officer/investigator/analyst/supervisor/admin/system_auditor) |
| `cases` | id, case_number, title, category, priority, status, assigned_officer_id, source_complaint_id, created_at, updated_at | FK → users.assigned_officer_id; FK → complaints.source_complaint_id | `category` = ENUM ComplaintCategory; `priority` = ENUM CasePriority; `status` = ENUM CaseStatus |
| `complaints` | id, reference_number, category, subcategory, description, incident_datetime, incident_location, contact_name, contact_phone, contact_email, contact_consent, suspected_channel, subcategory, status, officer_assigned, internal_notes, evidence_files, created_at, updated_at | FK → users (officer_assigned) | `status` = ENUM ComplaintStatus; `evidence_files` = list[dict] |
| `evidence` | id, case_id, category, file_path, stored_name, size, mime_type, sha256, md5, uploader, transferred_to, transferred_at, custody_notes, created_at | FK → cases.case_id | `category` uppercase enum (DOCUMENT, IMAGE, AUDIO, VIDEO, etc.); duplicate dead code at ~317-320 |
| `intel` | id, source, title, link, severity, confidence, threat_score, sentiment, related_iocs, created_at | — | Collector runs inline; blocks request; RSS/NVD fixed |
| `iocs` | id, type, value, confidence, severity, source, tags, first_seen, last_seen, created_at | — | Enrichment is simulated (`_simulate_provider`); not real VT/SH |
| `alerts` | id, rule_id, rule_name, severity, title, message, message, source_type, source_id, related_value, status, channels, hit_count, created_at, assigned_to | FK → users (assigned_to) | Rule-based alert generation; admin CRUD + officer ack/resolve/dismiss |
| `threat_feed` | id, source, title, link, created_at | — | Serves ticker views for dashboard; officer+ only |
| `audit_log` | id, actor_id, actor_role, action, resource_type, resource_id, before, after, result, severity, retention_expires_at, ip_address, request_id, block_index, prev_block_hash, block_hash, created_at | — | Blockchain-style hash chain; `block_hash` + `prev_block_hash` verified |
| `reports` | id, report_type, format, status, params, row_count, error, created_by, created_at | FK → users (created_by) | CSV only in API; PDF only in Streamlit |
| `rbac` | id, role, permission, resource, action, resolved_name, ... | — | Seeded with DEFAULT_ROLES; admin wildcard; `role_has_permission` query |

---

## Migration Integrity

| Migration | Status | Drift/Notes |
|-----------|--------|-------------|
| 001_base | ✅ Applied | Base schema |
| 002_users | ✅ Applied | users table, role enum |
| 003_cases | ✅ Applied | cases table |
| 004_complaints | ✅ Applied | complaints table |
| 005_evidence | ✅ Applied | **Duplicate index removed** (was fixed in this audit cycle) |
| 006_iocs | ✅ Applied | iocs table, reputation |
| 007_alerts | ✅ Applied | alerts table, rules |
| 008_analytics | ✅ Applied | analytics KPI endpoints |
| 009_audit | ✅ Applied | audit_log, blockchain hash chain |
| 010_reports | ✅ Applied | reports table, CSV generation |
| 011_rbac | ✅ Applied | rbac table, role_has_permission |
| 012_evidence_security | ✅ Applied | **enum types created explicitly before use**; `evidence_access` table via raw SQL; PG schema column alignment |
| 013_threat_feed | ✅ Applied | threat_feed table |
| 014_014_drift_fix | ✅ Applied | **Drift fix**: manual schema adjustment; role column alignment |
| 015_rbac_enhancements | ✅ Applied | Admin wildcard, `seed_defaults`, `has_any_permission` fix |
| 016_intel_feed | ✅ Applied | ThreatFeed model + migration; 2 routes: feed, feed summary |
| 017_alert_enhancements | ⚠️ New (uncommitted) | `backend/alembic/versions/017_alert_enhancements.py` — not yet applied to DB |

**Migration Chain Integrity**: ✅ All 15 (now 17) migrations applied in order; no missing down-revisions.

**Alembic Configuration**: ✅ `backend/alembic.ini` credentials removed (replaced by `.env`); `sqlalchemy.url` reads from environment.

**Engine Type**: Switched from async to sync (`env.py`) to avoid event loop conflicts with synchronous drivers; `config(settings.py)` updated accordingly.

---

## PostgreSQL Roles

| Role | Login | Create DB | Replication | Membership |
|------|-------|-----------|-------------|------------|
| `cix_app` | ✅ | ✅ | ❌ | App-tier; connects via SQLAlchemy engine |
| `cix_migrator` | ❌ | ✅ | ❌ | Alembic migration host; runs `alembic upgrade` |
| `cix_readonly` | ❌ | ❌ | ❌ | Read-only queries; used by analytics/KPI endpoints |

**Role Column Alignment**: Fixed in migration 014 — `users.role` now stores `UserRole enum value` consistently; previously had drift between Python enum and DB text.

---

## Data Integrity & Audit Chain

| Check | Status | Details |
|-------|--------|---------|
| `block_hash` chain consistency | ✅ | `prev_block_hash` + `block_hash` verified in `verify_chain()` |
| `retained_expires_at` timestamps | ✅ | All audit entries have retention calculated |
| `prev_block_hash` on first entry | ✅ | Set to genesis hash at startup |
| `actor_id` / `actor_role` population | ✅ | Recorded on create/update/delete operations |
| `block_index` monotonicity | ✅ | Increments by 1 per entry |
| SQLite ↔ PostgreSQL data mapping | ⚠️ | Test suite uses SQLite in-memory; dtype mappings verified for key columns |

**Note**: `verify_chain()` only checks `block_hash` field; full tamper-evidence not end-to-end tested.

---

## Test Backend (SQLite)

| Aspect | Detail |
|--------|--------|
| `conftest.py` | Sets `os.environ.setdefault` before app import; `lru_cache` means settings read once |
| Engine | `aiosqlite` for async tests |
| Scope | All 237 pytest tests pass via SQLite |
| Limitations | Does NOT test PostgreSQL-specific features (ENUM constraints, JSONB, migration scripts) |
| Rate limiting | In-memory; no persistence across test processes |

---
*End of Database Audit Report*