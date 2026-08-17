import streamlit as st

from processing.threat_score_v2 import calculate_threat_scores
from ui_components import page_header, kpi_row, data_table

def threat_score_dashboard():
    page_header("Threat Score Center", icon="🎯")

    df = calculate_threat_scores()

    if df.empty:
        st.warning("No threat data available.")
        return

    critical = len(df[df["risk"] == "Critical"])

    high = len(df[df["risk"] == "High"])

    kpi_row([
        {"label": "Critical Threats", "value": critical, "tone": "danger"},
        {"label": "High Threats", "value": high, "tone": "warn"},
    ], cols=2)

    data_table(df)
