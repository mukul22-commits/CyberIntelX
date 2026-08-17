import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px

from ui_components import page_header, kpi_row, chart


def officer_analytics():

    page_header("Officer Analytics", subtitle="Analyze officer workload, priorities, and case status distribution.", icon="👮")

    conn = sqlite3.connect(
        "database/complaints.db"
    )

    complaints = pd.read_sql(
        "SELECT * FROM complaints",
        conn
    )

    conn.close()

    assigned = complaints[
        complaints["officer_name"].notna()
    ]

    total_officers = (
        assigned["officer_name"]
        .nunique()
    )

    total_cases = len(
        assigned
    )

    critical_cases = len(
        complaints[
            complaints["priority"] == "Critical"
        ]
    )

    resolved_cases = len(
        complaints[
            complaints["status"] == "Resolved"
        ]
    )

    kpi_row([
        {"label": "Officers", "value": total_officers, "tone": "info"},
        {"label": "Assigned Cases", "value": total_cases, "tone": "info"},
        {"label": "Critical Cases", "value": critical_cases, "tone": "danger"},
        {"label": "Resolved Cases", "value": resolved_cases, "tone": "success"},
    ])

    st.markdown("---")

    workload = (
        assigned["officer_name"]
        .value_counts()
        .reset_index()
    )

    workload.columns = [
        "Officer",
        "Cases"
    ]

    if len(workload) > 0:

        fig = px.bar(
            workload,
            x="Officer",
            y="Cases",
            title="Officer Workload"
        )

        chart(fig)

    priority_df = (
        complaints["priority"]
        .value_counts()
        .reset_index()
    )

    priority_df.columns = [
        "Priority",
        "Count"
    ]

    fig = px.pie(
        priority_df,
        names="Priority",
        values="Count",
        title="Priority Distribution"
    )

    chart(fig)

    status_df = (
        complaints["status"]
        .value_counts()
        .reset_index()
    )

    status_df.columns = [
        "Status",
        "Count"
    ]

    fig = px.bar(
        status_df,
        x="Status",
        y="Count",
        title="Case Status Distribution"
    )

    chart(fig)
