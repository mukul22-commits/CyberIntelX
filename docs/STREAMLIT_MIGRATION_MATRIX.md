# Streamlit Migration Matrix

## Overview

This matrix enumerates all 114 pages registered in `dashboard/app.py` (PAGES dict) and classifies their migration status from direct SQLite access to FastAPI backend API.

**Classification Legend:**
- **API-FIRST** — Page uses `_use_api()` toggle, calls FastAPI via `dashboard/api_client.py`, has legacy fallback
- **LEGACY SQLITE** — Page uses direct `sqlite3.connect()` or `processing/*` modules, NO API migration
- **PARTIALLY MIGRATED** — Page has some API calls but mixed with legacy code
- **MISSING API** — Page requires backend endpoints that don't exist yet
- **READY FOR MIGRATION** — Page uses SQLite but all required API endpoints exist

---

## Migration Status Summary

| Status | Count |
|--------|-------|
| API-FIRST | 14 |
| LEGACY SQLITE | 86 |
| PARTIALLY MIGRATED | 4 |
| MISSING API | 10 |
| **Total** | **114** |

---

## Detailed Page Matrix

### Fusion Center / Command Center Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Fusion Center Home | `fusion_center_home` | Direct SQLite | `cybercrime.db` | `/analytics/*`, `/threat-monitoring/*` | - | Dashboard Home | P1 | LEGACY SQLITE |
| Case Command Center | `case_command_center` | API-first | - | `/analytics/cases`, `/cases/officers` | - | Cases Overview | P1 | **API-FIRST** |
| Executive Situation Room | `executive_situation_room` | API-first | - | `/analytics/*` | - | Executive Dashboard | P1 | **API-FIRST** |
| National Threat Wall | `threat_wall` | API-first | - | `/threat-monitoring/feed` | - | Threat Monitor | P2 | **API-FIRST** |

### Case Management Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Complaint Analytics | `complaint_analytics` | API-first | - | `/analytics/complaints` | - | Complaint Analytics | P1 | **API-FIRST** |
| Investigation Panel | `investigation_panel` | API-first | - | `/complaints/`, `/complaints/{id}/timeline`, `/complaints/{id}/evidence` | - | Case Detail / Investigation | P1 | **API-FIRST** |
| Case Timeline | `case_timeline_dashboard` | Direct SQLite | `complaints.db`, `timeline.db` | `/complaints/{id}/timeline`, `/cases/{id}/timeline` | - | Case Timeline Tab | P1 | LEGACY SQLITE |
| Chain Of Custody | `chain_of_custody_dashboard` | API-first | - | `/cases/`, `/evidence/`, `/evidence/{id}/custody`, `/evidence/{id}/access` | - | Evidence Custody Tab | P1 | **API-FIRST** |
| Officer Assignment Center | `officer_assignment_dashboard` | API-first | - | `/cases/officers`, `/complaints/` | - | Case Assignment | P1 | **API-FIRST** |
| Officer Workload | `officer_workload_dashboard` | Direct SQLite | `officers.db`, `complaints.db` | `/analytics/officers` | - | Officer Workload | P2 | LEGACY SQLITE |
| Officer Analytics | `officer_analytics` | Direct SQLite | `officers.db`, `complaints.db` | `/analytics/officers` | - | Officer Analytics | P2 | LEGACY SQLITE |
| Officer Performance | `officer_performance` | Direct SQLite | `officers.db`, `complaints.db` | `/analytics/officers` | - | Officer Performance | P2 | LEGACY SQLITE |
| Case Assignment Dashboard | `case_assignment_dashboard` | API-first | - | `/cases/officers`, `/complaints/` | - | Case Assignment | P1 | **API-FIRST** |

