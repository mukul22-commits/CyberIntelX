import streamlit as st
import sqlite3
import pandas as pd

from ui_components import page_header, section_header, data_table


def case_timeline_dashboard():
    page_header("Case Timeline", subtitle="View the audit timeline for a complaint case.", icon="📜")

    case_id = st.number_input("Complaint ID", min_value=1)

    if st.button("Load Timeline"):
        conn = sqlite3.connect("database/timeline.db")

        df = pd.read_sql(
            """
            SELECT
                action,
                username,
                timestamp
            FROM timeline
            WHERE complaint_id=?
            ORDER BY id
            """,
            conn,
            params=(case_id,)
        )

        conn.close()

        if len(df) == 0:
            st.warning("No timeline found")
        else:
            section_header("Timeline Events", icon="📜")

            data_table(df)
