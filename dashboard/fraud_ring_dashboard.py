import streamlit as st

from processing.fraud_ring_detector import (
    detect_fraud_rings
)
from ui_components import page_header, kpi_row, data_table


def fraud_ring_dashboard():

    page_header("Fraud Ring Intelligence", subtitle="Detect and review suspected fraud rings.", icon="🚨")

    rings = detect_fraud_rings()

    if rings.empty:

        st.success(
            "No fraud rings detected."
        )

        return

    kpi_row([
        {"label": "Detected Fraud Rings", "value": len(rings), "tone": "danger"},
    ])

    data_table(rings)
