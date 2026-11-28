"""Alert Engine — API-first migration.

When MIGRATION_MODE=true, fetches alerts from the FastAPI backend.
Falls back to legacy processing.alert_engine when the API is unavailable.
"""
import os

import streamlit as st

from ui_components import page_header, section_header, kpi_row, data_table


def _use_api() -> bool:
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def alert_engine_dashboard():
    page_header("Alert Engine", subtitle="Automated alert generation and monitoring.", icon="🚨")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    """Render using backend API endpoints."""
    from dashboard.api_client import APIError, get_client

    client = get_client()

    try:
        # Get alert statistics
        stats = client.alert_stats()
        # Get recent alerts
        alerts = client.list_alerts(limit=100, offset=0)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy mode.")
        _render_legacy_mode()
        return
    except Exception as exc:
        st.error(f"Connection error: {exc}")
        return

    total_alerts = stats.get("total", 0)
    by_severity = stats.get("by_severity", {})
    by_status = stats.get("by_status", {})

    kpi_row([
        {"label": "Total Alerts", "value": total_alerts, "tone": "info"},
        {"label": "Critical", "value": by_severity.get("CRITICAL", 0), "tone": "danger"},
        {"label": "High", "value": by_severity.get("HIGH", 0), "tone": "warn"},
        {"label": "New", "value": by_status.get("NEW", 0), "tone": "info"},
        {"label": "Acknowledged", "value": by_status.get("ACKNOWLEDGED", 0), "tone": "warn"},
        {"label": "Resolved", "value": by_status.get("RESOLVED", 0), "tone": "success"},
        {"label": "Dismissed", "value": by_status.get("DISMISSED", 0), "tone": "purple"},
    ], cols=4)

    st.markdown("---")

    section_header("Alert Feed", icon="🚨")

    if not alerts:
        st.success("No active alerts.")
        return

    # Display as table
    display_data = []
    for alert in alerts:
        display_data.append({
            "ID": alert.get("id", "")[:8],
            "Severity": alert.get("severity", ""),
            "Status": alert.get("status", ""),
            "Title": alert.get("title", ""),
            "Rule": alert.get("rule_name", ""),
            "Source": alert.get("source_type", ""),
            "Created": alert.get("created_at", "")[:19] if alert.get("created_at") else "",
        })
    data_table(display_data)

    # Critical alerts warning
    critical_count = by_severity.get("CRITICAL", 0)
    if critical_count > 0:
        st.error(f"{critical_count} Critical Alerts")


def _render_legacy_mode():
    """Render using legacy processing.alert_engine."""
    from processing.alert_engine import generate_alerts

    alerts = generate_alerts()

    if alerts.empty:
        st.success("No active alerts.")
        return

    kpi_row([
        {"label": "Active Alerts", "value": len(alerts), "tone": "info"},
    ], cols=1)

    section_header("Alert Feed (Legacy)", icon="🚨")
    data_table(alerts)

    critical = alerts[alerts["severity"] == "Critical"]
    if not critical.empty:
        st.error(f"{len(critical)} Critical Alerts")