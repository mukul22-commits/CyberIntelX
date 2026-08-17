import streamlit as st

from processing.intelligence_correlation_engine import (
    correlate
)
from ui_components import page_header, data_table


def intelligence_correlation_dashboard():

    page_header("Intelligence Correlation Center", subtitle="Correlate IOCs, domains, and IPs across intelligence sources.", icon="🔗")

    ioc = st.text_input(
        "IOC / Domain / IP"
    )

    if st.button(
        "Correlate"
    ):

        data_table(correlate(ioc))
