import streamlit as st

from processing.verification_engine import verify_ioc
from ui_components import page_header, data_table

def verification_dashboard():
    page_header("Intelligence Verification Center", icon="✅")

    ioc = st.text_input("Enter IOC / Domain / Email / Hash")

    if st.button("Verify"):
        result = verify_ioc(ioc)
        data_table(result)
