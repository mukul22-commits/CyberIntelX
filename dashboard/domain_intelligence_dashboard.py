import streamlit as st

from processing.domain_intelligence import analyze_domain
from ui_components import page_header, section_header, data_table


def domain_intelligence_dashboard():
    page_header("Domain Intelligence Center", subtitle="Analyze domains for malicious indicators.", icon="🌐")

    domain = st.text_input("Enter Domain")

    if st.button("Analyze Domain"):
        results = analyze_domain(domain)

        section_header("Analysis Results", icon="🌐")

        data_table(results)
