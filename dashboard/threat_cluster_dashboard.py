import streamlit as st

from processing.threat_cluster_engine import build_clusters
from ui_components import page_header, kpi_row, data_table

def threat_cluster_dashboard():
    page_header("Threat Cluster Center", icon="🧩")

    df = build_clusters()

    if df.empty:
        st.warning("No clusters found.")
        return

    kpi_row([{"label": "Clusters Detected", "value": len(df)}], cols=1)

    data_table(df)
