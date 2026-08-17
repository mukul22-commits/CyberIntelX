import streamlit as st

from processing.investigation_confidence import (
    calculate_confidence
)
from ui_components import page_header, data_table


def investigation_confidence_dashboard():

    page_header("Investigation Confidence Engine", subtitle="Assess the confidence level of an active investigation.", icon="🎯")

    risk_score = st.slider(
        "Risk Score",
        0,
        100,
        50
    )

    fraud_ring = st.checkbox(
        "Fraud Ring Match"
    )

    campaign = st.checkbox(
        "Campaign Match"
    )

    verification_matches = st.slider(
        "Verification Matches",
        0,
        5,
        0
    )

    if st.button(
        "Calculate Confidence"
    ):

        result = calculate_confidence(
            risk_score,
            fraud_ring,
            campaign,
            verification_matches
        )

        data_table(result)
