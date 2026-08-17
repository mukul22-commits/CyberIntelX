import streamlit as st
import pandas as pd
import sqlite3

from ui_components import page_header, data_table

def timeline_dashboard():
    page_header("Investigation Timeline", icon="📅")

    conn = sqlite3.connect("database/complaints.db")

    complaints = pd.read_sql(
        """
        SELECT
        id,
        name,
        created_at,
        status
        FROM complaints
        """,
        conn
    )

    conn.close()

    data_table(complaints)
