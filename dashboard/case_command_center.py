"""Case Command Center — operational overview of all complaint cases."""
import os

import pandas as pd
import streamlit as st

from ui_components import page_header, section_header, kpi_row, data_table


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def case_command_center():
    page_header("Case Command Center", subtitle="Operational overview of all complaint cases.", icon="🎯")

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
    critical_cases = len(df[df.get("status", pd.Series()) == "CASE_CREATED"]) if "status" in df.columns else 0
    pending_cases = len(df[df.get("status", pd.Series()).isin(["SUBMITTED", "UNDER_REVIEW"])]) if "status" in df.columns else 0
    resolved_cases = len(df[df.get("status", pd.Series()) == "CLOSED"]) if "status" in df.columns else 0

    kpi_row([
        {"label": "Total Cases", "value": total_cases, "tone": "info"},
        {"label": "Active Cases", "value": critical_cases, "tone": "danger"},
        {"label": "Pending", "value": pending_cases, "tone": "warn"},
        {"label": "Resolved", "value": resolved_cases, "tone": "success"},
    ], cols=4)

    st.markdown("---")

    section_header("All Cases", icon="🎯")
    display_cols = [c for c in [
        "reference_number", "contact_name", "category", "status", "officer_assigned",
    ] if c in df.columns]
    data_table(df[display_cols] if display_cols else df)


def _render_legacy_mode():
    import sqlite3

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
