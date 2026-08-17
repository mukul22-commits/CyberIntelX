import streamlit as st

from processing.ioc_enrichment import enrich_ioc
from ui_components import page_header, kpi_row, data_table


def ioc_enrichment_dashboard():

    page_header("IOC Enrichment Center", subtitle="Enrich IPs, domains, and URLs with threat intelligence.", icon="🔗")

    ioc = st.text_input(
        "Enter IP, Domain or URL"
    )

    if st.button("Enrich IOC"):

        result = enrich_ioc(ioc)

        if result.empty:

            st.warning(
                "No intelligence found."
            )
            return

        data_table(result)

        row = result.iloc[0]

        stats = []

        if "type" in row:

            stats.append({"label": "IOC Type", "value": row["type"], "tone": "info"})

        if "reputation" in row:

            stats.append({"label": "Reputation", "value": row["reputation"], "tone": "warn"})

        if "malicious" in row:

            stats.append({"label": "Malicious", "value": row["malicious"], "tone": "danger"})

        kpi_row(stats, cols=3)
