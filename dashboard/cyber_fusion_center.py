import streamlit as st
import sqlite3
import pandas as pd

from processing.national_threat_score import calculate_national_threat
from processing.alert_engine import generate_alerts
from ui_components import page_header, section_header, kpi_row, data_table


def cyber_fusion_center():
    page_header("Cyber Fusion Center", subtitle="Unified view of threat intelligence, alerts, and complaints.", icon="🛡")

    threat = calculate_national_threat()

    kpi_row([
        {"label": "National Threat Score", "value": threat["score"], "tone": "danger"},
        {"label": "Threat Level", "value": threat["level"], "tone": "warn"},
    ], cols=2)

    st.markdown("---")

    section_header("Active Alerts", icon="🚨")

    alerts = generate_alerts()

    if not alerts.empty:
        data_table(alerts.head(10))
    else:
        st.success("No active alerts")

    st.markdown("---")

    section_header("Latest Threat Intelligence", icon="🌍")

    conn = sqlite3.connect("database/cybercrime.db")

    intel = pd.read_sql(
        """
        SELECT source,title
        FROM intelligence_data
        ORDER BY rowid DESC
        LIMIT 10
        """,
        conn
    )

    conn.close()

    data_table(intel)

    st.markdown("---")

    section_header("Recent Complaints", icon="📂")

    conn = sqlite3.connect("database/complaints.db")

    complaints = pd.read_sql(
        """
        SELECT id,
               category,
               risk_score,
               status
        FROM complaints
        ORDER BY id DESC
        LIMIT 10
        """,
        conn
    )

    conn.close()

    data_table(complaints)
