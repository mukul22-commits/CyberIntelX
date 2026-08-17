import streamlit as st

from processing.ioc_fusion_v2 import investigate_ioc
from ui_components import page_header, section_header


def analyst_operations_center():
    page_header("Analyst Operations Center", subtitle="Centralized investigation workspace for IOCs, domains, and IPs.", icon="🕵️")

    st.markdown(
        """
Centralized Investigation Workspace

VirusTotal
WHOIS
GeoIP
IOC Reputation
IOC Fusion
"""
    )

    ioc = st.text_input("Enter IOC / Domain / IP")

    if st.button("Investigate"):
        result = investigate_ioc(ioc)

        st.markdown("---")

        c1, c2 = st.columns(2)

        with c1:
            section_header("VirusTotal", icon="🔬")

            st.json(result.get("virustotal", {}))

        with c2:
            section_header("WHOIS", icon="🌐")

            st.json(result.get("whois", {}))

        st.markdown("---")

        section_header("IOC Reputation", icon="⭐")

        st.json(result.get("reputation", {}))

        if "geoip" in result:
            st.markdown("---")

            section_header("GeoIP", icon="📍")

            st.json(result["geoip"])
