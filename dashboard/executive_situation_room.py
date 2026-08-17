import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px

from ui_components import page_header, section_header, kpi_row, chart, data_table


def executive_situation_room():
    page_header("Executive Situation Room", subtitle="Live operational picture of complaint cases.", icon="🌐")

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

        fig = px.pie(category_df, names="Category", values="Count")

        chart(fig)

    with right:
        section_header("Cases by State", icon="🗺️")

        state_df = df["state"].value_counts().reset_index()

        state_df.columns = ["State", "Count"]

        fig = px.bar(state_df, x="State", y="Count")

        chart(fig)

    st.markdown("---")

    section_header("Latest Cases", icon="🕐")

    data_table(df.sort_values("id", ascending=False).head(20))
