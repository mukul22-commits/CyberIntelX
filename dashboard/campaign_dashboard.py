import streamlit as st

from processing.campaign_detector import detect_campaigns
from ui_components import page_header, section_header, data_table


def campaign_dashboard():
    page_header("Campaign Intelligence", subtitle="Detected cyber crime campaign clusters.", icon="🌐")

    campaigns = detect_campaigns()

    if campaigns.empty:
        st.warning("No campaign data.")
        return

    section_header("Campaigns", icon="🌐")

    data_table(campaigns)
