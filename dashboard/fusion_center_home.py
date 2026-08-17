"""Cyber Crime Fusion Center — national command home page."""
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

from executive_brief import executive_brief
from incident_board import incident_board
from live_threat_feed import live_threat_feed
from navigation_hub import navigation_hub
from threat_matrix import threat_matrix
from threat_ticker import threat_ticker
from ui_components import (
    chart,
    data_table,
    empty_state,
    footer,
    kpi_row,
    page_header,
    section_header,
    status_banner,
)

DB_PATH = "database/complaints.db"


def _load_complaints():
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql("SELECT * FROM complaints", conn)
    finally:
        conn.close()


def _risk_columns(df):
    return [c for c in [
        "id", "name", "category", "state", "risk_score", "status", "officer_name"
    ] if c in df.columns]


def fusion_center_home():
    """Render the Fusion Center home dashboard."""
    page_header(
        "Cyber Crime Fusion Center",
        "National Cyber Intelligence & Investigation Command Center",
        icon="🛡️",
    )

    threat_ticker()
    st.markdown("---")
    navigation_hub()
    st.markdown("---")

    complaints = _load_complaints()
    if complaints.empty:
        empty_state("No complaint data available yet.", icon="📭")
        footer()
        return

    total_cases = len(complaints)
    critical_cases = int((complaints["risk_score"] >= 80).sum())
    high_risk_cases = int((complaints["risk_score"] >= 60).sum())
    pending_cases = int((complaints["status"] == "Pending").sum()) if "status" in complaints.columns else 0
    resolved_cases = int((complaints["status"] == "Resolved").sum()) if "status" in complaints.columns else 0
    active_incidents = total_cases - resolved_cases

    section_header("National Threat Level", icon="🚨")
    if critical_cases >= 20:
        status_banner("critical", "Multiple critical cases active across jurisdictions")
    elif critical_cases >= 10:
        status_banner("high", "Elevated critical case load — increase monitoring")
    elif critical_cases >= 5:
        status_banner("elevated", "Rising critical case count under observation")
    else:
        status_banner("normal", "National threat posture is normal")

    st.markdown("---")

    kpi_row(
        [
            {"label": "Total Cases", "value": total_cases, "tone": "info"},
            {"label": "Critical", "value": critical_cases, "tone": "danger"},
            {"label": "High Risk", "value": high_risk_cases, "tone": "warn"},
            {"label": "Pending", "value": pending_cases, "tone": "purple"},
            {"label": "Resolved", "value": resolved_cases, "tone": "success"},
            {"label": "Active", "value": active_incidents, "tone": "info"},
        ],
        cols=6,
    )

    st.markdown("---")

    if "status" in complaints.columns:
        section_header("Case Status Distribution", icon="📈")
        status_df = complaints["status"].value_counts().reset_index()
        status_df.columns = ["Status", "Cases"]
        chart(px.pie(status_df, names="Status", values="Cases", hole=0.45))

    left, right = st.columns([2, 1])
    with left:
        section_header("Highest Risk Cases", icon="🔥")
        high_risk = complaints.sort_values("risk_score", ascending=False)
        data_table(high_risk[_risk_columns(complaints)].head(10))
    with right:
        threat_matrix()

    st.markdown("---")

    left, right = st.columns([1, 1])
    with left:
        section_header("Quick Statistics", icon="📊")
        st.info(
            f"Total Cases: {total_cases}\n"
            f"Critical Cases: {critical_cases}\n"
            f"High Risk Cases: {high_risk_cases}\n"
            f"Pending Cases: {pending_cases}\n"
            f"Resolved Cases: {resolved_cases}\n"
            f"Active Incidents: {active_incidents}"
        )
    with right:
        if "category" in complaints.columns:
            section_header("Top Crime Categories", icon="🎯")
            category_df = complaints["category"].value_counts().reset_index()
            category_df.columns = ["Category", "Cases"]
            chart(px.pie(category_df.head(5), names="Category", values="Cases", hole=0.45))

    st.markdown("---")

    if "state" in complaints.columns:
        section_header("Top Affected States", icon="🌍")
        state_df = complaints["state"].value_counts().reset_index()
        state_df.columns = ["State", "Cases"]
        chart(px.bar(state_df.head(10), x="State", y="Cases"))

    st.markdown("---")

    section_header("Critical Cases Command Board", icon="🚨")
    critical_df = complaints[complaints["risk_score"] >= 80]
    if critical_df.empty:
        empty_state("No critical cases at this time", icon="✅")
    else:
        data_table(critical_df[_risk_columns(complaints)].head(20))

    st.markdown("---")

    section_header("Recent Incident Queue", icon="📂")
    recent_columns = [c for c in ["id", "name", "category", "state", "risk_score", "status"] if c in complaints.columns]
    data_table(complaints.sort_values("id", ascending=False)[recent_columns].head(15))

    st.markdown("---")

    section_header("Executive Intelligence Summary", icon="🧠")
    st.info(
        f"Total Cases: {total_cases}\n"
        f"Critical Cases: {critical_cases}\n"
        f"High Risk Cases: {high_risk_cases}\n"
        f"Pending Cases: {pending_cases}\n"
        f"Resolved Cases: {resolved_cases}\n"
        f"Active Incidents: {active_incidents}"
    )

    st.markdown("---")

    live_threat_feed()

    st.markdown("---")

    left, right = st.columns([2, 1])
    with left:
        incident_board()
    with right:
        executive_brief()

    footer()
