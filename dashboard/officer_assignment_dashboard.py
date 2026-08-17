import streamlit as st
import pandas as pd
import sqlite3

from ui_components import page_header, data_table


def officer_assignment_dashboard():

    page_header("Officer Assignment Center", subtitle="Review and assign cases to investigating officers.", icon="👮")

    conn = sqlite3.connect(
        "database/complaints.db"
    )

    complaints = pd.read_sql(
        """
        SELECT
            id,
            name,
            category,
            risk_score,
            officer_name
        FROM complaints
        ORDER BY risk_score DESC
        """,
        conn
    )

    data_table(complaints)

    conn.close()
