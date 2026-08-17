"""
CyberIntelX — Cyber Crime Intelligence & Investigation Platform.

Application entry point.

Architecture:
    * Session/login gate              -> processing/login_manager
    * Role routing (Victim/Officer)   -> dedicated portals
    * Admin/Analyst/Viewer navigation -> navigation_menu()
    * Lazy page dispatch              -> PAGES registry below

Pages are registered in PAGES (name -> module). The module exposes a
function with the same name as the module, which Streamlit renders.
"""
import importlib
import os
import sqlite3
import subprocess
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from dashboard.cyber_theme import apply_cyber_theme
from dashboard.login import login_page
from dashboard.logout import logout_button
from dashboard.navigation import navigation_menu
from dashboard.notification_center import notification_center

# ---------------------------------------------------------------------------
# Page registry (name -> dashboard module inside the `dashboard` package).
# Modules expose a function with the same name as the module.
# ---------------------------------------------------------------------------
PAGES = {
    # Fusion Center
    "Fusion Center Home": "fusion_center_home",
    "Case Command Center": "case_command_center",
    "Executive Situation Room": "executive_situation_room",
    "National Threat Wall": "threat_wall",
    # Case Management
    "Complaint Analytics": "complaint_analytics",
    "Investigation Panel": "investigation_panel",
    "Case Timeline": "case_timeline_dashboard",
    "Chain Of Custody": "chain_of_custody_dashboard",
    "Officer Assignment Center": "officer_assignment_dashboard",
    "Officer Workload": "officer_workload_dashboard",
    "Officer Analytics": "officer_analytics",
    "Officer Performance": "officer_performance",
    "Case Assignment Dashboard": "case_assignment_dashboard",
    # Intelligence
    "Analyst Operations Center": "analyst_operations_center",
    "Threat Intelligence Workbench": "threat_intelligence_workbench",
    "IOC Fusion Intelligence": "ioc_fusion_v2_dashboard",
    "IOC Enrichment Center": "ioc_enrichment_dashboard",
    "IOC Correlation Center": "ioc_correlation_dashboard",
    "IOC Fusion Center": "ioc_fusion_dashboard",
    "IOC Reputation Center": "ioc_reputation_dashboard",
    "WHOIS Intelligence": "whois_dashboard",
    "Geo-IP Intelligence": "geoip_dashboard",
    "VirusTotal Intelligence": "virustotal_dashboard",
    "Domain Intelligence": "domain_intelligence_dashboard",
    "Email Intelligence": "email_intelligence_dashboard",
    "Hash Intelligence": "hash_intelligence_dashboard",
    "Threat Actor Intelligence": "threat_actor_dashboard",
    "Entity Resolution Center": "entity_resolution_dashboard",
    "Fraud Ring Intelligence": "fraud_ring_dashboard",
    "Campaign Intelligence": "campaign_dashboard",
    "Link Analysis Graph": "link_analysis_dashboard",
    "Intelligence Scoring Center": "intelligence_score_dashboard",
    "Intelligence Normalization": "intelligence_normalizer_dashboard",
    "Intelligence Correlation": "intelligence_correlation_dashboard",
    "Threat Clusters": "threat_cluster_dashboard",
    "AI Investigation Assistant": "ai_assistant_dashboard",
    "AI Intelligence Report": "ai_report_dashboard",
    "Investigator Workspace": "investigator_workspace",
    # Threat Monitoring
    "Cyber Crime Heatmap": "heatmap_dashboard",
    "Threat Trend Center": "threat_trend_dashboard",
    "Threat Forecast Center": "threat_forecast_dashboard",
    "Sector Risk Center": "sector_risk_dashboard",
    "National Threat Center": "national_threat_center",
    "National Cyber Threat Monitoring Center": "threat_monitoring_dashboard",
    "Threat Score Center": "threat_score_dashboard",
    "Active Incident Center": "active_incident_center",
    "Vulnerability Intelligence Center": "vulnerability_intelligence",
    "Vulnerability Intelligence": "vulnerability_dashboard",
    "Attack Surface Center": "attack_surface_dashboard",
    "Advanced Correlation": "advanced_correlation_dashboard",
    "Incident Intelligence": "incident_intelligence_dashboard",
    "Daily Intelligence Brief": "daily_brief_dashboard",
    # Compliance & Security
    "Automated Alert Center": "alert_engine_dashboard",
    "Alert Center": "alert_center",
    "Cyber Fusion Center": "cyber_fusion_center",
    "Cyber Fusion Command Center": "cyber_fusion_v2",
    "Verification Center": "verification_dashboard",
    "Investigation Confidence": "investigation_confidence_dashboard",
    "Case Intelligence Center": "case_intelligence_dashboard",
    "Case Prioritization Center": "case_prioritization_dashboard",
    "Investigation Timeline": "timeline_dashboard",
    "Fraud Trend Prediction": "fraud_prediction",
    "MITRE ATT&CK Mapping": "mitre_dashboard",
    "MITRE ATT&CK Intelligence": "mitre_dashboard",
    "Threat Intelligence Feed": "live_threat_feed",
    # Administration
    "Officer Management": "officer_management",
    "Executive Intelligence Dashboard": "executive_dashboard",
    "Investigation Report Center": "report_center",
}

