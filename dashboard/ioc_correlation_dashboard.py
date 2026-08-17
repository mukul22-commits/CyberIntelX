import streamlit as st

from processing.ioc_correlation import (
    correlate_iocs
)
from ui_components import page_header, data_table


def ioc_correlation_dashboard():

    page_header("IOC Correlation Center", subtitle="Correlate indicators of compromise across intelligence sources.", icon="🔗")

    df = correlate_iocs()

    if len(df) == 0:

        st.warning(
            "No Correlations Found"
        )

        return

    data_table(df)
