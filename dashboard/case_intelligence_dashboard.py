import streamlit as st

from processing.case_intelligence import build_case_intelligence
from ui_components import page_header, section_header, data_table


def case_intelligence_dashboard():
    page_header("Case Intelligence Center", subtitle="Enriched intelligence derived from complaint cases.", icon="🧠")

    df = build_case_intelligence()

    if df.empty:
        st.warning("No complaints found.")
        return

    section_header("Intelligence Feed", icon="🧠")

    data_table(df)
