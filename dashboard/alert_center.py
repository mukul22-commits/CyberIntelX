"""Alert Center — API-first migration.

When MIGRATION_MODE=true, fetches alerts from the FastAPI backend.
Falls back to legacy SQLite when the API is unavailable.
"""
import os

import streamlit as st

from ui_components import page_header, section_header, kpi_row, data_table


def _use_api() -> bool:
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def alert_center():
    page_header("Alert Center", subtitle="Monitor critical and high-risk alerts.", icon="🚨")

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
        # Get recent alerts (limit 50)
        alerts = client.list_alerts(limit=50, offset=0)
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

    critical_count = by_severity.get("CRITICAL", 0)
    high_count = by_severity.get("HIGH", 0)
    new_count = by_status.get("NEW", 0)
    acknowledged_count = by_status.get("ACKNOWLEDGED", 0)
    resolved_count = by_status.get("RESOLVED", 0)
    dismissed_count = by_status.get("DISMISSED", 0)

    kpi_row([
        {"label": "Total Alerts", "value": total_alerts, "tone": "info"},
        {"label": "Critical", "value": critical_count, "tone": "danger"},
        {"label": "High", "value": high_count, "tone": "warn"},
        {"label": "New", "value": new_count, "tone": "info"},
        {"label": "Acknowledged", "value": acknowledged_count, "tone": "warn"},
        {"label": "Resolved", "value": resolved_count, "tone": "success"},
        {"label": "Dismissed", "value": dismissed_count, "tone": "purple"},
    ], cols=4)

    st.markdown("---")

    # Severity breakdown
    if by_severity:
        section_header("Alerts by Severity", icon="📊")
        data_table([{"Severity": k, "Count": v} for k, v in by_severity.items()])

    # Status breakdown
    if by_status:
        section_header("Alerts by Status", icon="📋")
        data_table([{"Status": k, "Count": v} for k, v in by_status.items()])

    st.markdown("---")

    # Alert list with actions
    section_header("Recent Alerts", icon="🚨")

    if not alerts:
        st.success("No alerts found")
        return

    # Display alerts in a table with action buttons
    for alert in alerts:
        with st.expander(f"{alert.get('severity', '')} - {alert.get('title', 'Untitled')} ({alert.get('status', '')})"):
            col1, col2, col3 = st.columns([3, 1, 1])

            with col1:
                st.write(f"**Rule:** {alert.get('rule_name', 'Unknown')}")
                st.write(f"**Message:** {alert.get('message', 'No message')}")
                st.write(f"**Source:** {alert.get('source_type', 'Unknown')} / {alert.get('source_id', 'N/A')}")
                st.write(f"**Related Value:** {alert.get('related_value', 'N/A')}")
                st.write(f"**Created:** {alert.get('created_at', 'Unknown')}")

            with col2:
                st.write(f"**Status:** {alert.get('status', 'Unknown')}")
                st.write(f"**Severity:** {alert.get('severity', 'Unknown')}")
                st.write(f"**Hit Count:** {alert.get('hit_count', 1)}")

            with col3:
                alert_id = alert.get("id")
                current_status = alert.get("status")

                if current_status == "NEW":
                    if st.button("Acknowledge", key=f"ack_{alert_id}", width="stretch"):
                        try:
                            client.acknowledge_alert(alert_id)
                            st.success("Alert acknowledged")
                            st.rerun()
                        except APIError as exc:
                            st.error(f"Failed: {exc.detail}")

                    if st.button("Dismiss", key=f"dismiss_{alert_id}", width="stretch"):
                        try:
                            client.dismiss_alert(alert_id)
                            st.success("Alert dismissed")
                            st.rerun()
                        except APIError as exc:
                            st.error(f"Failed: {exc.detail}")

                elif current_status == "ACKNOWLEDGED":
                    if st.button("Resolve", key=f"resolve_{alert_id}", width="stretch"):
                        try:
                            client.resolve_alert(alert_id)
                            st.success("Alert resolved")
                            st.rerun()
                        except APIError as exc:
                            st.error(f"Failed: {exc.detail}")

                    if st.button("Dismiss", key=f"dismiss_{alert_id}", width="stretch"):
                        try:
                            client.dismiss_alert(alert_id)
                            st.success("Alert dismissed")
                            st.rerun()
                        except APIError as exc:
                            st.error(f"Failed: {exc.detail}")

                elif current_status in ("RESOLVED", "DISMISSED"):
                    st.info(f"Alert is {current_status.lower()}")


def _render_legacy_mode():
    """Render using legacy SQLite (complaints.db - high risk complaints)."""
    import sqlite3
    import pandas as pd

    conn = sqlite3.connect("database/complaints.db")

    try:
        complaints = pd.read_sql("SELECT * FROM complaints", conn)

        critical = complaints[complaints["priority"] == "Critical"]
        high_risk = complaints[complaints["risk_score"] >= 80]

        kpi_row([
            {"label": "Critical Cases", "value": len(critical), "tone": "danger"},
            {"label": "High Risk Cases", "value": len(high_risk), "tone": "warn"},
        ], cols=2)

        st.markdown("---")

        section_header("Critical Alerts (Legacy: High-Risk Complaints)", icon="🚨")

        if len(critical) == 0:
            st.success("No critical alerts")
        else:
            data_table(critical[["id", "name", "category", "risk_score", "priority", "status"]])

    except Exception as e:
        st.error(str(e))

    finally:
        conn.close()