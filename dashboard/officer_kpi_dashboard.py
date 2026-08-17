import streamlit as st
import pandas as pd
import sqlite3

from ui_components import page_header, kpi_row


def officer_kpi_dashboard():

    page_header("Officer KPI Dashboard", subtitle="Track officer performance metrics and case outcomes.", icon="📊")

    conn = sqlite3.connect(
        "database/complaints.db"
    )

    df = pd.read_sql(
        """
        SELECT *
        FROM complaints
        """,
        conn
    )

    conn.close()

    total = len(df)

    resolved = len(
        df[
            df["status"] == "Resolved"
        ]
    )

    closed = len(
        df[
            df["status"] == "Closed"
        ]
    )

    active = total - resolved - closed

    kpi_row([
        {"label": "Total Cases", "value": total, "tone": "info"},
        {"label": "Active Cases", "value": active, "tone": "warn"},
        {"label": "Resolved", "value": resolved, "tone": "success"},
        {"label": "Closed", "value": closed, "tone": "info"},
    ])
