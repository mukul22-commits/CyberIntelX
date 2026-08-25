# CyberIntelX — Project Structure Audit

Generated: 2026-08-25 | Pre-cleanup baseline | 344 Python files, 21,896 lines

---

## 1. Repository Overview

| Directory | .py Files | Lines | Role |
|-----------|-----------|-------|------|
| `backend/` | 108 | 12,283 | FastAPI backend (PG, async) |
| `dashboard/` | 95 | 5,185 | Streamlit dashboard |
| `processing/` | 117 | 3,870 | Business logic (flat, legacy) |
| `collectors/` | 8 | 303 | Intel feed ingestion |
| `database/` | 10 | 174 | SQLite init scripts |
| `config/` | 1 | 7 | Legacy SQLite paths |
| Root `.py` | 5 | 1,289 | setup + 4 test scripts |
| `tests/` (root) | 0 | 0 | Empty (.gitkeep) |
| `scripts/` (root) | 0 | 0 | Empty (.gitkeep) |
| **Total** | **344** | **21,896** | |

### Non-Python Assets

| Directory | Contents | Notes |
|-----------|----------|-------|
| `backend/alembic/versions/` | 16 migration files | 001–016, all applied |
| `backend/scripts/` | bootstrap.sql + 5 idmap JSONs + migrate_legacy.py | Migration tooling |
| `backend/requirements.txt` | Pinned deps | Separate from root |
| `reports/` | 4 files (3 PDFs + 1 CSV) | Legacy report outputs |
| `storage/reports/` | 50 UUID-named CSVs | API-generated report storage |
| `logs/` | feed_errors.log | Single log file |
| `database/` | 10 .db files + 10 .py scripts | SQLite legacy (gitignored) |
| `data/` | Empty | Placeholder |
| `frontend/` | Vite+React+TS app | Separate SPA |
| `android/` | Gradle skeleton | .gitkeep + gradle |
| `docs/` | 4 docs + 7 phase docs | Architecture + phases |
| `.github/workflows/` | ci.yml | CI pipeline |
| `.env.example` | 42-line template | Config template |
| `root reports/` | 3 PDFs + 1 CSV | Generated test reports |

---

## 2. Target Directory Structure (from spec)

```
CyberIntelX/
├── backend/
│   ├── app/
│   │   ├── core/          ← MATCHES (8 files)
│   │   ├── db/models/     ← MATCHES (14 files)
│   │   ├── api/v1/        ← MATCHES (14 routers)
│   │   ├── services/      ← MATCHES (14 files)
│   │   ├── events/        ← EXISTS but empty __init__.py only
│   │   ├── models/        ← Has enums.py only
│   │   └── main.py        ← MATCHES
│   ├── alembic/           ← MATCHES
│   ├── tests/             ← MATCHES
│   └── requirements.txt   ← MATCHES
│
├── dashboard/
│   ├── pages/             ← DOES NOT EXIST (93 flat page files)
│   ├── components/        ← DOES NOT EXIST (ui_components.py is flat)
│   ├── api_client.py      ← MATCHES
│   └── app.py             ← MATCHES
│
├── shared/                ← DOES NOT EXIST
├── scripts/               ← EMPTY (.gitkeep only)
├── tests/                 ← EMPTY (.gitkeep only)
├── config/                ← Has 1 file (legacy SQLite paths)
├── evidence/              ← gitignored, runtime dir
├── reports/               ← Has legacy test outputs
├── logs/                  ← Has 1 log file
├── docs/                  ← EXISTS
└── .opencode/             ← DOES NOT EXIST
```

### Gap Analysis

| Target | Current State | Gap |
|--------|--------------|-----|
| `dashboard/pages/` | 93 flat files in `dashboard/` | Needs subdirectory organization |
| `dashboard/components/` | `ui_components.py` is flat in `dashboard/` | Needs relocation |
| `shared/` | Does not exist | Needs creation if shared enums/schemas warranted |
| `backend/app/workers/` | Does not exist | Needs creation if background jobs added |
| `.opencode/` | Does not exist | Optional |

---

## 3. Complete File Inventory — dashboard/

### 3A. Core Files (8 files)

| File | Lines | Purpose | Classification |
|------|-------|---------|----------------|
| `app.py` | 313 | Entry point, page registry, home feed, role routing | **ACTIVE — CORE** |
| `api_client.py` | 256 | JWT auth, all API client methods | **ACTIVE — CORE** |
| `cyber_theme.py` | 405 | Plotly/Streamlit theming | **ACTIVE — COMPONENT** |
| `ui_components.py` | 205 | Shared UI components (KPI, tables, charts, alerts) | **ACTIVE — COMPONENT** |
| `navigation.py` | 61 | Sidebar navigation menu | **ACTIVE — CORE** |
| `navigation_hub.py` | 41 | Alternative navigation hub | **COMPATIBILITY — INVESTIGATE** |
| `login.py` | 97 | Login page + JWT session management | **ACTIVE — CORE** |
| `logout.py` | 20 | Logout handler | **ACTIVE — CORE** |

### 3B. Pages — Migrated to API-First (14 files)

| File | Lines | `_use_api()` | Category |
|------|-------|-------------|----------|
| `case_command_center.py` | 61 | Yes | Investigations |
| `complaint_analytics.py` | 110 | Yes | Analytics |
| `complaint_form.py` | 194 | Yes | Complaints |
| `cyber_fusion_v2.py` | 61 | Yes | Operations |
| `executive_dashboard.py` | 84 | Yes | Analytics |
| `executive_situation_room.py` | 90 | Yes | Operations |
| `investigation_panel.py` | 346 | Yes | Investigations |
| `live_threat_feed.py` | 40 | Yes | Intelligence |
| `officer_assignment_dashboard.py` | 39 | Yes | Operations |
| `officer_management.py` | 81 | Yes | Admin |
| `officer_portal.py` | 208 | Yes | Operations |
| `threat_monitoring_dashboard.py` | 40 | Yes | Intelligence |
| `threat_wall.py` | 58 | Yes | Operations |
| `timeline_dashboard.py` | 36 | Yes | Investigations |

