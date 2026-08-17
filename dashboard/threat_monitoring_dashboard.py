import streamlit as st
import sqlite3
import pandas as pd

from ui_components import page_header, kpi_row, data_table

def threat_monitoring_dashboard():
    page_header("National Cyber Threat Monitoring Center", icon="🌍")

    conn = sqlite3.connect("database/threat_monitoring.db")

    try:
        df = pd.read_sql("SELECT * FROM threat_feed", conn)
    except:
        st.warning("No threat feed collected yet.")
        return

    conn.close()

    kpi_row([{"label": "Threat Articles", "value": len(df)}], cols=1)

    data_table(df)
