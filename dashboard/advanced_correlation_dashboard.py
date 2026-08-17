import streamlit as st

from processing.intelligence_correlator_v2 import correlate_intelligence
from ui_components import page_header, section_header, kpi_row, data_table


def advanced_correlation_dashboard():
    page_header("Advanced Correlation Engine", subtitle="Cross-source intelligence correlation results.", icon="🔗")

    df = correlate_intelligence()

    if df.empty:
        st.warning("No correlations found.")
        return

    kpi_row([
        {"label": "Total Correlations", "value": len(df), "tone": "info"},
    ], cols=1)

    section_header("Correlation Results", icon="🔗")

    data_table(df)
