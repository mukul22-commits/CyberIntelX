import streamlit as st

from processing.ioc_fusion_v2 import (
    investigate_ioc
)
from ui_components import page_header


def ioc_fusion_v2_dashboard():

    page_header("IOC Fusion Intelligence Center", subtitle="Deep dive IOC investigations with fused intelligence.", icon="🧠")

    ioc = st.text_input(
        "IOC / Domain"
    )

    if st.button(
        "Investigate"
    ):

        result = investigate_ioc(
            ioc
        )

        st.json(result)
