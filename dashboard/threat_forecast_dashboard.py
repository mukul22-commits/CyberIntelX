import streamlit as st
import plotly.express as px

from processing.threat_forecast_engine import forecast_threats
from ui_components import page_header, data_table, chart

def threat_forecast_dashboard():
    page_header("Threat Forecast Center", icon="🔮")

    df = forecast_threats()

    if df.empty:
        st.warning("No threat data available.")
        return

    data_table(df)

    fig = px.bar(df, x="source", y="forecast_next_week", title="Forecasted Threat Volume")

    chart(fig)