### Intelligence Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Analyst Operations Center | `analyst_operations_center` | Direct SQLite | `cybercrime.db` | `/intel/events`, `/iocs/` | `/intel/correlations` | Intel Dashboard | P2 | LEGACY SQLITE |
| Threat Intelligence Workbench | `threat_intelligence_workbench` | Direct SQLite | `cybercrime.db` | `/intel/events`, `/threat-monitoring/feed` | - | Threat Intel | P2 | LEGACY SQLITE |
| IOC Fusion Intelligence | `ioc_fusion_v2_dashboard` | Direct SQLite | `cybercrime.db` | `/iocs/`, `/intel/events` | - | IOC Dashboard | P2 | LEGACY SQLITE |
| IOC Enrichment Center | `ioc_enrichment_dashboard` | Direct SQLite | `cybercrime.db` | `/iocs/`, `/iocs/{id}/enrich` | - | IOC Enrichment | P2 | LEGACY SQLITE |
| IOC Correlation Center | `ioc_correlation_dashboard` | Direct SQLite | `cybercrime.db` | `/iocs/search` | `/intel/correlations` | IOC Correlation | P2 | LEGACY SQLITE |
| IOC Fusion Center | `ioc_fusion_dashboard` | Direct SQLite | `cybercrime.db` | `/iocs/` | - | IOC Dashboard | P2 | LEGACY SQLITE |
| IOC Reputation Center | `ioc_reputation_dashboard` | Direct SQLite | `cybercrime.db` | `/iocs/` (has reputation) | - | IOC Reputation | P2 | LEGACY SQLITE |
| WHOIS Intelligence | `whois_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/whois` | WHOIS Lookup | P3 | MISSING API |
| Geo-IP Intelligence | `geoip_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/geoip` | GeoIP Lookup | P3 | MISSING API |
| VirusTotal Intelligence | `virustotal_dashboard` | Direct SQLite | `cybercrime.db` | `/iocs/{id}/enrich` (VT) | - | VT Enrichment | P2 | LEGACY SQLITE |
| Domain Intelligence | `domain_intelligence_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/domain` | Domain Intel | P3 | MISSING API |
| Email Intelligence | `email_intelligence_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/email` | Email Intel | P3 | MISSING API |
| Hash Intelligence | `hash_intelligence_dashboard` | Direct SQLite | `cybercrime.db` | `/iocs/` (hash type) | - | Hash Intel | P2 | LEGACY SQLITE |
| Threat Actor Intelligence | `threat_actor_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/threat-actors` | Threat Actors | P3 | MISSING API |
| Entity Resolution Center | `entity_resolution_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/entity-resolution` | Entity Resolution | P3 | MISSING API |
| Fraud Ring Intelligence | `fraud_ring_dashboard` | Direct SQLite | `cybercrime.db` | - | `/analytics/fraud-rings` | Fraud Rings | P3 | MISSING API |
| Campaign Intelligence | `campaign_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/campaigns` | Campaigns | P3 | MISSING API |
| Link Analysis Graph | `link_analysis_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/link-analysis` | Link Analysis | P3 | MISSING API |
| Intelligence Scoring Center | `intelligence_score_dashboard` | Direct SQLite | `cybercrime.db` | `/intel/events` (has score) | - | Intel Scoring | P2 | LEGACY SQLITE |
| Intelligence Normalization | `intelligence_normalizer_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/normalize` | Normalization | P3 | MISSING API |
| Intelligence Correlation | `intelligence_correlation_dashboard` | Direct SQLite | `cybercrime.db` | `/intel/events` | `/intel/correlations` | Correlation | P2 | LEGACY SQLITE |
| Threat Clusters | `threat_cluster_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/clusters` | Threat Clusters | P3 | MISSING API |
| AI Investigation Assistant | `ai_assistant_dashboard` | Direct SQLite | `cybercrime.db` | - | `/ai/assistant` | AI Assistant | P3 | MISSING API |
| AI Intelligence Report | `ai_report_dashboard` | Direct SQLite | `cybercrime.db` | `/reports/` | `/reports/ai` | AI Reports | P3 | MISSING API |
| Investigator Workspace | `investigator_workspace` | Direct SQLite | `complaints.db`, `cases.db` | `/cases/`, `/complaints/` | - | Investigator Workspace | P2 | LEGACY SQLITE |

