import streamlit as st

from processing.email_intelligence import analyze_email
from ui_components import page_header, section_header, data_table


def email_intelligence_dashboard():
    page_header("Email Intelligence Center", subtitle="Analyze email addresses for threat indicators.", icon="📧")

    email = st.text_input("Enter Email Address")

    if st.button("Analyze Email"):
        results = analyze_email(email)

        section_header("Analysis Results", icon="📧")

        data_table(results)
