import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px

from ui_components import page_header, section_header, data_table, chart


def heatmap_dashboard():

    page_header("Cyber Crime Heatmap", subtitle="Geographic distribution of reported cyber crimes.", icon="🗺️")

    conn = sqlite3.connect(
        "database/complaints.db"
    )

    complaints = pd.read_sql(
        "SELECT * FROM complaints",
        conn
    )

    conn.close()

    if len(complaints) == 0:

        st.warning(
            "No complaint data available"
        )

        return

    state_df = (
        complaints["state"]
        .value_counts()
        .reset_index()
    )

    state_df.columns = [
        "State",
        "Complaints"
    ]

    section_header("State Wise Complaint Distribution")

    fig = px.bar(
        state_df,
        x="State",
        y="Complaints",
        title="Cyber Crime Complaints by State"
    )

    chart(fig)

    section_header("Top Affected States")

    data_table(state_df)
