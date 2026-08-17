import streamlit as st

from processing.ioc_reputation import (
    evaluate_ioc
)
from ui_components import page_header, kpi_row


def ioc_reputation_dashboard():

    page_header("IOC Reputation Center", subtitle="Evaluate the reputation and risk of indicators of compromise.", icon="🛡")

    ioc = st.text_input(
        "Enter IOC"
    )

    if st.button(
        "Analyze IOC"
    ):

        result = evaluate_ioc(ioc)

        kpi_row([
            {"label": "Risk Score", "value": result["score"], "tone": "warn"},
            {"label": "Risk Level", "value": result["risk"], "tone": "danger"},
        ])

        st.write(
            result["reasons"]
        )
