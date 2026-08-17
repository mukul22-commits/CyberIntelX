import streamlit as st
import plotly.express as px

from processing.attack_surface_engine import analyze_attack_surface
from ui_components import page_header, section_header, data_table, chart


def attack_surface_dashboard():
    page_header("Attack Surface Center", subtitle="Analyze organizational attack surface exposure.", icon="⚔️")

    df = analyze_attack_surface()

    if df.empty:
        st.warning("No attack surface data available.")
        return

    section_header("Attack Surface Data", icon="⚔️")

    data_table(df)

    fig = px.bar(df, x="category", y="exposure_score", title="Attack Surface Exposure")

    chart(fig)
