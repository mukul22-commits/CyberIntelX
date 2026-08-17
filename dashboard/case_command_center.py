import streamlit as st
import sqlite3
import pandas as pd

from ui_components import page_header, section_header, kpi_row, data_table


def case_command_center():
    page_header("Case Command Center", subtitle="Operational overview of all complaint cases.", icon="🎯")

    conn = sqlite3.connect("database/complaints.db")

    df = pd.read_sql("SELECT * FROM complaints", conn)

    conn.close()

    total_cases = len(df)

    critical_cases = len(df[df["risk_score"] >= 80])

    pending_cases = len(df[df["status"] == "Pending"])

    resolved_cases = len(df[df["status"] == "Resolved"])

    kpi_row([
        {"label": "Total Cases", "value": total_cases, "tone": "info"},
        {"label": "Critical Cases", "value": critical_cases, "tone": "danger"},
        {"label": "Pending", "value": pending_cases, "tone": "warn"},
        {"label": "Resolved", "value": resolved_cases, "tone": "success"},
    ], cols=4)

    st.markdown("---")

    section_header("Highest Risk Cases", icon="🎯")

    high_risk = df.sort_values(by="risk_score", ascending=False)

    data_table(high_risk.head(20))
