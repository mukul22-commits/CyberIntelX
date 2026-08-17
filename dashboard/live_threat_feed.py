import streamlit as st
import sqlite3
import pandas as pd

from ui_components import section_header, data_table


def live_threat_feed():

    section_header("Live Threat Intelligence Feed", icon="🌍")

    try:

        conn = sqlite3.connect(
            "database/cybercrime.db"
        )

        df = pd.read_sql(
            """
            SELECT
                source,
                title,
                threat_score
            FROM intelligence_data
            ORDER BY rowid DESC
            LIMIT 10
            """,
            conn
        )

        conn.close()

        data_table(df)

    except Exception:

        st.warning(
            "No intelligence feed available."
        )
