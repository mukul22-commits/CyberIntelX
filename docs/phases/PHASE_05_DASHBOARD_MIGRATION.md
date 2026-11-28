# Phase 5 Dashboard Migration Tracker

This document tracks which Streamlit dashboard pages have been migrated from
direct SQLite access to the FastAPI backend API.

## Migration Status

### Migrated (API-first, with legacy fallback)

| Page | Module | API Endpoints Used | Status |
|------|--------|-------------------|--------|
| Executive Dashboard | `executive_dashboard.py` | `/analytics/complaints`, `/analytics/cases`, `/analytics/iocs` | **Done** |
| Login | `login.py` | `/auth/login` (JWT) | **Done** |
| Logout | `logout.py` | `/auth/logout` | **Done** |
| Officer Management | `officer_management.py` | `/admin/users`, `/cases/officers` | **Done (Wave 2)** |
| Officer Portal | `officer_portal.py` | `/complaints/`, `/complaints/{id}/status`, `/complaints/{id}/notes`, `/complaints/{id}/evidence` | **Done (Wave 2)** |
| Chain of Custody | `chain_of_custody_dashboard.py` | `/cases/`, `/evidence/`, `/evidence/{id}/custody`, `/evidence/{id}/access` | **Done (Wave 3)** |
| Alert Center | `alert_center.py` | `/alerts/`, `/alerts/stats/summary`, `/alerts/{id}/acknowledge`, `/alerts/{id}/resolve`, `/alerts/{id}/dismiss` | **Done (Wave 3)** |
| Alert Engine | `alert_engine_dashboard.py` | `/alerts/`, `/alerts/stats/summary` | **Done (Wave 3)** |

### Not Yet Migrated (still direct SQLite)

Each page below reads from SQLite via `processing/` modules or raw `sqlite3`.
To migrate: replace `processing.xxx` calls with `get_client().method()`, add
`try/except APIError` with legacy fallback (same pattern as `executive_dashboard.py`).

| Page | Module | SQLite Source | Target API |
|------|--------|---------------|-----------|
| Complaint Form | `complaint_form.py` | complaints.db | `/public/complaints` (POST) |
| Officer Assignment Center | `officer_assignment_dashboard.py` | officers.db | `/cases/officers` |
| Officer Management | `officer_management.py` | officers.db, users.db | `/admin/users` |

### Pages Without Backend Equivalent (new API needed)

These pages use complex `processing/` logic that has no corresponding backend
service yet. They require new API endpoints before migration:

| Page | Processing Module | New API Needed |
|------|------------------|----------------|
| Fraud Ring Dashboard | `fraud_ring_detector.py` | `/analytics/fraud-rings` |
| Campaign Dashboard | `campaign_detector.py` | `/analytics/campaigns` |
| Threat Actor Dashboard | `threat_actor_profiler.py` | `/intel/threat-actors` |
| Threat Forecast | `threat_forecast_engine.py` | `/intel/forecast` |
| Link Analysis | `link_analysis_dashboard.py` | `/intel/link-analysis` |
| Entity Resolution | `entity_resolution_dashboard.py` | `/intel/entity-resolution` |
| Fraud Prediction | `fraud_prediction.py` | `/analytics/fraud-prediction` |
| National Threat Center | `national_threat_score.py` | `/analytics/national-threat` |

## Migration Pattern

For each page, follow this pattern (example from `executive_dashboard.py`):

```python
import os
import streamlit as st

def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")

def page_function():
    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()

def _render_api_mode():
    from dashboard.api_client import APIError, get_client
    client = get_client()
    try:
        data = client.some_endpoint()
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return
    # ... render from API data

def _render_legacy_mode():
    # ... existing SQLite-based code unchanged
```

## How to Migrate a Page

1. Identify the SQLite reads (`pd.read_sql`, `sqlite3.connect`, `processing.xxx`)
2. Map them to API endpoints (see table above)
3. Copy the page module, add `_render_api_mode()` + `_render_legacy_mode()` split
4. Wire `_use_api()` toggle
5. Test both modes
6. Move to this section of the tracker

## Remaining After Full Migration

Once all pages are migrated (MIGRATION_MODE=true for all):
- Phase 5.10: Remove direct SQLite reads from dashboard code
- Archive `database/*.db` files
- Update AGENTS.md to reflect new architecture
- CI gate: add integration tests against PG