### 3C. Pages — Legacy Only (32 files)

All have unconditional `sqlite3.connect()`:

| File | Lines | SQLite DB | Category |
|------|-------|-----------|----------|
| `app.py` (home_feed) | 313 | cybercrime.db | Home |
| `alert_center.py` | 21 | complaints.db | Operations |
| `ai_assistant_dashboard.py` | 27 | complaints.db | Intelligence |
| `assigned_cases.py` | 34 | complaints.db | Investigations |
| `case_assignment_dashboard.py` | 28 | complaints.db | Investigations |
| `case_timeline_dashboard.py` | 28 | timeline.db | Investigations |
| `chain_of_custody_dashboard.py` | 28 | chain_of_custody.db | Evidence |
| `cyber_fusion_center.py` | 51 | cybercrime+complaints.db | Operations |
| `executive_brief.py` | 29 | complaints.db | Analytics |
| `export_complaints.py` | 19 | complaints.db | Complaints |
| `fraud_prediction.py` | 20 | complaints.db | Intelligence |
| `fusion_center_home.py` | 142 | complaints.db | Operations |
| `heatmap_dashboard.py` | 39 | complaints.db | Analytics |
| `incident_board.py` | 20 | complaints.db | Investigations |
| `intelligence_normalizer_dashboard.py` | 37 | cybercrime.db | Intelligence |
| `intelligence_report.py` | 117 | complaints+cybercrime.db | Reports |
| `intelligence_score_dashboard.py` | 39 | complaints.db | Intelligence |
| `mitre_dashboard.py` | 55 | complaints.db | Intelligence |
| `my_complaints.py` | 36 | complaints.db | Complaints |
| `notification_center.py` | 31 | complaints.db | Operations |
| `officer_analytics.py` | 91 | complaints.db | Analytics |
| `officer_case_workspace.py` | 66 | complaints.db | Investigations |
| `officer_kpi_dashboard.py` | 35 | complaints.db | Analytics |
| `officer_performance.py` | 27 | complaints.db | Analytics |
| `officer_workload_dashboard.py` | 27 | complaints.db | Analytics |
| `report_generator.py` | 66 | complaints.db | Reports |
| `threat_actor_dashboard.py` | 34 | complaints.db | Intelligence |
| `threat_heatmap.py` | 25 | complaints.db | Intelligence |
| `threat_matrix.py` | 22 | complaints.db | Intelligence |
| `threat_ticker.py` | 31 | cybercrime.db | Intelligence |
| `track_complaint.py` | 48 | complaints.db | Complaints |
| `victim_dashboard.py` | 43 | complaints.db | Complaints |

### 3D. Pages — Processing-Dependent Only (no direct SQLite) (41 files)

These import from `processing.*` and use `processing` modules which open SQLite internally:

| File | Lines | Processing Import(s) | Category |
|------|-------|---------------------|----------|
| `active_incident_center.py` | 20 | active_incidents | Operations |
| `advanced_correlation_dashboard.py` | 14 | intelligence_correlator_v2 | Intelligence |
| `alert_engine_dashboard.py` | 17 | alert_engine | Operations |
| `ai_report_dashboard.py` | 8 | ai_report_generator | Intelligence |
| `attack_surface_dashboard.py` | 14 | attack_surface_engine | Analytics |
| `campaign_dashboard.py` | 11 | campaign_detector | Intelligence |
| `case_intelligence_dashboard.py` | 11 | case_intelligence | Investigations |
| `case_prioritization_dashboard.py` | 11 | case_prioritizer | Investigations |
| `daily_brief_dashboard.py` | 7 | daily_brief_generator | Intelligence |
| `domain_intelligence_dashboard.py` | 10 | domain_intelligence | Intelligence |
| `email_intelligence_dashboard.py` | 10 | email_intelligence | Intelligence |
| `entity_resolution_dashboard.py` | 22 | entity_resolution | Intelligence |
| `fraud_ring_dashboard.py` | 17 | fraud_ring_detector | Intelligence |
| `geoip_dashboard.py` | 229 | geoip_lookup | Intelligence |
| `hash_intelligence_dashboard.py` | 17 | hash_intelligence | Intelligence |
| `incident_intelligence_dashboard.py` | 41 | incident_intelligence | Operations |
| `intelligence_correlation_dashboard.py` | 14 | intelligence_correlation_engine | Intelligence |
| `investigation_confidence_dashboard.py` | 35 | investigation_confidence | Investigations |
| `investigator_workspace.py` | 35 | case_prioritizer, case_intelligence, fraud_ring_detector, campaign_detector | Investigations |
| `ioc_correlation_dashboard.py` | 14 | ioc_correlation | Intelligence |
| `ioc_enrichment_dashboard.py` | 25 | ioc_enrichment | Intelligence |
| `ioc_fusion_dashboard.py` | 17 | ioc_fusion_engine | Intelligence |
| `ioc_fusion_v2_dashboard.py` | 17 | ioc_fusion_v2 | Intelligence |
| `ioc_reputation_dashboard.py` | 21 | ioc_reputation | Intelligence |
| `link_analysis_dashboard.py` | 31 | graph_builder | Intelligence |
| `mitre_dashboard.py` | 55 | mitre_mapper | Intelligence |
| `national_threat_center.py` | 35 | national_threat_score | Operations |
| `report_center.py` | 13 | report_generator | Reports |
| `sector_risk_dashboard.py` | 13 | sector_risk_engine | Analytics |
| `threat_actor_dashboard.py` | 34 | threat_actor_engine | Intelligence |
| `threat_cluster_dashboard.py` | 11 | threat_cluster_engine | Intelligence |
| `threat_forecast_dashboard.py` | 13 | threat_forecast_engine | Intelligence |
| `threat_intelligence_workbench.py` | 60 | virustotal_lookup, whois_lookup, geoip_lookup | Intelligence |
| `threat_score_dashboard.py` | 16 | threat_score_v2 | Intelligence |
| `threat_trend_dashboard.py` | 14 | threat_trend_engine | Intelligence |
| `verification_dashboard.py` | 9 | verification_engine | Intelligence |
| `vulnerability_dashboard.py` | 11 | vulnerability_intelligence | Intelligence |
| `vulnerability_intelligence.py` | 17 | vulnerability_engine | Intelligence |
| `virustotal_dashboard.py` | 40 | virustotal_lookup | Intelligence |
| `whois_dashboard.py` | 43 | whois_lookup | Intelligence |

