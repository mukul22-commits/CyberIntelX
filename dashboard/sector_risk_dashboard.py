import streamlit as st
import plotly.express as px

from processing.sector_risk_engine import calculate_sector_risk
from ui_components import page_header, data_table, chart

def sector_risk_dashboard():
    page_header("Sector Risk Center", icon="🏦")

    df = calculate_sector_risk()

    if df.empty:
        st.warning("No complaint data available.")
        return

    data_table(df)

    fig = px.bar(df, x="sector", y="average_risk", title="Sector Risk Analysis")

    chart(fig)
