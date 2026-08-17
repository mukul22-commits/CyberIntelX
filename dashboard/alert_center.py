import streamlit as st
import pandas as pd
import sqlite3

from ui_components import page_header, section_header, kpi_row, data_table


def alert_center():
    page_header("Alert Center", subtitle="Monitor critical and high-risk cases.", icon="🚨")

    conn = sqlite3.connect("database/complaints.db")

    complaints = pd.read_sql("SELECT * FROM complaints", conn)

    conn.close()

    critical = complaints[complaints["priority"] == "Critical"]

    high_risk = complaints[complaints["risk_score"] >= 80]

    kpi_row([
        {"label": "Critical Cases", "value": len(critical), "tone": "danger"},
        {"label": "High Risk Cases", "value": len(high_risk), "tone": "warn"},
    ], cols=2)

    st.markdown("---")

    section_header("Critical Alerts", icon="🚨")

    if len(critical) == 0:
        st.success("No critical alerts")
    else:
        data_table(critical[["id", "name", "category", "risk_score", "priority", "status"]])
