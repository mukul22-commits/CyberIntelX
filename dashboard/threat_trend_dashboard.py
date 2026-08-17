import streamlit as st
import plotly.express as px

from processing.threat_trend_engine import build_trend
from ui_components import page_header, kpi_row, data_table, chart

def threat_trend_dashboard():
    page_header("Threat Trend Center", icon="📈")

    df = build_trend()

    if df.empty:
        st.warning("No threat intelligence data found.")
        return

    kpi_row([{"label": "Total Sources", "value": len(df)}], cols=1)

    data_table(df)

    fig = px.bar(df, x="source", y="count", title="Threat Feed Distribution")

    chart(fig)