ADMIN_ONLY_PAGES = {"Officer Management"}
VALID_ROLES = {"Admin", "Officer", "Victim", "Analyst", "Viewer"}

CYBER_DB = os.path.join(ROOT_DIR, "database", "cybercrime.db")


# ---------------------------------------------------------------------------
# Page rendering helpers
# ---------------------------------------------------------------------------
def render_page(page: str):
    """Resolve and render a registered page via lazy import."""
    module_name = PAGES.get(page)
    if not module_name:
        st.error(f"Page '{page}' is not registered in the application.")
        return

    try:
        module = importlib.import_module(f"dashboard.{module_name}")
    except ImportError as exc:
        st.error(f"Failed to load module '{module_name}': {exc}")
        return

    func_name = module_name.rsplit(".", 1)[-1]
    func = getattr(module, func_name, None)
    if not callable(func):
        st.error(f"Module '{module_name}' has no callable '{func_name}'.")
        return
    func()


def check_access(page: str, role: str) -> bool:
    """Role based access control for registered pages."""
    if page not in PAGES:
        return False
    if page in ADMIN_ONLY_PAGES:
        return role == "Admin"
    return True


# ---------------------------------------------------------------------------
# Home intelligence feed (default content beneath the dispatch)
# ---------------------------------------------------------------------------
def home_feed():
    """Render the real-time threat intelligence feed dashboard."""
    from ui_components import chart, empty_state, footer, kpi_row, page_header

    page_header(
        "Cyber Crime Intelligence & Threat Monitoring",
        "Cyber Cell Intelligence Platform",
        icon="🛡️",
    )

    notification_center()

    try:
        conn = sqlite3.connect(CYBER_DB)
        df = pd.read_sql("SELECT * FROM intelligence_data", conn)
        conn.close()
    except Exception as exc:
        st.error(f"Could not load intelligence feed: {exc}")
        return

    if df.empty:
        empty_state("No threat intelligence collected yet. Refresh the feed below.", icon="📡")
        return

    if st.button("Generate Weekly Intelligence Report", width="content"):
        try:
            from dashboard.intelligence_report import generate_intelligence_report

            pdf_file = generate_intelligence_report()
            st.success(f"Report Generated: {pdf_file}")
        except Exception as exc:
            st.error(f"Report generation failed: {exc}")

    total = len(df)
    high_risk = int((df["threat_score"] >= 30).sum())
    avg_score = round(df["threat_score"].mean(), 2)
    keywords = ["phishing", "ransomware", "malware", "botnet", "fraud", "exploit", "zero-day", "cve"]
    counts = {kw: df["title"].str.lower().str.contains(kw).sum() for kw in keywords}
    top_keyword = max(counts, key=counts.get) if counts else "—"

    kpi_row(
        [
            {"label": "Total Articles", "value": total, "tone": "info"},
            {"label": "High Risk Articles", "value": high_risk, "tone": "danger"},
            {"label": "Average Threat Score", "value": avg_score, "tone": "purple"},
            {"label": "Top Threat Keyword", "value": top_keyword, "tone": "warn"},
        ],
        cols=4,
    )

    def severity(score):
        if score >= 80:
            return "Critical"
        if score >= 50:
            return "High"
        if score >= 20:
            return "Medium"
        return "Low"

    df["severity"] = df["threat_score"].apply(severity)

    left, right = st.columns(2)
    with left:
        st.subheader("Threat Score Distribution")
        chart(px.histogram(df, x="threat_score", nbins=20))
    with right:
        st.subheader("Sentiment Distribution")
        sentiment = df["sentiment"].value_counts().reset_index()
        sentiment.columns = ["Sentiment", "Count"]
        chart(px.pie(sentiment, names="Sentiment", values="Count", hole=0.45))

    left, right = st.columns(2)
    with left:
        st.subheader("Threat Severity Breakdown")
        sev = df["severity"].value_counts().reset_index()
        sev.columns = ["Severity", "Count"]
        chart(px.bar(sev, x="Severity", y="Count", color="Severity"))
    with right:
        st.subheader("Threat Keyword Frequency")
        kw_df = pd.DataFrame({"Keyword": list(counts.keys()), "Count": list(counts.values())})
        chart(px.bar(kw_df, x="Keyword", y="Count", color="Keyword"))

    try:
        orgs = pd.read_csv(os.path.join(ROOT_DIR, "data", "top_orgs.csv"))
        countries = pd.read_csv(os.path.join(ROOT_DIR, "data", "top_countries.csv"))
        left, right = st.columns(2)
        with left:
            st.subheader("Top Organizations")
            chart(px.bar(orgs.head(10), x="count", y="entity", orientation="h"))
        with right:
            st.subheader("Top Countries")
            chart(px.bar(countries.head(10), x="count", y="entity", orientation="h"))
    except FileNotFoundError:
        st.caption("Entity intelligence not generated yet — run the collectors first.")

    st.subheader("AI Intelligence Brief")
    brief = (
        f"• Total intelligence articles collected: {total}\n"
        f"• High-risk articles detected: {high_risk}\n"
        f"• Average threat score: {avg_score}\n"
        f"• Most observed threat category: {top_keyword}\n"
        f"• Sentiment profile: {df['sentiment'].value_counts().to_dict()}"
    )
    st.info(brief)

    if st.button("🔄 Refresh Threat Feed", width="content"):
        collector = os.path.join(ROOT_DIR, "collectors", "update_all_feeds.py")
        result = subprocess.run([sys.executable, collector], capture_output=True, text=True)
        if result.returncode == 0:
            st.success("Threat Feed Updated Successfully")
            st.rerun()
        else:
            st.error(f"Feed update failed:\n{result.stderr[-500:]}")

    st.subheader("🌍 Real-Time Threat Intelligence Feed")
    try:
        conn = sqlite3.connect(CYBER_DB)
        latest_feed = pd.read_sql(
            """SELECT source, title, link, threat_score, sentiment
               FROM intelligence_data
               ORDER BY rowid DESC LIMIT 20""",
            conn,
        )
        conn.close()
        st.dataframe(latest_feed, width="stretch")
    except Exception as exc:
        st.error(f"Could not load feed: {exc}")

    footer()


