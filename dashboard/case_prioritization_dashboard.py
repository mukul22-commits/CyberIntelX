import streamlit as st

from processing.case_prioritizer import prioritize_cases
from ui_components import page_header, section_header, data_table


def case_prioritization_dashboard():
    page_header("Case Prioritization Center", subtitle="Prioritized case queue based on risk and impact.", icon="🎯")

    df = prioritize_cases()

    if df.empty:
        st.warning("No complaints available.")
        return

    section_header("Priority Queue", icon="🎯")

    data_table(df[["id", "name", "category", "risk_score", "priority"]])
