"""Executive Intelligence Dashboard — pilot for API-first migration.

When MIGRATION_MODE=true, fetches KPIs from the FastAPI backend.
Falls back to legacy SQLite processing modules when the API is unavailable.
"""
import os

import streamlit as st

from ui_components import page_header, section_header, kpi_row, data_table


def _use_api() -> bool:
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def executive_dashboard():
    page_header(
        "Executive Intelligence Dashboard",
        subtitle="Strategic overview of threats, fraud, and campaigns.",
        icon="📊",
    )

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    """Render using backend API endpoints."""
    from dashboard.api_client import APIError, get_client

    client = get_client()

    try:
        complaints = client.complaints_kpis(days=30)
        cases = client.cases_kpis(days=30)
        iocs = client.ioc_kpis(days=30)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy mode.")
        _render_legacy_mode()
        return
    except Exception as exc:
        st.error(f"Connection error: {exc}")
        return

    kpi_row(
        [
            {"label": "Total Complaints", "value": complaints.get("total", 0), "tone": "info"},
            {"label": "Open Cases", "value": cases.get("open", 0), "tone": "warn"},
            {"label": "Total IOCs", "value": iocs.get("total", 0), "tone": "danger"},
            {"label": "MTTR (days)", "value": cases.get("mttr_days", "—"), "tone": "purple"},
        ],
        cols=4,
    )

    st.markdown("---")

    # Complaint status breakdown
    if complaints.get("by_status"):
        section_header("Complaint Status Breakdown", icon="📋")
        data_table(
            [{"Status": k, "Count": v} for k, v in complaints["by_status"].items()]
        )

    # Case categories
    if cases.get("by_category"):
        section_header("Cases by Category", icon="📁")
        data_table(
            [{"Category": k, "Count": v} for k, v in cases["by_category"].items()]
        )

    # IOC types
    if iocs.get("by_type"):
        section_header("IOCs by Type", icon="🎯")
        data_table(
            [{"Type": k, "Count": v} for k, v in iocs["by_type"].items()]
        )


def _render_legacy_mode():
    """Render using legacy SQLite processing modules."""
    from processing.executive_metrics import executive_summary
    from processing.fraud_ring_detector import detect_fraud_rings
    from processing.campaign_detector import detect_campaigns

    summary = executive_summary()
    fraud_rings = detect_fraud_rings()
    campaigns = detect_campaigns()

    kpi_row(
        [
            {"label": "Articles", "value": summary["articles"], "tone": "info"},
            {"label": "Critical Threats", "value": summary["critical"], "tone": "danger"},
            {"label": "Fraud Rings", "value": len(fraud_rings), "tone": "warn"},
            {"label": "Avg Threat Score", "value": summary["avg_score"], "tone": "purple"},
        ],
        cols=4,
    )

    st.markdown("---")

    section_header("Detected Fraud Rings", icon="🕸️")
    data_table(fraud_rings)

    section_header("Detected Campaigns", icon="🌐")
    data_table(campaigns)
