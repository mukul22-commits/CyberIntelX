import streamlit as st

from processing.ai_report_generator import generate_report
from ui_components import page_header


def ai_report_dashboard():
    page_header("AI Intelligence Report", subtitle="Generate automated AI intelligence reports.", icon="📄")

    if st.button("Generate Report"):
        report = generate_report()

        st.code(report)