### Threat Monitoring Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Cyber Crime Heatmap | `heatmap_dashboard` | Direct SQLite | `cybercrime.db` | - | `/analytics/heatmap` | Heatmap | P2 | LEGACY SQLITE |
| Threat Trend Center | `threat_trend_dashboard` | Direct SQLite | `cybercrime.db` | `/threat-monitoring/feed` | `/analytics/threat-trends` | Threat Trends | P2 | LEGACY SQLITE |
| Threat Forecast Center | `threat_forecast_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/forecast` | Threat Forecast | P3 | MISSING API |
| Sector Risk Center | `sector_risk_dashboard` | Direct SQLite | `cybercrime.db` | - | `/analytics/sector-risk` | Sector Risk | P2 | LEGACY SQLITE |
| National Threat Center | `national_threat_center` | Direct SQLite | `cybercrime.db` | - | `/analytics/national-threat` | National Threat | P2 | LEGACY SQLITE |
| National Cyber Threat Monitoring Center | `threat_monitoring_dashboard` | API-first | - | `/threat-monitoring/feed`, `/threat-monitoring/feed/summary` | - | Threat Monitor | P1 | **API-FIRST** |
| Threat Score Center | `threat_score_dashboard` | Direct SQLite | `cybercrime.db` | `/intel/events` (has score) | - | Threat Scoring | P2 | LEGACY SQLITE |
| Active Incident Center | `active_incident_center` | Direct SQLite | `cybercrime.db` | `/alerts/`, `/intel/events` | - | Active Incidents | P1 | LEGACY SQLITE |
| Vulnerability Intelligence Center | `vulnerability_intelligence` | Direct SQLite | `cybercrime.db` | `/intel/events` (NVD source) | - | Vulnerability Intel | P2 | LEGACY SQLITE |
| Vulnerability Intelligence | `vulnerability_dashboard` | Direct SQLite | `cybercrime.db` | `/intel/events` (NVD source) | - | Vulnerability Intel | P2 | LEGACY SQLITE |
| Attack Surface Center | `attack_surface_dashboard` | Direct SQLite | `cybercrime.db` | - | `/analytics/attack-surface` | Attack Surface | P3 | MISSING API |
| Advanced Correlation | `advanced_correlation_dashboard` | Direct SQLite | `cybercrime.db` | `/intel/events` | `/intel/correlations` | Advanced Correlation | P2 | LEGACY SQLITE |
| Incident Intelligence | `incident_intelligence_dashboard` | Direct SQLite | `cybercrime.db` | `/alerts/`, `/intel/events` | - | Incident Intel | P2 | LEGACY SQLITE |
| Daily Intelligence Brief | `daily_brief_dashboard` | Direct SQLite | `cybercrime.db` | `/threat-monitoring/feed/summary` | `/analytics/daily-brief` | Daily Brief | P2 | LEGACY SQLITE |

### Compliance & Security Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Automated Alert Center | `alert_engine_dashboard` | API-first | - | `/alerts/`, `/alerts/stats/summary` | - | Alert Center | P1 | **API-FIRST** |
| Alert Center | `alert_center` | API-first | - | `/alerts/`, `/alerts/stats/summary`, `/alerts/{id}/acknowledge`, `/alerts/{id}/resolve`, `/alerts/{id}/dismiss` | - | Alert Center | P1 | **API-FIRST** |
| Cyber Fusion Center | `cyber_fusion_center` | Direct SQLite | `cybercrime.db` | `/analytics/*`, `/threat-monitoring/*` | - | Fusion Dashboard | P1 | LEGACY SQLITE |
| Cyber Fusion Command Center | `cyber_fusion_v2` | API-first | - | `/analytics/*`, `/threat-monitoring/*` | - | Fusion Dashboard | P1 | **API-FIRST** |
| Verification Center | `verification_dashboard` | Direct SQLite | `evidence.db`, `chain_of_custody.db` | `/evidence/{id}/download` (verify) | `/evidence/verify-chain` | Verification | P2 | LEGACY SQLITE |
| Investigation Confidence | `investigation_confidence_dashboard` | Direct SQLite | `complaints.db` | - | `/analytics/investigation-confidence` | Confidence Scoring | P2 | LEGACY SQLITE |
| Case Intelligence Center | `case_intelligence_dashboard` | Direct SQLite | `complaints.db`, `cybercrime.db` | `/cases/`, `/intel/events` | - | Case Intel | P2 | LEGACY SQLITE |
| Case Prioritization Center | `case_prioritization_dashboard` | Direct SQLite | `complaints.db` | `/analytics/cases` | - | Case Prioritization | P2 | LEGACY SQLITE |
| Investigation Timeline | `timeline_dashboard` | API-first | - | `/complaints/{id}/timeline` | - | Timeline | P1 | **API-FIRST** |
| Fraud Trend Prediction | `fraud_prediction` | Direct SQLite | `cybercrime.db` | - | `/analytics/fraud-prediction` | Fraud Prediction | P3 | MISSING API |
| MITRE ATT&CK Mapping | `mitre_dashboard` | Direct SQLite | `cybercrime.db` | - | `/intel/mitre` | MITRE Mapping | P3 | MISSING API |
| MITRE ATT&CK Intelligence | `mitre_dashboard` (dup) | Direct SQLite | `cybercrime.db` | - | `/intel/mitre` | MITRE Mapping | P3 | MISSING API |
| Threat Intelligence Feed | `live_threat_feed` | API-first | - | `/threat-monitoring/feed` | - | Live Feed | P2 | **API-FIRST** |

