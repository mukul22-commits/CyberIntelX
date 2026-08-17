import streamlit as st

from processing.ioc_fusion_engine import (
    build_ioc_fusion
)
from ui_components import page_header, kpi_row, data_table


def ioc_fusion_dashboard():

    page_header("IOC Fusion Center", subtitle="Fuse correlated IOC intelligence into a unified view.", icon="🔗")

    df = build_ioc_fusion()

    if df.empty:

        st.warning(
            "No IOC correlations found."
        )

        return

    kpi_row([
        {"label": "IOC Matches", "value": len(df), "tone": "info"},
    ])

    data_table(df)
