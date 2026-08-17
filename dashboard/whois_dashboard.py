import streamlit as st
import pandas as pd

from processing.whois_lookup import get_domain_info
from ui_components import page_header, section_header, kpi_row, data_table

def whois_dashboard():
    page_header("WHOIS Intelligence Center", icon="🌐")

    domain = st.text_input("Enter Domain", "google.com")

    if st.button("Analyze Domain"):
        result = get_domain_info(domain)

        domain_age = result.get("domain_age_days", 0)
        risk_score = result.get("risk_score", 0)
        risk_level = result.get("risk_level", "Unknown")
        category = result.get("category", "Unknown")

        kpi_row([
            {"label": "Domain Age", "value": domain_age, "suffix": " days"},
            {"label": "Risk Score", "value": risk_score, "tone": "danger"},
            {"label": "Risk Level", "value": risk_level, "tone": "warn"},
            {"label": "Category", "value": category},
        ], cols=4)

        st.markdown("---")

        section_header("Intelligence Summary", icon="📋")

        st.info(
            f"""
Domain: {result.get('domain')}

Registrar: {result.get('registrar')}

Created: {result.get('creation_date')}

Expiry: {result.get('expiry_date')}

Age: {domain_age} Days
"""
        )

        st.markdown("---")

        section_header("Intelligence Assessment", icon="🧠")

        if risk_score >= 90:
            st.error("Critical Risk Domain")
        elif risk_score >= 80:
            st.warning("High Risk Domain")
        elif risk_score >= 60:
            st.warning("Medium Risk Domain")
        else:
            st.success("Low Risk Domain")

        st.markdown("---")

        section_header("Technical Details", icon="🔍")

        data_table(pd.DataFrame([result]))
