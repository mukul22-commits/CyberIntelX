"""Complaint Analytics dashboard page."""
import os

import pandas as pd
import plotly.express as px
import streamlit as st

from ui_components import chart, data_table, footer, kpi_row, page_header, section_header


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def complaint_analytics():
    page_header(
        "Complaint Analytics Dashboard",
        "Cross-cutting analytics over the national complaint corpus",
        icon="📋",
    )

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    from dashboard.api_client import APIError, get_client

    client = get_client()
    try:
        complaints = client.list_complaints(limit=1000)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return

    df = pd.DataFrame(complaints) if complaints else pd.DataFrame()

    if df.empty:
        st.info("No complaints have been registered yet.")
        return

    total = len(df)
    status_counts = df["status"].value_counts() if "status" in df.columns else pd.Series()
    high_risk = int(status_counts.get("CASE_CREATED", 0))
    pending = int(status_counts.get("SUBMITTED", 0) + status_counts.get("UNDER_REVIEW", 0))

    kpi_row([
        {"label": "Total Complaints", "value": total, "tone": "info"},
        {"label": "Active Cases", "value": high_risk, "tone": "danger"},
        {"label": "Pending", "value": pending, "tone": "warn"},
        {"label": "Closed", "value": int(status_counts.get("CLOSED", 0)), "tone": "success"},
    ], cols=4)

    st.markdown("---")

    left, right = st.columns(2)

    with left:
        section_header("Complaint Categories", icon="🎯")
        if "category" in df.columns:
            category_df = df["category"].value_counts().reset_index()
            category_df.columns = ["Category", "Count"]
            chart(px.pie(category_df, names="Category", values="Count", hole=0.45))

    with right:
        section_header("Status Distribution", icon="📊")
        if "status" in df.columns:
            status_df = status_counts.reset_index()
            status_df.columns = ["Status", "Count"]
            chart(px.bar(status_df, x="Status", y="Count"))

    section_header("Recent Complaints", icon="📥")
    display_cols = [c for c in [
        "reference_number", "contact_name", "category", "status", "officer_assigned", "created_at",
    ] if c in df.columns]
    data_table(df[display_cols].head(100) if display_cols else df.head(100))

    footer()


def _render_legacy_mode():
    import sqlite3

    DB_PATH = "database/complaints.db"
    conn = sqlite3.connect(DB_PATH)
    try:
        complaints = pd.read_sql("SELECT * FROM complaints", conn)
    finally:
        conn.close()

    if complaints.empty:
        st.info("No complaints have been registered yet.")
        return

    total = len(complaints)
    high_risk = len(complaints[complaints["risk_score"] >= 70])
    avg_risk = round(complaints["risk_score"].mean(), 2)
    pending = int((complaints["status"] == "Pending").sum()) if "status" in complaints.columns else 0

    kpi_row([
        {"label": "Total Complaints", "value": total, "tone": "info"},
        {"label": "High Risk Complaints", "value": high_risk, "tone": "danger"},
        {"label": "Average Risk Score", "value": avg_risk, "tone": "purple"},
        {"label": "Pending Cases", "value": pending, "tone": "warn"},
    ], cols=4)

    st.markdown("---")

    if st.button("Export Complaints CSV", width="content"):
        try:
            from export_complaints import export_complaints
            csv_file = export_complaints()
            st.success(f"Exported: {csv_file}")
        except Exception as exc:
            st.error(f"Export failed: {exc}")

    left, right = st.columns(2)

    with left:
        section_header("Complaint Categories", icon="🎯")
        category_df = complaints["category"].value_counts().reset_index()
        category_df.columns = ["Category", "Count"]
        chart(px.pie(category_df, names="Category", values="Count", hole=0.45))

    with right:
        section_header("State Wise Complaints", icon="🌍")
        state_df = complaints["state"].value_counts().reset_index()
        state_df.columns = ["State", "Count"]
        chart(px.bar(state_df, x="State", y="Count"))

    section_header("Complaint Investigation Queue", icon="📥")
    cols = [c for c in ["id", "name", "category", "state", "risk_score", "created_at"] if c in complaints.columns]
    data_table(complaints[cols].sort_values("id", ascending=False).head(100))

    section_header("Evidence Repository", icon="🗂️")
    if {"id", "name", "evidence_file"}.issubset(complaints.columns):
        data_table(complaints[["id", "name", "evidence_file"]])
    else:
        st.info("Evidence fields not present in the database schema.")

    footer()
