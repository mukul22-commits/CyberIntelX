import streamlit as st

from processing.alert_engine import generate_alerts
from ui_components import page_header, section_header, kpi_row, data_table


def alert_engine_dashboard():
    page_header("Alert Engine", subtitle="Automated alert generation and monitoring.", icon="🚨")

    alerts = generate_alerts()

    if alerts.empty:
        st.success("No active alerts.")
        return

    kpi_row([
        {"label": "Active Alerts", "value": len(alerts), "tone": "info"},
    ], cols=1)

    section_header("Alert Feed", icon="🚨")

    data_table(alerts)

    critical = alerts[alerts["severity"] == "Critical"]

    if not critical.empty:
        st.error(f"{len(critical)} Critical Alerts")