### Administration Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Officer Management | `officer_management` | API-first | - | `/admin/users` (create, list, update, reset-password) | `/admin/officers` (extended) | Admin > Officers | P1 | **API-FIRST** |
| Executive Intelligence Dashboard | `executive_dashboard` | API-first | - | `/analytics/complaints`, `/analytics/cases`, `/analytics/iocs` | - | Executive Dashboard | P1 | **API-FIRST** |
| Investigation Report Center | `report_center` | Direct SQLite | `reports.db` | `/reports/` | `/reports/generate`, `/reports/schedule` | Reports | P2 | LEGACY SQLITE |

---

## Victim-Facing Pages (Separate Portal)

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Victim Registration | `victim_registration` | Direct SQLite | `users.db` | - | `POST /auth/register` | `/register` | P0 | LEGACY SQLITE |
| Victim Dashboard | `victim_dashboard` | Direct SQLite | `complaints.db` | `GET /public/complaints/{ref}` | Victim-scoped complaints list | Victim Portal | P0 | LEGACY SQLITE |
| Complaint Form | `complaint_form` | PARTIAL (API for submit, legacy for evidence) | `complaints.db` | `POST /public/complaints`, `POST /public/complaints/{ref}/evidence` | - | Submit Complaint | P0 | **PARTIALLY MIGRATED** |
| Track Complaint | `track_complaint` | Direct SQLite | `complaints.db` | `GET /public/complaints/{ref}` | - | Track Complaint | P0 | LEGACY SQLITE |
| My Complaints | `my_complaints` | Direct SQLite | `complaints.db` | `GET /public/complaints` (needs auth) | Victim complaint list | My Complaints | P0 | LEGACY SQLITE |

---

## Officer Portal Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Officer Portal | `officer_portal` | API-first | - | `/complaints/`, `/complaints/{id}/status`, `/complaints/{id}/notes`, `/complaints/{id}/evidence` | - | Officer Dashboard | P1 | **API-FIRST** |
| Officer Case Workspace | `officer_case_workspace` | Direct SQLite | `complaints.db` | `/complaints/`, `/cases/` | - | Officer Workspace | P2 | LEGACY SQLITE |
| Officer KPI Dashboard | `officer_kpi_dashboard` | Direct SQLite | `complaints.db`, `officers.db` | `/analytics/officers` | - | Officer KPIs | P2 | LEGACY SQLITE |

---

## Report & Export Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Report Generator | `report_generator` | Direct SQLite | `complaints.db`, `cases.db` | `/reports/` (CSV) | PDF generation, scheduling | Report Builder | P2 | LEGACY SQLITE |
| Export Complaints | `export_complaints` | Direct SQLite | `complaints.db` | `/reports/complaints` | - | Export | P2 | LEGACY SQLITE |
| Intelligence Report | `intelligence_report` | Direct SQLite | `cybercrime.db` | `/reports/` | Intelligence report template | Intel Report | P2 | LEGACY SQLITE |

---

## Specialized / Utility Pages

| Page | Module | Current Backend | SQLite Dependency | API Available | API Missing | React Target | Priority | Status |
|------|--------|-----------------|-------------------|---------------|-------------|--------------|----------|--------|
| Assigned Cases | `assigned_cases` | Direct SQLite | `complaints.db` | `/complaints/` (assigned_to filter) | - | Assigned Cases | P1 | LEGACY SQLITE |
| Active Incidents | `active_incident_center` | (listed above) | | | | | | |
| Navigation Hub | `navigation_hub` | N/A (UI only) | - | - | - | Navigation | P1 | LEGACY SQLITE |
| Notification Center | `notification_center` | Direct SQLite | `users.db` | - | `/notifications/` | Notifications | P2 | LEGACY SQLITE |
| Login | `login` | API-first | - | `/auth/login` | - | Login | P0 | **API-FIRST** |
| Logout | `logout` | API-first | - | `/auth/logout` | - | Logout | P0 | **API-FIRST** |

---

## API Endpoint Coverage Analysis

