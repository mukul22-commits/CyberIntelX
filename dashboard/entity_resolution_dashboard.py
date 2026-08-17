import streamlit as st

from processing.entity_resolution import resolve_entities
from ui_components import page_header, section_header, kpi_row, data_table


def entity_resolution_dashboard():
    page_header("Entity Resolution Center", subtitle="Identify linked entities across complaint cases.", icon="🧠")

    df = resolve_entities()

    if df.empty:
        st.warning("No linked entities found.")
        return

    kpi_row([
        {"label": "Unique Entities", "value": len(df), "tone": "info"},
        {"label": "Most Linked Cases", "value": df["linked_cases"].max(), "tone": "purple"},
    ], cols=2)

    st.markdown("---")

    section_header("Linked Entities", icon="🧠")

    data_table(df.sort_values("linked_cases", ascending=False))

    st.markdown("---")

    section_header("Potential Fraud Rings", icon="🕸️")

    fraud_rings = df[df["linked_cases"] >= 2]

    data_table(fraud_rings)

    if len(fraud_rings) > 0:
        st.error(f"{len(fraud_rings)} suspicious entities detected.")
