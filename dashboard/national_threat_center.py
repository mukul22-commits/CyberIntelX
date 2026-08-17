import streamlit as st

from processing.national_threat_score import (
    calculate_national_threat
)
from ui_components import page_header, kpi_row


def national_threat_center():

    page_header("National Cyber Threat Center", subtitle="Monitor the national cyber threat landscape in real time.", icon="🛡")

    threat = calculate_national_threat()

    kpi_row([
        {"label": "National Threat Score", "value": threat["score"], "tone": "danger"},
    ], cols=1)

    kpi_row([
        {"label": "Active Alerts", "value": threat["alerts"], "tone": "warn"},
        {"label": "Critical CVEs", "value": threat["cves"], "tone": "danger"},
        {"label": "Threat Sources", "value": threat["sources"], "tone": "info"},
    ], cols=3)

    kpi_row([
        {"label": "Threat Level", "value": threat["level"], "tone": "warn"},
    ], cols=1)

    if threat["level"] == "CRITICAL":

        st.error(
            "🔴 National Threat Level: CRITICAL"
        )

    elif threat["level"] == "HIGH":

        st.warning(
            "🟠 National Threat Level: HIGH"
        )

    elif threat["level"] == "ELEVATED":

        st.info(
            "🟡 National Threat Level: ELEVATED"
        )

    else:

        st.success(
            "🟢 National Threat Level: GUARDED"
        )