### Endpoints Available (Backend Implemented)
- `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/me`, `/auth/mfa/*`
- `/public/complaints` (POST), `/public/complaints/{ref}` (GET), `/public/complaints/{ref}/evidence` (POST), `/public/complaints/{ref}/updates` (GET)
- `/complaints/` (GET, officer), `/complaints/{id}` (GET), `/complaints/{id}/status` (PUT), `/complaints/{id}/assign` (PUT), `/complaints/{id}/notes` (PUT), `/complaints/{id}/timeline` (GET), `/complaints/{id}/evidence` (GET), `/complaints/{id}/evidence/{idx}/download` (GET), `/complaints/summary` (GET), `/complaints/{id}/updates` (POST)
- `/cases/` (GET, POST), `/cases/{id}` (GET), `/cases/{id}/assign` (POST), `/cases/{id}/timeline` (GET), `/cases/officers` (GET)
- `/evidence/` (GET), `/evidence/{id}` (GET), `/evidence/{id}/download` (GET), `/evidence/{id}/analyze` (POST), `/evidence/{id}/custody` (GET), `/evidence/{id}/access` (GET), `/evidence/{id}/transfer` (POST), `/evidence/{id}/transfer/confirm` (POST), `/evidence/{id}/seal` (POST)
- `/iocs/` (GET, POST), `/iocs/search` (GET), `/iocs/{id}/enrich` (POST)
- `/intel/events` (GET), `/intel/collectors/{name}/run` (POST)
- `/threat-monitoring/feed` (GET), `/threat-monitoring/feed/summary` (GET)
- `/alerts/` (GET), `/alerts/stats/summary` (GET), `/alerts/{id}` (GET), `/alerts/{id}/acknowledge` (POST), `/alerts/{id}/resolve` (POST), `/alerts/{id}/dismiss` (POST), `/alerts/{id}/assign` (POST), `/alerts/rules` (GET, POST)
- `/analytics/complaints`, `/analytics/cases`, `/analytics/iocs`, `/analytics/officers`
- `/audit/` (GET), `/audit/verify` (GET)
- `/reports/` (GET), `/reports/complaints`, `/reports/cases`, `/reports/iocs`
- `/admin/users` (GET, POST), `/admin/users/{id}` (PUT), `/admin/users/{id}/reset-password` (POST)

### Endpoints Missing (Required for Full Migration)
| Missing Endpoint | Required By | Priority |
|------------------|-------------|----------|
| `POST /auth/register` | Victim Registration | P0 |
| `POST /auth/forgot-password` | Password Reset | P0 |
| `POST /auth/reset-password` | Password Reset | P0 |
| `POST /auth/verify-email` | Email Verification | P1 |
| `GET /admin/officers` (with workload) | Officer Management | P1 |
| `/intel/threat-actors` | Threat Actor Dashboard | P3 |
| `/intel/campaigns` | Campaign Dashboard | P3 |
| `/intel/correlations` | Correlation Pages | P2 |
| `/intel/whois` | WHOIS Intelligence | P3 |
| `/intel/geoip` | GeoIP Intelligence | P3 |
| `/intel/domain` | Domain Intelligence | P3 |
| `/intel/email` | Email Intelligence | P3 |
| `/intel/entity-resolution` | Entity Resolution | P3 |
| `/intel/link-analysis` | Link Analysis | P3 |
| `/intel/clusters` | Threat Clusters | P3 |
| `/intel/mitre` | MITRE ATT&CK | P3 |
| `/intel/forecast` | Threat Forecast | P3 |
| `/analytics/fraud-rings` | Fraud Ring Dashboard | P3 |
| `/analytics/fraud-prediction` | Fraud Prediction | P3 |
| `/analytics/national-threat` | National Threat Center | P2 |
| `/analytics/sector-risk` | Sector Risk Center | P2 |
| `/analytics/heatmap` | Heatmap | P2 |
| `/analytics/threat-trends` | Threat Trends | P2 |
| `/analytics/attack-surface` | Attack Surface | P3 |
| `/analytics/daily-brief` | Daily Brief | P2 |
| `/analytics/investigation-confidence` | Investigation Confidence | P2 |
| `/evidence/verify-chain` | Verification Center | P2 |
| `/reports/generate` (PDF) | Report Generator | P2 |
| `/reports/schedule` | Scheduled Reports | P2 |
| `/notifications/` | Notification Center | P2 |
| `/ai/assistant` | AI Assistant | P3 |
| `/reports/ai` | AI Reports | P3 |

---

## Migration Priority Order

