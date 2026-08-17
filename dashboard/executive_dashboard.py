import streamlit as st

from processing.executive_metrics import executive_summary
from processing.fraud_ring_detector import detect_fraud_rings
from processing.campaign_detector import detect_campaigns
from ui_components import page_header, section_header, kpi_row, data_table


def executive_dashboard():
    page_header("Executive Intelligence Dashboard", subtitle="Strategic overview of threats, fraud, and campaigns.", icon="📊")

    summary = executive_summary()

    fraud_rings = detect_fraud_rings()

    campaigns = detect_campaigns()

    kpi_row([
        {"label": "Articles", "value": summary["articles"], "tone": "info"},
        {"label": "Critical Threats", "value": summary["critical"], "tone": "danger"},
        {"label": "Fraud Rings", "value": len(fraud_rings), "tone": "warn"},
        {"label": "Avg Threat Score", "value": summary["avg_score"], "tone": "purple"},
    ], cols=4)

    st.markdown("---")

    section_header("Detected Fraud Rings", icon="🕸️")

    data_table(fraud_rings)

    section_header("Detected Campaigns", icon="🌐")

    data_table(campaigns)
