import streamlit as st

from processing.daily_brief_generator import generate_daily_brief
from ui_components import page_header


def daily_brief_dashboard():
    page_header("Daily Intelligence Brief", subtitle="Automated daily briefing for intelligence personnel.", icon="📋")

    report = generate_daily_brief()

    st.text_area("Report", report, height=500)