# ---------------------------------------------------------------------------
# Role portals
# ---------------------------------------------------------------------------
def victim_portal():
    st.sidebar.success("Victim Portal")
    page = st.sidebar.radio("Menu", ["Submit Complaint", "My Complaints"])
    if page == "Submit Complaint":
        from dashboard.complaint_form import complaint_form

        complaint_form()
    else:
        from dashboard.victim_dashboard import victim_dashboard

        victim_dashboard()


def officer_portal():
    from dashboard.officer_portal import officer_portal as portal

    portal()


# ---------------------------------------------------------------------------
# App bootstrap
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CyberIntelX — Cyber Crime Intelligence Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_cyber_theme()

if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if not st.session_state["logged_in"]:
    login_page()
    st.stop()

role = st.session_state.get("role", "")
username = st.session_state.get("username", "")

if role not in VALID_ROLES:
    st.error("Invalid role assigned to this account.")
    st.stop()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
st.sidebar.title("🛡️ Cyber Cell Portal")

st.sidebar.success(f"User: {username}\n\nRole: {role}")

logout_button()

if role == "Victim":
    victim_portal()
    st.stop()

if role == "Officer":
    officer_portal()
    st.stop()

# ---------------------------------------------------------------------------
# Admin / Analyst / Viewer navigation
# ---------------------------------------------------------------------------
page = navigation_menu()
if st.session_state.get("page") in PAGES:
    page = st.session_state["page"]

if not check_access(page, role):
    st.error("Access Denied — you do not have permission to view this page.")
    st.stop()

if page in PAGES:
    render_page(page)
    st.stop()

# Fallback default view
home_feed()
