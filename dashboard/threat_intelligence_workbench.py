import streamlit as st

from processing.virustotal_lookup import lookup_ip, lookup_domain, lookup_url
from processing.whois_lookup import lookup_whois
from processing.geoip_lookup import lookup_geoip
from ui_components import page_header, section_header, kpi_row

def threat_intelligence_workbench():
    page_header("Cyber Threat Intelligence Workbench", icon="🛰️")

    st.markdown("Analyze domains, IPs and URLs from a single screen.")

    st.markdown("---")

    ioc_type = st.selectbox("IOC Type", ["Domain", "IP Address", "URL"])

    ioc_value = st.text_input("IOC Value")

    if st.button("Analyze IOC"):
        if not ioc_value:
            st.error("Enter IOC")
            return

        # ==========================
        # VIRUSTOTAL
        # ==========================

        try:
            if ioc_type == "Domain":
                vt = lookup_domain(ioc_value)
            elif ioc_type == "IP Address":
                vt = lookup_ip(ioc_value)
            else:
                vt = lookup_url(ioc_value)

            if "data" in vt:
                attrs = vt["data"]["attributes"]
                stats = attrs.get("last_analysis_stats", {})

                kpi_row([
                    {"label": "Malicious", "value": stats.get("malicious", 0), "tone": "danger"},
                    {"label": "Suspicious", "value": stats.get("suspicious", 0), "tone": "warn"},
                    {"label": "Harmless", "value": stats.get("harmless", 0), "tone": "success"},
                    {"label": "Undetected", "value": stats.get("undetected", 0), "tone": "info"},
                ])

        except Exception as e:
            st.error(f"VT Error: {e}")

        st.markdown("---")

        # ==========================
        # WHOIS
        # ==========================

        if ioc_type == "Domain":
            try:
                section_header("WHOIS Intelligence")
                whois_data = lookup_whois(ioc_value)
                st.json(whois_data)
            except Exception as e:
                st.warning(f"WHOIS Error: {e}")

        # ==========================
        # GEOIP
        # ==========================

        if ioc_type == "IP Address":
            try:
                section_header("GeoIP Intelligence")
                geo = lookup_geoip(ioc_value)
                st.json(geo)
            except Exception as e:
                st.warning(f"GeoIP Error: {e}")

        st.markdown("---")

        section_header("VirusTotal Details")

        st.json(vt)
