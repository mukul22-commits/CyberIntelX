import streamlit as st

from processing.incident_intelligence import (
    build_incident_intelligence
)
from ui_components import page_header, kpi_row, data_table


def incident_intelligence_dashboard():

    page_header("Incident Intelligence Center", subtitle="Track and prioritize incident intelligence across sources.", icon="🧠")

    df = build_incident_intelligence()

    if df.empty:

        st.warning(
            "No incidents found."
        )

        return

    critical = len(
        df[
            df["priority"] == "Critical"
        ]
    )

    high = len(
        df[
            df["priority"] == "High"
        ]
    )

    medium = len(
        df[
            df["priority"] == "Medium"
        ]
    )

    low = len(
        df[
            df["priority"] == "Low"
        ]
    )

    kpi_row([
        {"label": "Critical", "value": critical, "tone": "danger"},
        {"label": "High", "value": high, "tone": "warn"},
        {"label": "Medium", "value": medium, "tone": "info"},
        {"label": "Low", "value": low, "tone": "success"},
    ])

    st.markdown("---")

    data_table(df)
