import streamlit as st

from processing.active_incidents import get_active_incidents
from ui_components import page_header, section_header, kpi_row, data_table


def active_incident_center():
    page_header("Active Incident Center", subtitle="Real-time view of active cyber crime incidents.", icon="🚨")

    df = get_active_incidents()

    if df.empty:
        st.warning("No incident data found.")
        return

    critical = len(df[df["severity"] == "Critical"])
    high = len(df[df["severity"] == "High"])
    medium = len(df[df["severity"] == "Medium"])

    kpi_row([
        {"label": "Critical", "value": critical, "tone": "danger"},
        {"label": "High", "value": high, "tone": "warn"},
        {"label": "Medium", "value": medium, "tone": "info"},
    ], cols=3)

    st.markdown("---")

    section_header("Active Incidents", icon="🚨")

    data_table(df)
