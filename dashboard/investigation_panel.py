"""Investigation Panel — full case management workspace for investigators."""
import os
import sqlite3

import pandas as pd
import streamlit as st

from case_summary import generate_case_summary
from evidence_hash import generate_hash
from ioc_extractor import extract_iocs
from report_generator import generate_report
from timeline_logger import log_action
from ui_components import data_table, empty_state, footer, page_header, section_header

DB_PATH = "database/complaints.db"
OFFICER_DB_PATH = "database/officers.db"
STATUS_OPTIONS = ["Pending", "Under Investigation", "Evidence Review", "Escalated", "Resolved", "Closed"]
PRIORITY_OPTIONS = ["Low", "Medium", "High", "Critical"]


def _connect():
    return sqlite3.connect(DB_PATH)


def _load_all_complaints(conn):
    return pd.read_sql("SELECT * FROM complaints", conn)


def _display_columns(df):
    base = ["id", "name", "category", "risk_score"]
    base += [c for c in ["status", "officer_name", "priority"] if c in df.columns]
    return base


def _load_officers():
    try:
        conn = sqlite3.connect(OFFICER_DB_PATH)
        officer_df = pd.read_sql("SELECT name FROM officers", conn)
        conn.close()
        return officer_df["name"].tolist()
    except Exception:
        return []


def _fetch_case(conn, case_id):
    cursor = conn.cursor()
    cursor.execute("SELECT evidence_file, description FROM complaints WHERE id=?", (case_id,))
    return cursor.fetchone()


def investigation_panel():
    """Render the investigation panel with tabbed workflows."""
    page_header("Investigation Panel", "Case triage, status, evidence and analysis", icon="🕵️")

    conn = _connect()
    complaints = _load_all_complaints(conn)

    tab_cases, tab_status, tab_report, tab_evidence, tab_timeline, tab_ioc, tab_summary = st.tabs(
        [
            "📁 All Cases",
            "🔧 Update Status",
            "📄 Reports",
            "🗂️ Evidence",
            "🕰️ Timeline",
            "🔗 IOC Analysis",
            "🤖 AI Summary",
        ]
    )

    # --------------------------- Case browser ---------------------------
    with tab_cases:
        section_header("All Complaints", icon="📁")
        search_name = st.text_input("Search by Victim Name", placeholder="Type a name...")
        filter_status = st.selectbox("Filter by Status", ["All"] + STATUS_OPTIONS)

        filtered = complaints.copy()
        if search_name:
            filtered = filtered[filtered["name"].str.contains(search_name, case=False, na=False)]
        if filter_status != "All":
            filtered = filtered[filtered["status"] == filter_status]

        if filtered.empty:
            empty_state("No complaints match the current filters", icon="🔍")
        else:
            data_table(filtered[_display_columns(filtered)].sort_values("id", ascending=False))

    # --------------------------- Status update --------------------------
    with tab_status:
        section_header("Update Investigation Status", icon="🔧")
        complaint_id = st.number_input("Complaint ID", min_value=1, key="status_id")
        status = st.selectbox("Update Status", STATUS_OPTIONS, key="status_select")
        officer_list = _load_officers()
        officer = ""
        if officer_list:
            officer = st.selectbox("Assign Officer", officer_list)
        else:
            st.warning("No officers registered")
        priority = st.selectbox("Priority", PRIORITY_OPTIONS)
        notes = st.text_area("Investigation Notes", height=120)

        if st.button("Update Status", width="stretch"):
            try:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    UPDATE complaints
                    SET status=?, officer_name=?, priority=?, investigation_notes=?
                    WHERE id=?
                    """,
                    (status, officer, priority, notes, complaint_id),
                )
                conn.commit()
                log_action(complaint_id, f"Status changed to {status}")
                if officer:
                    log_action(complaint_id, f"Assigned Officer: {officer}")
                log_action(complaint_id, f"Priority set to {priority}")
                st.success("Complaint Updated Successfully")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    # --------------------------- Report generation -----------------------
    with tab_report:
        section_header("Generate Investigation Report", icon="📄")
        report_id = st.number_input("Complaint ID for Report", min_value=1, key="report_id")
        if st.button("Generate PDF Report", width="stretch"):
            pdf_file = generate_report(report_id)
            if pdf_file:
                st.success(f"Report Generated: {pdf_file}")
            else:
                st.error("Complaint Not Found")

    # --------------------------- Evidence viewer -------------------------
    with tab_evidence:
        section_header("Evidence Viewer", icon="🗂️")
        selected_id = st.number_input("Complaint ID", min_value=1, key="evidence")
        if st.button("Load Evidence", width="stretch"):
            result = _fetch_case(conn, selected_id)
            if not result:
                st.error("Complaint not found")
                return
            filepath = result[0]
            st.write(f"Evidence File: {filepath}")
            if filepath and os.path.exists(filepath):
                file_hash = generate_hash(filepath)
                st.code(file_hash, language="text")
                extension = filepath.split(".")[-1].lower()
                if extension in {"jpg", "jpeg", "png"}:
                    st.image(filepath, width="stretch")
                else:
                    with open(filepath, "rb") as file:
                        st.download_button(
                            "Download",
                            file,
                            file_name=os.path.basename(filepath),
                        )
            else:
                st.error("File not found")

    # --------------------------- Case timeline ---------------------------
    with tab_timeline:
        section_header("Case Timeline", icon="🕰️")
        timeline_id = st.number_input("Complaint ID for Timeline", min_value=1, key="timeline")
        if st.button("Load Timeline", width="stretch"):
            try:
                timeline = pd.read_sql(
                    """SELECT action, created_at
                       FROM case_timeline
                       WHERE complaint_id=?
                       ORDER BY created_at DESC""",
                    conn,
                    params=(timeline_id,),
                )
                if timeline.empty:
                    empty_state("No timeline events for this case", icon="🕰️")
                else:
                    data_table(timeline)
            except Exception as exc:
                st.error(str(exc))

    # --------------------------- IOC analysis ----------------------------
    with tab_ioc:
        section_header("IOC Analysis", icon="🔗")
        ioc_id = st.number_input("Complaint ID for IOC", min_value=1, key="ioc")
        if st.button("Analyze IOCs", width="stretch"):
            result = _fetch_case(conn, ioc_id)
            if not result:
                st.error("Complaint not found")
            else:
                iocs = extract_iocs(result[1])
                for label, key in [("Emails", "emails"), ("URLs", "urls"), ("IPs", "ips"), ("Domains", "domains")]:
                    values = iocs.get(key, [])
                    st.markdown(f"**{label}**")
                    if values:
                        st.write(values)
                    else:
                        st.caption("None found")

    # --------------------------- AI summary ------------------------------
    with tab_summary:
        section_header("AI Investigation Summary", icon="🤖")
        summary_id = st.number_input("Complaint ID", min_value=1, key="summary")
        if st.button("Generate Case Summary", width="stretch"):
            case_df = pd.read_sql("SELECT * FROM complaints WHERE id=?", conn, params=(summary_id,))
            if case_df.empty:
                st.error("Complaint Not Found")
            else:
                summary = generate_case_summary(case_df.iloc[0].to_dict())
                st.text_area("Summary", summary, height=350)

    conn.close()
    footer()
