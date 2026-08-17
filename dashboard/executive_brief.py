import streamlit as st
import sqlite3
import pandas as pd

from ui_components import page_header, kpi_row


def executive_brief():
    page_header("Executive Intelligence Brief", subtitle="High-level summary of cyber crime activity.", icon="🧠")

    conn = sqlite3.connect("database/complaints.db")

    df = pd.read_sql("SELECT * FROM complaints", conn)

    conn.close()

    total = len(df)

    critical = len(df[df["risk_score"] >= 80])

    pending = len(df[df["status"] == "Pending"])

    resolved = len(df[df["status"] == "Resolved"])

    kpi_row([
        {"label": "Total Cases", "value": total, "tone": "info"},
        {"label": "Critical Cases", "value": critical, "tone": "danger"},
        {"label": "Pending Cases", "value": pending, "tone": "warn"},
        {"label": "Resolved Cases", "value": resolved, "tone": "success"},
    ], cols=4)

    st.info(
        f"""
Total Cases: {total}

Critical Cases: {critical}

Pending Cases: {pending}

Resolved Cases: {resolved}

National Cyber Threat Status:
{'CRITICAL' if critical > 10 else 'ELEVATED'}
"""
    )
