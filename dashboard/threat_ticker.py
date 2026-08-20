import html

import streamlit as st
import sqlite3
import pandas as pd


def threat_ticker():

    conn = sqlite3.connect(
        "database/cybercrime.db"
    )

    try:

        df = pd.read_sql(
            """
            SELECT title
            FROM intelligence_data
            ORDER BY rowid DESC
            LIMIT 10
            """,
            conn
        )

        safe_titles = [html.escape(str(t)) for t in df["title"].tolist()]
        text = " | ".join(safe_titles)

        st.markdown(
            f"""
<marquee>
🚨 {text}
</marquee>
""",
            unsafe_allow_html=True
        )

    except Exception:
        pass

    conn.close()