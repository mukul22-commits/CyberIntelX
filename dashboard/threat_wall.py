import streamlit as st
import sqlite3
import pandas as pd

from ui_components import page_header, kpi_row, data_table

def threat_wall():
    page_header("National Threat Wall", icon="🚨")

    conn = sqlite3.connect("database/cybercrime.db")

    df = pd.read_sql(
        """
        SELECT
            source,
            title,
            threat_score,
            sentiment
        FROM intelligence_data
        ORDER BY threat_score DESC
        LIMIT 50
        """,
        conn
    )

    conn.close()

    critical = len(df[df["threat_score"] >= 80])

    high = len(df[(df["threat_score"] >= 50) & (df["threat_score"] < 80)])

    medium = len(df[(df["threat_score"] >= 20) & (df["threat_score"] < 50)])

    kpi_row([
        {"label": "Critical Threats", "value": critical, "tone": "danger"},
        {"label": "High Threats", "value": high, "tone": "warn"},
        {"label": "Medium Threats", "value": medium, "tone": "info"},
    ], cols=3)

    st.markdown("---")

    data_table(df)
