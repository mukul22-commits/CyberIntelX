"""Sidebar navigation for the CyberIntelX platform.

Organises registered pages into logical operation centers. A single
selectbox picks the center and a radio picks the module. `navigation_menu`
returns the selected module name, which `app.py` dispatches via PAGES.
"""
import streamlit as st

CENTERS = {
    "⚡ Fusion Center": [
        "Fusion Center Home",
        "Case Command Center",
        "Executive Situation Room",
        "National Threat Wall",
    ],
    "⚖️ Case Management": [
        "Complaint Analytics",
        "Investigation Panel",
        "Case Timeline",
        "Chain Of Custody",
        "Officer Assignment Center",
        "Officer Workload",
        "Officer Analytics",
        "Officer Performance",
    ],
    "🧠 Intelligence": [
        "Analyst Operations Center",
        "Threat Intelligence Workbench",
        "IOC Fusion Intelligence",
        "IOC Enrichment Center",
        "WHOIS Intelligence",
        "Geo-IP Intelligence",
        "VirusTotal Intelligence",
        "Link Analysis Graph",
        "Threat Actor Intelligence",
        "Entity Resolution Center",
    ],
    "📡 Threat Monitoring": [
        "Cyber Crime Heatmap",
        "Threat Trend Center",
        "Threat Forecast Center",
        "Sector Risk Center",
        "National Threat Center",
        "Threat Score Center",
        "Active Incident Center",
    ],
    "🛠️ Administration": [
        "Officer Management",
        "Executive Intelligence Dashboard",
        "Investigation Report Center",
    ],
}


def navigation_menu():
    """Render the operations-center navigation and return the selected page."""
    with st.sidebar.expander("🗺️ Operations Center", expanded=True):
        center = st.radio(
            "Select Center",
            list(CENTERS.keys()),
            label_visibility="collapsed",
        )

    modules = CENTERS.get(center, [])
    page = st.sidebar.radio("Module", modules, label_visibility="collapsed")
    return page
