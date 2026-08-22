"""Cyber Fusion Command Center — command-level overview of all complaint cases."""
import os

import pandas as pd
import streamlit as st

from ui_components import page_header, section_header, kpi_row, data_table


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def cyber_fusion_v2():
    page_header("Cyber Fusion Command Center", subtitle="Command-level overview of all complaint cases.", icon="🛰")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    from dashboard.api_client import APIError, get_client

    client = get_client()
    try:
        complaints = client.list_complaints(limit=500)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return

    df = pd.DataFrame(complaints) if complaints else pd.DataFrame()

    if df.empty:
        st.info("No complaints registered yet.")
        return

    total_cases = len(df)
    status_counts = df["status"].value_counts() if "status" in df.columns else pd.Series()
    active_cases = int(status_counts.get("SUBMITTED", 0) + status_counts.get("UNDER_REVIEW", 0) + status_counts.get("VERIFIED", 0))
    high_risk = int(status_counts.get("CASE_CREATED", 0))
    resolved = int(status_counts.get("CLOSED", 0))

    kpi_row([
        {"label": "Total Cases", "value": total_cases, "tone": "info"},
        {"label": "Active Cases", "value": active_cases, "tone": "info"},
        {"label": "Case Created", "value": high_risk, "tone": "danger"},
        {"label": "Closed", "value": resolved, "tone": "success"},
    ], cols=4)

    st.markdown("---")

    section_header("Live Incident Board", icon="🚨")
    display_cols = [c for c in [
        "reference_number", "category", "status", "officer_assigned",
    ] if c in df.columns]
    data_table(df[display_cols] if display_cols else df)


def _render_legacy_mode():
    import sqlite3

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
