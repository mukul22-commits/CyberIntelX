import streamlit as st
import pandas as pd
import sqlite3

from ui_components import page_header, section_header, data_table


def chain_of_custody_dashboard():
    page_header("Chain Of Custody", subtitle="Secure custody trail for digital evidence.", icon="🔒")

    conn = sqlite3.connect("database/chain_of_custody.db")

    try:
        df = pd.read_sql(
            """
            SELECT
                case_id,
                action,
                officer,
                timestamp
            FROM custody_log
            ORDER BY id DESC
            """,
            conn
        )

        if len(df) == 0:
            st.warning("No custody records found")
        else:
            section_header("Custody Log", icon="🔒")

            data_table(df)

    except Exception as e:
        st.error(str(e))

    conn.close()