### 3E. Special-Purpose Files

| File | Lines | Purpose | Classification |
|------|-------|---------|----------------|
| `test_complaint.py` | 6 | Ad-hoc test script | **TEST — MOVE TO tests/** |
| `victim_registration.py` | 21 | Victim registration form | **ACTIVE — Complaints** |

---

## 4. Complete File Inventory — processing/

### 4A. Intelligence Modules (15 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `daily_brief_generator.py` | 76 | cybercrime.db | Intel feeds |
| `feed_health.py` | 31 | cybercrime.db | Intel feeds |
| `hash_intelligence.py` | 31 | None (hardcoded) | IOC analysis |
| `domain_intelligence.py` | 31 | None (hardcoded) | IOC analysis |
| `email_intelligence.py` | 26 | None (hardcoded) | IOC analysis |
| `vulnerability_intelligence.py` | 19 | cybercrime.db | Intel feeds |
| `incident_intelligence.py` | 34 | complaints.db | Investigation |
| `case_intelligence.py` | 38 | complaints.db | Investigation |
| `intelligence_normalizer.py` | 46 | None | Intel feeds |
| `intelligence_correlation_engine.py` | 16 | None (hardcoded) | Intel feeds |
| `intelligence_correlator.py` | 54 | complaints+cybercrime.db | Intel feeds |
| `intelligence_correlator_v2.py` | 46 | complaints.db | Intel feeds |
| `intelligence_score.py` | 19 | None | Intel feeds |
| `load_rss_to_db.py` | 20 | cybercrime.db | Script (run-once) |
| `normalize_sources.py` | 18 | cybercrime.db | Script (run-once) |

### 4B. Threat Actor / MITRE (7 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `mitre_mapper.py` | 38 | None | Threat mapping |
| `threat_actor_attribution.py` | 33 | None (hardcoded) | Threat actors |
| `threat_actor_engine.py` | 37 | None (hardcoded) | Threat actors |
| `threat_actor_mapper.py` | 39 | None (hardcoded) | Threat actors |
| `threat_actor_profiler.py` | 39 | complaints.db | Threat actors |
| `threat_actor_watchlist.py` | 9 | None (hardcoded) | Threat actors |
| `ioc_watchlist.py` | 10 | None (hardcoded) | IOC watchlist |

### 4C. IOC Modules (14 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `ioc_extractor.py` | 24 | None | IOC extraction |
| `ioc_correlation.py` | 58 | complaints.db | IOC correlation |
| `ioc_enrichment.py` | 107 | None | IOC enrichment |
| `ioc_fusion_engine.py` | 151 | complaints+cybercrime.db | IOC fusion |
| `ioc_fusion_engine_phase7_backup.py` | 71 | complaints+cybercrime.db | **DEAD — backup** |
| `ioc_fusion_v2.py` | 41 | None | IOC fusion v2 |
| `ioc_reputation.py` | 57 | None | IOC reputation |
| `ioc_reputation_engine.py` | 52 | cybercrime.db | IOC reputation |
| `ioc_reputation_v2.py` | 57 | complaints.db | IOC reputation |
| `reputation_lookup.py` | 18 | None (hardcoded) | IOC reputation |
| `verification_engine.py` | 31 | None (hardcoded) | IOC verification |
| `virustotal_lookup.py` | 57 | None | External API |
| `whois_lookup.py` | 75 | None | External API |
| `geoip_lookup.py` | 57 | None | External API |

### 4D. Investigation Modules (12 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `assign_case.py` | 22 | complaints.db | Case mgmt |
| `auto_assign_officer.py` | 58 | complaints.db | Case mgmt |
| `smart_case_assignment.py` | 28 | complaints.db | Case mgmt |
| `officer_recommender.py` | 27 | officers.db | Case mgmt |
| `ai_assistant.py` | 49 | complaints.db | AI assistant |
| `case_summary.py` | 20 | None | Case mgmt |
| `entity_extractor.py` | 29 | None | Entity extraction |
| `entity_resolution.py` | 44 | complaints.db | Entity resolution |
| `fraud_ring_detector.py` | 27 | complaints.db | Fraud detection |
| `campaign_detector.py` | 14 | complaints.db | Campaign detection |
| `threat_cluster_engine.py` | 43 | complaints.db | Clustering |
| `graph_builder.py` | 24 | complaints.db | Link analysis |
| `investigation_confidence.py` | 27 | None | Investigation |

### 4E. Risk / Scoring (10 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `complaint_risk_score.py` | 18 | None | Risk scoring |
| `threat_score.py` | 29 | None | Threat scoring |
| `threat_score_v2.py` | 55 | cybercrime.db | Threat scoring |
| `update_scores.py` | 37 | cybercrime.db | Script |
| `case_prioritizer.py` | 29 | complaints.db | Prioritization |
| `sector_risk_engine.py` | 25 | complaints.db | Sector risk |
| `attack_surface_engine.py` | 22 | complaints.db | Attack surface |
| `national_threat_score.py` | 107 | complaints+cybercrime.db | National threat |
| `threat_confidence.py` | 22 | None | Confidence |
| `threat_forecast_engine.py` | 25 | cybercrime.db | Forecasting |

### 4F. Evidence / Custody (6 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `evidence_hash.py` | 10 | None | Evidence |
| `evidence_manager.py` | 47 | evidence.db | Evidence |
| `evidence_verifier.py` | 19 | None | Evidence |
| `chain_of_custody.py` | 45 | chain_of_custody.db | Custody |
| `create_evidence_db.py` | 20 | evidence.db | DB init script |
| `create_chain_db.py` | 23 | chain_of_custody.db | DB init script |

### 4G. Analytics / Executive (8 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `sentiment_analysis.py` | 10 | None | Sentiment |
| `update_sentiment.py` | 32 | cybercrime.db | Script |
| `executive_metrics.py` | 35 | cybercrime.db | Executive |
| `threat_trend_engine.py` | 21 | cybercrime.db | Trends |
| `threat_forecast_engine.py` | 25 | cybercrime.db | Forecasting |
| `top_entities.py` | 16 | None (CSV) | Script |
| `top_entities_dashboard.py` | 15 | None (CSV) | Script |
| `extract_db_entities.py` | 43 | cybercrime.db | Script |

### 4H. Reporting (4 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `report_generator.py` | 76 | complaints.db | PDF reports |
| `ai_report_generator.py` | 25 | None (static string) | AI reports |
| `executive_report_engine.py` | 25 | cybercrime.db | Executive reports |
| `intelligence_report_generator.py` | 17 | complaints.db | Intel reports |

### 4I. Status / Incidents / Alerts / Timeline (7 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `active_incidents.py` | 15 | complaints.db | Incidents |
| `incident_engine.py` | 36 | complaints.db | Incidents |
| `alert_engine.py` | 55 | complaints+cybercrime.db | Alerts |
| `case_status_manager.py` | 23 | complaints.db | Status mgmt |
| `case_notes.py` | 23 | complaints.db | Notes |
| `case_timeline.py` | 45 | timeline.db | Timeline |
| `timeline_logger.py` | 26 | complaints.db | **DUPLICATE of case_timeline** |

### 4J. Security / Auth / Sessions / Audit (12 files)

| File | Lines | SQLite | Category |
|------|-------|--------|----------|
| `auth_manager.py` | 7 | None | Auth |
| `login_manager.py` | 57 | users.db | Auth |
| `logout_manager.py` | 10 | None | Auth |
| `session_manager.py` | 60 | session.db | Sessions |
| `rbac.py` | 31 | None | RBAC |
| `audit_logger.py` | 32 | audit.db | Audit |
| `victim_registration.py` | 52 | users.db | Registration |
| `officer_registration.py` | 61 | users.db | Registration |
| `officer_account_generator.py` | 19 | None | Registration |
| `create_admin.py` | 51 | users.db | DB init script |
| `logger.py` | 14 | None | Logging |
| `backup_manager.py` | 13 | None (shutil) | Backup |

### 4K. DB Setup Scripts (7 files)

| File | Lines | Target DB |
|------|-------|-----------|
| `create_users_db.py` | 23 | users.db |
| `create_audit_db.py` | 21 | audit.db |
| `create_session_db.py` | 21 | session.db |
| `create_timeline_db.py` | 21 | timeline.db |
| `add_assigned_username.py` | 16 | complaints.db |
| `add_victim_column.py` | 16 | complaints.db |
| `add_collected_at.py` | 14 | cybercrime.db |

### 4L. Diagnostics (7 files)

| File | Lines | Category |
|------|-------|----------|
| `system_health.py` | 39 | Diagnostics |
| `full_system_check.py` | 33 | Script |
| `dashboard_validation.py` | 57 | Validation |
| `check_db.py` | 17 | Script |
| `count_records.py` | 13 | Script |
| `show_columns.py` | 11 | Script |
| `project_audit.py` | 28 | Script |

### 4M. Test Scripts (in processing/) (6 files)

| File | Lines | Tests |
|------|-------|-------|
| `test_complaint_score.py` | 8 | complaint_risk_score |
| `test_entities.py` | 8 | entity_extractor |
| `test_ioc.py` | 11 | ioc_extractor |
| `test_recommender.py` | 6 | officer_recommender |
| `test_score.py` | 4 | threat_score |
| `test_sentiment.py` | 4 | sentiment_analysis |

---

## 5. Complete File Inventory — backend/

### 5A. App Structure

```
backend/app/
├── __init__.py
├── main.py                      # App factory, CORS, security headers, rate limiting
├── core/
│   ├── __init__.py
│   ├── config.py                # Pydantic Settings
│   ├── deps.py                  # Auth dependencies (require_officer_role)
│   ├── metrics.py               # Prometheus metrics
│   ├── rate_limit.py            # slowapi Limiter
│   ├── rbac_data.py             # Default RBAC permissions/roles
│   ├── request_id.py            # X-Request-ID middleware
│   ├── security.py              # JWT encode/decode
│   └── totp.py                  # TOTP MFA
├── db/
│   ├── __init__.py
│   ├── session.py               # Async SQLAlchemy engine
│   ├── types.py                 # Custom PG types (JSONB, etc.)
│   └── models/
│       ├── __init__.py          # Model re-exports
│       ├── alerts.py            # AlertRule, Alert
│       ├── audit.py             # AuditLog, AuditTamperRecord
│       ├── auth_security.py     # MFAEnrollment, LoginAttempt, AccountLockout
│       ├── cases.py             # Case, CaseNote
│       ├── complaints.py        # Complaint, ComplaintAuditLog, ComplaintUpdate
│       ├── evidence.py          # Evidence
│       ├── evidence_security.py # EvidenceAccess, EvidenceCustody
│       ├── intel.py             # IntelEvent
│       ├── iocs.py              # IOC, IOCReputation
│       ├── rbac.py              # RBACRole, RBACPermission, RBACUserRole, RBACRolePermission
│       ├── reports.py           # Report
│       ├── threat_feed.py       # ThreatFeed
│       └── users.py             # User
├── api/
│   └── v1/
│       ├── __init__.py
│       ├── admin_users.py       # Admin user CRUD
│       ├── alerts.py            # Alert rules + alert management
│       ├── analytics.py         # KPI endpoints
│       ├── audit.py             # Audit log queries
│       ├── auth.py              # Login/logout/refresh/MFA
│       ├── cases.py             # Case CRUD + status + timeline
│       ├── complaints.py        # Public complaint submission
│       ├── complaints_internal.py # Internal complaint ops + evidence
│       ├── evidence.py          # Evidence upload/download/seal/transfer
│       ├── intel.py             # Intel events + collectors
│       ├── iocs.py              # IOC CRUD + enrichment
│       ├── reports.py           # Report generation
│       └── threat_monitoring.py # Threat feed endpoints
├── events/
│   └── __init__.py              # Empty — event bus placeholder
├── models/
│   ├── __init__.py
│   └── enums.py                 # UserRole, ComplaintStatus, etc.
└── services/
    ├── __init__.py
    ├── alerts.py                # Alert evaluation engine
    ├── analytics.py             # Analytics queries
    ├── audit.py                 # Audit logging service
    ├── auth.py                  # Auth service (create_user, login)
    ├── cases.py                 # Case CRUD service
    ├── complaints.py            # Complaint CRUD service
    ├── evidence.py              # Evidence service
    ├── intel.py                 # Intel ingestion service
    ├── iocs.py                  # IOC CRUD + enrichment (SIMULATED)
    ├── rbac.py                  # RBAC permission checking
    ├── reports.py               # Report generation service
    ├── scanner.py               # ClamAV file scanner
    ├── scoring.py               # Threat scoring service
    └── sentiment.py             # Sentiment analysis service
```

### 5B. Backend Test Files (28 files)

| File | Lines | Tests |
|------|-------|-------|
| `conftest.py` | 108 | Fixtures (db_session, client, auth helpers) |
| `test_admin_users.py` | 213 | Admin user CRUD |
| `test_alerts.py` | 184 | Alert rules + evaluation |
| `test_analytics.py` | 125 | KPI endpoints |
| `test_audit.py` | 104 | Audit log |
| `test_auth.py` | 97 | Login/logout/refresh |
| `test_auth_security.py` | 192 | Lockout, timing, MFA |
| `test_cases.py` | 198 | Case CRUD + status |
| `test_complaints_internal.py` | 276 | Internal complaints + evidence |
| `test_evidence.py` | 177 | Evidence upload/download |
| `test_evidence_security.py` | 174 | Evidence seal/transfer/custody |
| `test_file_security.py` | 178 | File upload security |
| `test_intel.py` | 195 | Intel events + collectors |
| `test_iocs.py` | 225 | IOC CRUD + enrichment |
| `test_isolation.py` | 83 | DB isolation verification |
| `test_metrics.py` | 18 | /metrics endpoint |
| `test_migrate_legacy.py` | 274 | Legacy migration tool |
| `test_observability.py` | 112 | Config redaction, request IDs |
| `test_public_complaints.py` | 97 | Public complaint API |
| `test_rate_limiting.py` | 17 | Basic rate limit |
| `test_rate_limits.py` | 38 | slowapi 429 verification |
| `test_rbac.py` | 157 | RBAC model + permission checks |
| `test_reports.py` | 85 | Report generation |
| `test_scoring_sentiment.py` | 80 | Scoring + sentiment services |
| `test_security_config.py` | 52 | Settings validation |
| `test_security_headers.py` | 27 | Security headers |
| `test_status_transitions.py` | 19 | Valid status transitions |
| `__init__.py` | 0 | Package marker |

### 5C. Backend Scripts

| File | Lines | Purpose |
|------|-------|---------|
| `scripts/bootstrap.sql` | — | PG role creation DDL |
| `scripts/migrate_legacy.py` | — | SQLite→PG migration tool |
| `scripts/idmap_*.json` | — | ID mapping artifacts (gitignored) |

---

## 6. Complete File Inventory — collectors/

| File | Lines | Purpose | Classification |
|------|-------|---------|----------------|
| `rss_collector.py` | 44 | RSS feed ingestion | **ACTIVE** |
| `rss_collector_backup.py` | 35 | Backup of RSS collector | **DEAD — backup** |
| `cisa_collector.py` | 32 | CISA advisory ingestion | **ACTIVE** |
| `cve_collector.py` | 62 | NVD/CVE ingestion | **ACTIVE** |
| `feed_utils.py` | 37 | Shared feed utilities | **ACTIVE** |
| `threat_feed_collector.py` | 53 | Unified threat feed collector | **ACTIVE** |
| `update_all_feeds.py` | 31 | Script: update all feeds | **ACTIVE — SCRIPT** |
| `test_cve_feed.py` | 9 | Ad-hoc test | **TEST — MOVE** |

---

## 7. Complete File Inventory — database/

### .py Files (init scripts)

| File | Lines | Target | Classification |
|------|-------|--------|----------------|
| `complaints_db.py` | 30 | complaints.db | DB init |
| `officers_db.py` | 24 | officers.db | DB init |
| `init_db.py` | 22 | cybercrime.db | DB init |
| `case_timeline_db.py` | 20 | timeline.db | DB init |
| `add_case_fields.py` | 29 | complaints.db | Schema migration |
| `add_status_column.py` | 16 | complaints.db | Schema migration |
| `show_all_columns.py` | 11 | Various | Debug utility |
| `show_complaint_schema.py` | 11 | complaints.db | Debug utility |
| `view_complaints.py` | 11 | complaints.db | Debug utility |
| `__init__.py` | 0 | — | Package marker |

### .db Files (gitignored, runtime)

10 SQLite databases: audit.db, chain_of_custody.db, complaints.db, cybercrime.db, evidence.db, officers.db, session.db, threat_monitoring.db, timeline.db, users.db

---

## 8. Duplicate Detection

### 8A. CONFIRMED DUPLICATES

| Duplicate Family | Files | Canonical | Rationale |
|------------------|-------|-----------|-----------|
| **Timeline writers** | `case_timeline.py` (timeline.db), `timeline_logger.py` (complaints.db) | `case_timeline.py` | Writes to dedicated timeline.db; timeline_logger writes to wrong DB |
| **IOC fusion** | `ioc_fusion_engine.py` (151L), `ioc_fusion_engine_phase7_backup.py` (71L), `ioc_fusion_v2.py` (41L) | `ioc_fusion_v2.py` | v2 is the active version used by dashboards |
| **IOC reputation** | `ioc_reputation.py` (57L), `ioc_reputation_engine.py` (52L), `ioc_reputation_v2.py` (57L) | `ioc_reputation.py` | Used by ioc_reputation_dashboard |
| **Intelligence correlator** | `intelligence_correlator.py` (54L), `intelligence_correlator_v2.py` (46L) | `intelligence_correlator_v2.py` | v2 used by advanced_correlation_dashboard |
| **Intelligence correlation** | `intelligence_correlation_engine.py` (16L, hardcoded) | (merged into correlator) | Superseded |
| **Threat score** | `threat_score.py` (29L), `threat_score_v2.py` (55L) | `threat_score_v2.py` | v2 used by threat_score_dashboard |
| **RSS collector** | `rss_collector.py`, `rss_collector_backup.py` | `rss_collector.py` | Backup is dead |
| **Rate limit tests** | `test_rate_limiting.py` (17L), `test_rate_limits.py` (38L) | `test_rate_limits.py` | More comprehensive, has 429 test |

### 8B. NEAR-DUPLICATES (different functionality, similar naming)

| Files | Relationship |
|-------|-------------|
| `threat_actor_attribution.py` / `threat_actor_engine.py` / `threat_actor_mapper.py` | Three different approaches to threat actor identification — all hardcoded |
| `case_status_manager.py` / `case_notes.py` / `case_timeline.py` / `timeline_logger.py` | Overlapping case update functionality |
| `incident_engine.py` / `incident_intelligence.py` / `active_incidents.py` | Overlapping incident analysis |
| `vulnerability_engine.py` / `vulnerability_intelligence.py` | One computes, one queries — different layers |

---

## 9. Root Directory Cleanup

### Files at Root

| File | Lines | Purpose | Verdict |
|------|-------|---------|---------|
| `setup_project.py` | 23 | DB init + directory creation | **KEEP** — referenced in AGENTS.md |
| `test_nvd.py` | ~30 | Ad-hoc NVD API test | **MOVE to scripts/ or remove** |
| `test_nvd2.py` | ~30 | Ad-hoc NVD API test v2 | **MOVE to scripts/ or remove** |
| `test_rss.py` | ~15 | Ad-hoc RSS test | **MOVE to scripts/ or remove** |
| `test_setup.py` | ~10 | Ad-hoc setup test | **MOVE to scripts/ or remove** |
| `AGENTS.md` | — | OpenCode instructions | **KEEP** |
| `README.md` | — | Project readme | **KEEP** |
| `ARCHITECTURE.md` | — | Architecture doc | **KEEP** |
| `ARCHITECTURE_AUDIT.md` | — | Phase 1 audit | **MOVE to docs/** |
| `LICENSE` | — | License | **KEEP** |
| `requirements.txt` | — | Dashboard Python deps | **KEEP** |
| `runtime.txt` | — | Python version spec | **KEEP** |
| `.env.example` | 42 | Config template | **KEEP** |
| `.gitignore` | 76 | Git ignore rules | **KEEP** |

### Empty/Placeholder Directories

| Directory | Contents | Verdict |
|-----------|----------|---------|
| `tests/` (root) | `.gitkeep` only | **KEEP** — empty placeholder |
| `scripts/` (root) | `.gitkeep` only | **KEEP** — move ad-hoc tests here |
| `data/` | Empty | **KEEP** — runtime data directory |

---

## 10. Import Pattern Analysis

### 10A. Dashboard Import Patterns

| Pattern | Count | Example | Issue |
|---------|-------|---------|-------|
| `from ui_components import ...` | 82 | Flat import (no package prefix) | **FRAGILE** — depends on sys.path including `dashboard/` |
| `from dashboard.api_client import ...` | 26 | Package-qualified import | **CORRECT** |
| `from dashboard.cyber_theme import ...` | in app.py | Package-qualified import | **CORRECT** |
| `from processing.X import ...` | 65 | Flat import (no package prefix) | **FRAGILE** — depends on sys.path including repo root |
| `import sqlite3` | 50 | Direct SQLite | **LEGACY** |

### 10B. Processing Import Patterns

| Pattern | Count | Example | Issue |
|---------|-------|---------|-------|
| `from X import ...` (flat sibling) | 12 | `from threat_score import ...` | **FRAGILE** — CWD-dependent |
| `from processing.X import ...` | 26 | Package-qualified | **CORRECT** |

### 10C. sys.path Manipulation

Found in:
- `dashboard/app.py` line 26: `sys.path.insert(0, ROOT_DIR)` — adds repo root
- This makes `from processing.X import ...` and `from ui_components import ...` work

---

## 11. Configuration Analysis

### 11A. Configuration Locations

| Location | Content | Overlap? |
|----------|---------|----------|
| `config/settings.py` | 7 lines — SQLite path constants | **LEGACY** — only used by processing modules |
| `backend/app/core/config.py` | Pydantic Settings — PG URLs, API keys, rate limits | **CANONICAL** for backend |
| `.env` / `.env.example` | Environment variables | Feeds into backend config |
| `dashboard/app.py` | `CYBER_DB` hardcoded path | **DUPLICATE** of config/settings.py |
| `processing/*.py` | Many have hardcoded `DB_PATH` or direct sqlite3 paths | **SCATTERED** |

### 11B. Configuration Recommendations

- `config/settings.py` is legacy-only — used by `setup_project.py` and some processing modules
- Backend `config.py` is the canonical config for the FastAPI app
- Dashboard config is scattered across individual page files
- No shared configuration layer between dashboard and backend

---

## 12. File Naming Issues

### 12A. Versioned Names (candidates for consolidation)

| Current | Candidate Canonical |
|---------|-------------------|
| `ioc_fusion_engine.py` | Keep (has consumers) |
| `ioc_fusion_v2.py` | Keep (canonical, used by dashboard) |
| `ioc_fusion_engine_phase7_backup.py` | **REMOVE** (dead backup) |
| `intelligence_correlator.py` | Consolidate into v2 |
| `intelligence_correlator_v2.py` | Keep as `intelligence_correlator.py` |
| `ioc_reputation.py` | Keep |
| `ioc_reputation_engine.py` | Consolidate into ioc_reputation |
| `ioc_reputation_v2.py` | Consolidate into ioc_reputation |
| `threat_score.py` | Consolidate into threat_score_v2 |
| `threat_score_v2.py` | Keep as `threat_score.py` |
| `rss_collector_backup.py` | **REMOVE** |

### 12B. Inconsistent Naming

| File | Issue | Fix |
|------|-------|-----|
| `test_complaint_score.py` (processing/) | Test in wrong dir | Move to tests/ |
| `test_entities.py` (processing/) | Test in wrong dir | Move to tests/ |
| `test_ioc.py` (processing/) | Test in wrong dir | Move to tests/ |
| `test_recommender.py` (processing/) | Test in wrong dir | Move to tests/ |
| `test_score.py` (processing/) | Test in wrong dir | Move to tests/ |
| `test_sentiment.py` (processing/) | Test in wrong dir | Move to tests/ |
| `test_complaint.py` (dashboard/) | Test in wrong dir | Move to tests/ |
| `test_cve_feed.py` (collectors/) | Test in wrong dir | Move to tests/ |
| `test_nvd.py` (root) | Test in wrong dir | Move to tests/ |
| `test_nvd2.py` (root) | Test in wrong dir | Move to tests/ |
| `test_rss.py` (root) | Test in wrong dir | Move to tests/ |
| `test_setup.py` (root) | Test in wrong dir | Move to tests/ |

---

## 13. Dead Code Analysis

### 13A. Confirmed Dead (no imports, no consumers)

| File | Evidence |
|------|----------|
| `ioc_fusion_engine_phase7_backup.py` | Backup filename, no imports anywhere |
| `rss_collector_backup.py` | Backup filename, no imports anywhere |
| `processing/test_*.py` (6 files) | Ad-hoc scripts, no pytest discovery |
| `dashboard/test_complaint.py` | Ad-hoc script, no pytest discovery |
| `collectors/test_cve_feed.py` | Ad-hoc script, no pytest discovery |
| `root test_*.py` (4 files) | Ad-hoc scripts, no pytest discovery |

### 13B. Import-Time Side Effects (dangerous)

| File | Side Effect |
|------|------------|
| `entity_extractor.py` | Runs demo block mid-file, redefines `extract_entities` |
| `create_admin.py` | Calls `sys.exit()` if ADMIN_PASSWORD not set |
| All `create_*.py` | Execute DDL on import |
| All `add_*.py` | Execute ALTER TABLE on import |
| `load_rss_to_db.py` | Replaces entire intelligence_data table on import |
| `normalize_sources.py` | Modifies intel data on import |
| `check_db.py` | Prints query results on import |
| `count_records.py` | Prints count on import |
| `show_columns.py` | Prints schema on import |
| `project_audit.py` | Walks entire repo on import |

---

## 14. Backend Architecture Violations

### 14A. Service Layer

| Check | Status | Detail |
|-------|--------|--------|
| API routes contain business logic? | **CLEAN** | Routes delegate to services |
| Services import Streamlit? | **CLEAN** | No Streamlit imports in backend/ |
| Services import processing/? | **CLEAN** | Backend services are self-contained |
| Models contain workflows? | **CLEAN** | Models are data-only |

### 14B. Dashboard Layer

| Check | Status | Detail |
|-------|--------|--------|
| Dashboard imports backend services? | **CLEAN** | Uses API client, not direct imports |
| Dashboard directly accesses PG? | **CLEAN** | No direct PG connections |
| Dashboard has business logic? | **VIOLATION** | Some pages compute in Python what should be API calls |

---

## 15. Documentation Inventory

| File | Location | Size | Content |
|------|----------|------|---------|
| `README.md` | root | — | Project readme |
| `ARCHITECTURE.md` | root | — | Architecture overview |
| `ARCHITECTURE_AUDIT.md` | root | — | Phase 1 audit (should be in docs/) |
| `AGENTS.md` | root | — | OpenCode instructions |
| `docs/ARCHITECTURE.md` | docs/ | — | Architecture (may duplicate root) |
| `docs/PROJECT_STATUS.md` | docs/ | — | Project status |
| `docs/PUBLIC_USER_GUIDE.md` | docs/ | — | User guide |
| `docs/phases/PHASE_00_AUDIT.md` | docs/phases/ | — | Phase 0 |
| `docs/phases/PHASE_01_PUBLIC_COMPLAINT_PORTAL.md` | docs/phases/ | — | Phase 1 |
| `docs/phases/PHASE_02_BACKEND_ARCHITECTURE_BLUEPRINT.md` | docs/phases/ | — | Phase 2 |
| `docs/phases/PHASE_03_ANALYTICS_REPORTS.md` | docs/phases/ | — | Phase 3 |
| `docs/phases/PHASE_04_SECURITY_FOUNDATION.md` | docs/phases/ | — | Phase 4 |
| `docs/phases/PHASE_05_DASHBOARD_MIGRATION.md` | docs/phases/ | — | Phase 5 |
| `docs/phases/PHASE_05_MIGRATION_READINESS.md` | docs/phases/ | — | Phase 5 readiness |
| `backend/requirements.txt` | backend/ | — | Backend deps |
| `.github/workflows/ci.yml` | .github/ | — | CI pipeline |

---

## 16. Processing Refactor Map

### Target Categories

| Category | Target Path | Files |
|----------|-------------|-------|
| Intelligence | `processing/intelligence/` | daily_brief_generator, feed_health, intelligence_normalizer, intelligence_correlation_engine, intelligence_correlator_v2, intelligence_score, load_rss_to_db, normalize_sources, vulnerability_intelligence |
| Threat Actors | `processing/threat_actors/` | mitre_mapper, threat_actor_engine, threat_actor_mapper, threat_actor_profiler, threat_actor_watchlist, threat_actor_attribution |
| IOC | `processing/ioc/` | ioc_extractor, ioc_correlation, ioc_enrichment, ioc_fusion_v2, ioc_reputation, ioc_watchlist, reputation_lookup, verification_engine, virustotal_lookup, whois_lookup, geoip_lookup |
| Investigation | `processing/investigation/` | assign_case, auto_assign_officer, smart_case_assignment, officer_recommender, ai_assistant, case_summary, entity_extractor, entity_resolution, fraud_ring_detector, campaign_detector, threat_cluster_engine, graph_builder, investigation_confidence |
| Risk | `processing/risk/` | complaint_risk_score, threat_score, threat_score_v2, case_prioritizer, sector_risk_engine, attack_surface_engine, national_threat_score, threat_confidence, threat_forecast_engine |
| Evidence | `processing/evidence/` | evidence_hash, evidence_manager, evidence_verifier, chain_of_custody |
| Analytics | `processing/analytics/` | sentiment_analysis, executive_metrics, threat_trend_engine, top_entities, top_entities_dashboard, extract_db_entities |
| Reporting | `processing/reporting/` | report_generator, ai_report_generator, executive_report_engine, intelligence_report_generator |
| Status | `processing/status/` | active_incidents, incident_engine, alert_engine, case_status_manager, case_notes, case_timeline |
| Security | `processing/security/` | auth_manager, login_manager, logout_manager, session_manager, rbac, audit_logger, victim_registration, officer_registration, officer_account_generator, create_admin, logger, backup_manager |
| Scripts | `processing/scripts/` | update_scores, update_sentiment, full_system_check, dashboard_validation, check_db, count_records, show_columns, project_audit, add_*.py, create_*.py |
| Legacy | `processing/legacy/` | ioc_fusion_engine, ioc_fusion_engine_phase7_backup, ioc_reputation_engine, ioc_reputation_v2, intelligence_correlator, threat_actor_attribution |

---

## 17. Dashboard Page Map

### Target Categories

| Category | Target Path | Pages |
|----------|-------------|-------|
| Complaints | `dashboard/pages/complaints/` | complaint_form, my_complaints, track_complaint, export_complaints, victim_dashboard, victim_registration |
| Investigations | `dashboard/pages/investigations/` | investigation_panel, case_command_center, case_assignment_dashboard, case_timeline_dashboard, assigned_cases, officer_case_workspace, investigator_workspace, incident_board |
| Intelligence | `dashboard/pages/intelligence/` | analyst_operations_center, threat_intelligence_workbench, ioc_fusion_v2_dashboard, ioc_enrichment_dashboard, ioc_correlation_dashboard, ioc_fusion_dashboard, ioc_reputation_dashboard, whois_dashboard, geoip_dashboard, virustotal_dashboard, domain_intelligence_dashboard, email_intelligence_dashboard, hash_intelligence_dashboard, threat_actor_dashboard, entity_resolution_dashboard, fraud_ring_dashboard, campaign_dashboard, link_analysis_dashboard, intelligence_score_dashboard, intelligence_normalizer_dashboard, intelligence_correlation_dashboard, threat_cluster_dashboard, ai_assistant_dashboard, ai_report_dashboard, mitre_dashboard, threat_heatmap, threat_matrix, threat_ticker, verification_dashboard, vulnerability_dashboard, vulnerability_intelligence |
| Evidence | `dashboard/pages/evidence/` | chain_of_custody_dashboard |
| Analytics | `dashboard/pages/analytics/` | complaint_analytics, executive_dashboard, executive_brief, officer_analytics, officer_kpi_dashboard, officer_performance, officer_workload_dashboard, heatmap_dashboard, intelligence_report |
| Operations | `dashboard/pages/operations/` | fusion_center_home, executive_situation_room, threat_wall, threat_monitoring_dashboard, live_threat_feed, notification_center, alert_center, alert_engine_dashboard, cyber_fusion_center, cyber_fusion_v2, active_incident_center, national_threat_center, daily_brief_dashboard, threat_forecast_dashboard, threat_trend_dashboard, sector_risk_dashboard, threat_score_dashboard, incident_intelligence_dashboard, attack_surface_dashboard, advanced_correlation_dashboard, investigation_confidence_dashboard, case_intelligence_dashboard, case_prioritization_dashboard, timeline_dashboard, fraud_prediction, report_center |
| Admin | `dashboard/pages/admin/` | officer_management, officer_portal |

---

## 18. Legacy Compatibility Summary

### Files That MUST Remain (SQLite migration compatibility)

All `processing/*.py` files that are imported by dashboard pages still have SQLite fallback paths. These cannot be removed until the corresponding dashboard pages are fully migrated to API-only (no `_render_legacy_mode()`).

### Files Safe to Remove (after verification)

| File | Condition |
|------|-----------|
| `ioc_fusion_engine_phase7_backup.py` | No imports anywhere |
| `rss_collector_backup.py` | No imports anywhere |
| All `processing/test_*.py` | Not pytest-discoverable |
| `dashboard/test_complaint.py` | Not pytest-discoverable |
| `root test_*.py` | Not pytest-discoverable |
| `collectors/test_cve_feed.py` | Not pytest-discoverable |

---

## Summary Statistics

| Metric | Value |
|--------|-------|
| Total Python files | 344 |
| Total Python lines | 21,896 |
| Dashboard pages (total) | 93 |
| Dashboard pages (migrated) | 14 |
| Dashboard pages (legacy-only) | 32 |
| Dashboard pages (processing-dependent) | 41 |
| Processing modules (total) | 117 |
| Processing modules (with SQLite) | ~40 |
| Processing modules (hardcoded/static) | ~25 |
| Processing modules (scripts) | ~20 |
| Backend test files | 28 |
| Alembic migrations | 16 |
| Duplicate families | 8 |
| Dead files identified | 12 |
| Import-time side effects | 15+ files |
| Architecture violations | 1 (dashboard business logic) |
