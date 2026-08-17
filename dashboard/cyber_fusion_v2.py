import streamlit as st
import sqlite3
import pandas as pd

from ui_components import page_header, section_header, kpi_row, data_table


def cyber_fusion_v2():
    page_header("Cyber Fusion Command Center", subtitle="Command-level overview of all complaint cases.", icon="🛰")

    conn = sqlite3.connect("database/complaints.db")

    complaints = pd.read_sql("SELECT * FROM complaints", conn)

    conn.close()

    total_cases = len(complaints)

    active_cases = len(complaints[complaints["status"] != "Closed"])

    high_risk = len(complaints[complaints["risk_score"] >= 70])

    resolved = len(complaints[complaints["status"] == "Resolved"])

    kpi_row([
        {"label": "Total Cases", "value": total_cases, "tone": "info"},
        {"label": "Active Cases", "value": active_cases, "tone": "info"},
        {"label": "High Risk", "value": high_risk, "tone": "danger"},
        {"label": "Resolved", "value": resolved, "tone": "success"},
    ], cols=4)

    st.markdown("---")

    section_header("Live Incident Board", icon="🚨")

    data_table(complaints[["id", "category", "risk_score", "status", "officer_name"]])
