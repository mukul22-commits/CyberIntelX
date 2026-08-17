import streamlit as st
import pandas as pd
import sqlite3

from ui_components import page_header, section_header, data_table

def threat_heatmap():
    page_header("Threat Heat Map", icon="🌎")

    conn = sqlite3.connect("database/complaints.db")

    df = pd.read_sql(
        """
        SELECT
            state,
            COUNT(*) as cases
        FROM complaints
        GROUP BY state
        ORDER BY cases DESC
        """,
        conn
    )

    conn.close()

    if len(df) == 0:
        st.warning("No Data Found")
        return

    section_header("State-wise Complaints")

    data_table(df)

    st.bar_chart(df.set_index("state"))
