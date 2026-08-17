import streamlit as st
import sqlite3
import pandas as pd

from ui_components import section_header, data_table


def incident_board():

    conn = sqlite3.connect(
        "database/complaints.db"
    )

    df = pd.read_sql(
        """
        SELECT *
        FROM complaints
        ORDER BY risk_score DESC
        LIMIT 15
        """,
        conn
    )

    conn.close()

    section_header("Active Incident Board", icon="🚨")

    data_table(df)
