"""Complaint Analytics dashboard page."""
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

from ui_components import chart, data_table, footer, kpi_row, page_header, section_header

DB_PATH = "database/complaints.db"


def _load_complaints():
    """Load all complaints from the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql("SELECT * FROM complaints", conn)
    finally:
        conn.close()


def complaint_analytics():
    """Render the Complaint Analytics dashboard."""
    page_header(
        "Complaint Analytics Dashboard",
        "Cross-cutting analytics over the national complaint corpus",
        icon="📋",
    )

    try:
        complaints = _load_complaints()
    except Exception as exc:
        st.error(f"Could not load complaints database: {exc}")
        return

    if complaints.empty:
        st.info("No complaints have been registered yet.")
        return

    total = len(complaints)
    high_risk = len(complaints[complaints["risk_score"] >= 70])
    avg_risk = round(complaints["risk_score"].mean(), 2)
    pending = int((complaints["status"] == "Pending").sum()) if "status" in complaints.columns else 0

    kpi_row(
        [
            {"label": "Total Complaints", "value": total, "tone": "info"},
            {"label": "High Risk Complaints", "value": high_risk, "tone": "danger"},
            {"label": "Average Risk Score", "value": avg_risk, "tone": "purple"},
            {"label": "Pending Cases", "value": pending, "tone": "warn"},
        ],
        cols=4,
    )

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


if __name__ == "__main__":
    complaint_analytics()
