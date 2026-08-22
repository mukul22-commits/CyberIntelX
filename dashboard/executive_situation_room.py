"""Executive Situation Room — live operational picture of complaint cases."""
import os

import pandas as pd
import plotly.express as px
import streamlit as st

from ui_components import page_header, section_header, kpi_row, chart, data_table


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def executive_situation_room():
    page_header("Executive Situation Room", subtitle="Live operational picture of complaint cases.", icon="🌐")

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
    resolved = int(status_counts.get("CLOSED", 0))
    pending = int(status_counts.get("SUBMITTED", 0) + status_counts.get("UNDER_REVIEW", 0))
    active = total_cases - resolved - pending

    kpi_row([
        {"label": "Total Cases", "value": total_cases, "tone": "info"},
        {"label": "Active", "value": active, "tone": "danger"},
        {"label": "Resolved", "value": resolved, "tone": "success"},
        {"label": "Pending", "value": pending, "tone": "warn"},
    ], cols=4)

    st.markdown("---")

    left, right = st.columns(2)

    with left:
        section_header("Cases by Category", icon="📂")
        if "category" in df.columns:
            category_df = df["category"].value_counts().reset_index()
            category_df.columns = ["Category", "Count"]
            chart(px.pie(category_df, names="Category", values="Count"))

    with right:
        section_header("Status Distribution", icon="📊")
        if "status" in df.columns:
            status_df = status_counts.reset_index()
            status_df.columns = ["Status", "Count"]
            chart(px.bar(status_df, x="Status", y="Count"))

    st.markdown("---")

    section_header("Latest Cases", icon="🕐")
    display_cols = [c for c in [
        "reference_number", "contact_name", "category", "status", "officer_assigned",
    ] if c in df.columns]
    data_table(df[display_cols].tail(20) if display_cols else df.tail(20))


def _render_legacy_mode():
    import sqlite3

    conn = sqlite3.connect("database/complaints.db")
    df = pd.read_sql("SELECT * FROM complaints", conn)
    conn.close()

    total_cases = len(df)
    high_risk = len(df[df["risk_score"] >= 70])
    resolved = len(df[df["status"] == "Resolved"])
    pending = len(df[df["status"] == "Pending"])
    avg_risk = round(df["risk_score"].mean(), 2) if len(df) else 0

    kpi_row([
        {"label": "Total Cases", "value": total_cases, "tone": "info"},
        {"label": "High Risk", "value": high_risk, "tone": "danger"},
        {"label": "Resolved", "value": resolved, "tone": "success"},
        {"label": "Pending", "value": pending, "tone": "warn"},
        {"label": "Avg Risk", "value": avg_risk, "tone": "purple"},
    ], cols=5)

    st.markdown("---")

    left, right = st.columns(2)

    with left:
        section_header("Cases by Category", icon="📂")
        category_df = df["category"].value_counts().reset_index()
        category_df.columns = ["Category", "Count"]
        chart(px.pie(category_df, names="Category", values="Count"))

    with right:
        section_header("Cases by State", icon="🗺️")
        state_df = df["state"].value_counts().reset_index()
        state_df.columns = ["State", "Count"]
        chart(px.bar(state_df, x="State", y="Count"))

    st.markdown("---")

    section_header("Latest Cases", icon="🕐")
    data_table(df.sort_values("id", ascending=False).head(20))
