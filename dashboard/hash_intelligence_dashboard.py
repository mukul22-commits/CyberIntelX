import streamlit as st

from processing.hash_intelligence import (
    analyze_hash
)
from ui_components import page_header, data_table


def hash_intelligence_dashboard():

    page_header("Hash Intelligence Center", subtitle="Analyze file hashes for malware and threat reputation.", icon="🦠")

    file_hash = st.text_input(
        "Enter MD5/SHA1/SHA256"
    )

    if st.button(
        "Analyze Hash"
    ):

        results = analyze_hash(
            file_hash
        )

        data_table(results)