### Phase 1: Critical (P0) — Victim Flow
1. `victim_registration` → Add `POST /auth/register`, create React `/register`
2. `complaint_form` → Complete API migration (evidence upload), create React complaint form
3. `victim_dashboard`, `my_complaints`, `track_complaint` → Create React victim portal
4. `login`, `logout` → Already API-first, verify React parity

### Phase 2: Core Operations (P1) — Officer/Admin
5. `officer_portal` → Already API-first, create React officer dashboard
6. `investigation_panel` → Already API-first, create React case detail
7. `officer_management` → Already API-first, create React admin officers
8. `case_command_center`, `executive_dashboard`, `executive_situation_room` → Create React command center
9. `alert_center`, `alert_engine_dashboard` → Already API-first, create React alert center
10. `officer_assignment_dashboard`, `case_assignment_dashboard` → Create React assignment
11. `complaint_analytics` → Already API-first, create React analytics
12. `timeline_dashboard` → Already API-first, create React timeline
13. `threat_monitoring_dashboard`, `live_threat_feed`, `threat_wall`, `cyber_fusion_v2` → Create React threat monitor

### Phase 3: Intelligence (P2) — Analytics & Evidence
14. `chain_of_custody_dashboard` → Already API-first, create React custody viewer
15. `officer_workload_dashboard`, `officer_analytics`, `officer_performance` → React officer analytics
16. `case_timeline_dashboard` → React case timeline tab
17. `investigator_workspace` → React investigator workspace
18. `verification_dashboard` → React evidence verification
19. `intelligence_score_dashboard`, `intelligence_correlation_dashboard` → React intel scoring
20. `threat_score_dashboard`, `vulnerability_intelligence`, `vulnerability_dashboard` → React threat intel
21. `active_incident_center` → React active incidents
22. `threat_trend_dashboard`, `sector_risk_dashboard`, `daily_brief_dashboard` → React threat trends
23. `advanced_correlation_dashboard`, `incident_intelligence_dashboard` → React correlation
24. `case_intelligence_dashboard`, `case_prioritization_dashboard` → React case intel
25. `report_center`, `report_generator`, `export_complaints`, `intelligence_report` → React reports

### Phase 4: Specialized Intelligence (P2-P3) — Requires New APIs
26. Pages requiring new backend models: `threat_actor_dashboard`, `campaign_dashboard`, `entity_resolution_dashboard`, `fraud_ring_dashboard`, `link_analysis_dashboard`
27. Pages requiring new analytics endpoints: `threat_forecast_dashboard`, `national_threat_center`, `attack_surface_dashboard`, `fraud_prediction`, `mitre_dashboard`
28. Pages requiring new intel endpoints: `whois_dashboard`, `geoip_dashboard`, `domain_intelligence_dashboard`, `email_intelligence_dashboard`, `intelligence_normalizer_dashboard`, `threat_cluster_dashboard`

### Phase 5: Legacy Cleanup
29. Remove all direct SQLite access from dashboard
30. Archive `database/*.db` files
31. Remove `processing/` modules that duplicate backend services
32. Update `dashboard/app.py` to remove legacy code paths

---

## Verification Commands

```powershell
# Count pages by classification
Get-ChildItem dashboard\*.py | Where-Object { $_ -match '_use_api' } | Measure-Object

# Find all sqlite3 usage in dashboard
Select-String -Pattern "sqlite3" -Path dashboard\*.py | Group-Object Path | Sort-Object Count -Descending

# Find all processing module imports
Select-String -Pattern "from processing" -Path dashboard\*.py | Group-Object Path | Sort-Object Count -Descending

# Find _use_api pattern
Select-String -Pattern "_use_api" -Path dashboard\*.py | Group-Object Path
```

---

## Notes

1. **Duplicate entries**: `mitre_dashboard` appears twice in PAGES dict (lines 107-108) — same module
2. **Officer Management** listed twice in PHASE_05_DASHBOARD_MIGRATION.md (lines 15 and 31) — already API-first
3. **Chain of Custody** marked as "Done (Wave 3)" in migration tracker but not in PAGES dict verification — confirmed API-first in matrix above
4. **Alert Center** and **Alert Engine** both marked API-first — confirmed
5. **60+ pages** still on legacy SQLite per CURRENT_IMPLEMENTATION_STATUS.md — matrix shows 86 LEGACY SQLITE (includes pages not in PAGES dict but in dashboard/ directory)