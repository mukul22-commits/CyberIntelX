"""Investigation Panel — full case management workspace for investigators."""
import os
import sqlite3
import sys

import pandas as pd
import streamlit as st

sys.path.append("processing")
from case_summary import generate_case_summary
from evidence_hash import generate_hash
from ioc_extractor import extract_iocs
from timeline_logger import log_action
from ui_components import data_table, empty_state, footer, page_header, section_header

DB_PATH = "database/complaints.db"
OFFICER_DB_PATH = "database/officers.db"
STATUS_OPTIONS = ["Pending", "Under Investigation", "Evidence Review", "Escalated", "Resolved", "Closed"]
API_STATUS_OPTIONS = ["SUBMITTED", "UNDER_REVIEW", "VERIFIED", "CASE_CREATED", "CLOSED"]
PRIORITY_OPTIONS = ["Low", "Medium", "High", "Critical"]
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def investigation_panel():
    page_header("Investigation Panel", "Case triage, status, evidence and analysis", icon="🕵️")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


# ---------------------------------------------------------------------------
# API-first
# ---------------------------------------------------------------------------

def _render_api_mode():
    from dashboard.api_client import APIError, get_client

    client = get_client()

    tab_cases, tab_status, tab_evidence, tab_timeline, tab_ioc, tab_summary = st.tabs([
        "📁 All Cases",
        "🔧 Update Status",
        "🗂️ Evidence",
        "🕰️ Timeline",
        "🔗 IOC Analysis",
        "🤖 AI Summary",
    ])

    # --- All Cases ---
    with tab_cases:
        section_header("All Complaints", icon="📁")
        search_name = st.text_input("Search by Name or Reference", placeholder="Type a name or CIX ref...")
        filter_status = st.selectbox("Filter by Status", ["All"] + API_STATUS_OPTIONS)

        params = {}
        if search_name:
            params["q"] = search_name
        if filter_status != "All":
            params["status"] = filter_status

        try:
            complaints = client.list_complaints(**params)
        except APIError as exc:
            st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
            _render_legacy_mode()
            return

        if not complaints:
            empty_state("No complaints match the current filters", icon="🔍")
        else:
            df = pd.DataFrame(complaints)
            display_cols = [c for c in [
                "id", "reference_number", "contact_name", "category",
                "status", "officer_assigned",
            ] if c in df.columns]
            st.dataframe(df[display_cols] if display_cols else df, use_container_width=True)

    # --- Update Status ---
    with tab_status:
        section_header("Update Investigation Status", icon="🔧")

        try:
            officers = client.list_officers()
            officer_names = [o.get("full_name", o.get("email", "")) for o in officers]
        except APIError:
            officer_names = []

        ref_number = st.text_input("Complaint Reference Number", placeholder="CIX-2026-XXXXXX", key="status_ref")
        status = st.selectbox("Update Status", API_STATUS_OPTIONS, key="status_select")
        if officer_names:
            officer = st.selectbox("Assign Officer", officer_names)
        else:
            officer = ""
            st.caption("No officers available")
        notes = st.text_area("Investigation Notes", height=120, key="status_notes")

        if st.button("Update Status", width="stretch"):
            if not ref_number:
                st.error("Enter a complaint reference number")
            else:
                try:
                    detail = client.track_complaint(ref_number)
                    cid = detail["id"]
                    client.update_complaint_status(cid, {"status": status, "note": notes})
                    if officer:
                        client.assign_complaint(cid, {"officer_name": officer})
                    if notes:
                        client.update_complaint_notes(cid, {"internal_notes": notes})
                    st.success("Complaint Updated Successfully")
                    st.rerun()
                except APIError as exc:
                    st.error(f"Update failed: {exc.detail}")

    # --- Evidence ---
    with tab_evidence:
        section_header("Evidence Viewer", icon="🗂️")
        evidence_ref = st.text_input("Complaint Reference Number", placeholder="CIX-2026-XXXXXX", key="evidence_ref")
        if st.button("Load Evidence", width="stretch"):
            if not evidence_ref:
                st.error("Enter a reference number")
            else:
                try:
                    detail = client.track_complaint(evidence_ref)
                    cid = detail["id"]
                    files = client.complaint_evidence(cid)
                except APIError as exc:
                    st.error(f"Failed: {exc.detail}")
                    files = []

                if not files:
                    st.info("No evidence files attached to this complaint.")
                else:
                    for idx, file_meta in enumerate(files):
                        fname = file_meta.get("filename", "Unknown")
                        fsize = file_meta.get("size", 0)
                        st.write(f"**{fname}** ({fsize} bytes)")
                        try:
                            raw = client.download_complaint_evidence(cid, idx)
                            ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else ""
                            if ext in IMAGE_EXTENSIONS:
                                st.image(raw, width="stretch")
                            else:
                                st.download_button(
                                    f"Download {fname}", raw,
                                    file_name=fname, key=f"dl_{idx}",
                                )
                            file_hash = generate_hash(None)
                            import hashlib
                            file_hash = hashlib.sha256(raw).hexdigest()
                            st.code(f"SHA-256: {file_hash}", language="text")
                        except APIError as exc:
                            st.warning(f"Could not load {fname}: {exc.detail}")

    # --- Timeline ---
    with tab_timeline:
        section_header("Case Timeline", icon="🕰️")
        timeline_ref = st.text_input("Complaint Reference Number", placeholder="CIX-2026-XXXXXX", key="timeline_ref")
        if st.button("Load Timeline", width="stretch"):
            if not timeline_ref:
                st.error("Enter a reference number")
            else:
                try:
                    detail = client.track_complaint(timeline_ref)
                    cid = detail["id"]
                    events = client.complaint_timeline(cid)
                except APIError as exc:
                    st.error(f"Failed: {exc.detail}")
                    events = []

                if not events:
                    empty_state("No timeline events for this case", icon="🕰️")
                else:
                    df = pd.DataFrame(events)
                    display_cols = [c for c in ["kind", "created_at", "actor", "detail"] if c in df.columns]
                    st.dataframe(df[display_cols] if display_cols else df, use_container_width=True)

    # --- IOC Analysis ---
    with tab_ioc:
        section_header("IOC Analysis", icon="🔗")
        ioc_ref = st.text_input("Complaint Reference Number", placeholder="CIX-2026-XXXXXX", key="ioc_ref")
        if st.button("Analyze IOCs", width="stretch"):
            if not ioc_ref:
                st.error("Enter a reference number")
            else:
                try:
                    detail = client.track_complaint(ioc_ref)
                    iocs = extract_iocs(detail.get("description", ""))
                    for label, key in [("Emails", "emails"), ("URLs", "urls"), ("IPs", "ips"), ("Domains", "domains")]:
                        values = iocs.get(key, [])
                        st.markdown(f"**{label}**")
                        if values:
                            st.write(values)
                        else:
                            st.caption("None found")
                except APIError as exc:
                    st.error(f"Failed to load complaint: {exc.detail}")

    # --- AI Summary ---
    with tab_summary:
        section_header("AI Investigation Summary", icon="🤖")
        summary_ref = st.text_input("Complaint Reference Number", placeholder="CIX-2026-XXXXXX", key="summary_ref")
        if st.button("Generate Case Summary", width="stretch"):
            if not summary_ref:
                st.error("Enter a reference number")
            else:
                try:
                    detail = client.track_complaint(summary_ref)
                    case_dict = {
                        "id": detail.get("id", ""),
                        "name": detail.get("contact_name", ""),
                        "category": detail.get("category", ""),
                        "risk_score": "N/A",
                        "priority": "N/A",
                        "status": detail.get("status", ""),
                        "officer_name": "N/A",
                        "investigation_notes": "",
                    }
                    summary = generate_case_summary(case_dict)
                    st.text_area("Summary", summary, height=350)
                except APIError as exc:
                    st.error(f"Failed: {exc.detail}")

    footer()


# ---------------------------------------------------------------------------
# Legacy (direct SQLite)
# ---------------------------------------------------------------------------

def _render_legacy_mode():
    from report_generator import generate_report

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
            conn2 = sqlite3.connect(OFFICER_DB_PATH)
            officer_df = pd.read_sql("SELECT name FROM officers", conn2)
            conn2.close()
            return officer_df["name"].tolist()
        except Exception:
            return []

    def _fetch_case(conn, case_id):
        cursor = conn.cursor()
        cursor.execute("SELECT evidence_file, description FROM complaints WHERE id=?", (case_id,))
        return cursor.fetchone()

    conn = _connect()
    complaints = _load_all_complaints(conn)

    tab_cases, tab_status, tab_report, tab_evidence, tab_timeline, tab_ioc, tab_summary = st.tabs([
        "📁 All Cases", "🔧 Update Status", "📄 Reports", "🗂️ Evidence",
        "🕰️ Timeline", "🔗 IOC Analysis", "🤖 AI Summary",
    ])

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
                    "UPDATE complaints SET status=?, officer_name=?, priority=?, investigation_notes=? WHERE id=?",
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

    with tab_report:
        section_header("Generate Investigation Report", icon="📄")
        report_id = st.number_input("Complaint ID for Report", min_value=1, key="report_id")
        if st.button("Generate PDF Report", width="stretch"):
            pdf_file = generate_report(report_id)
            if pdf_file:
                st.success(f"Report Generated: {pdf_file}")
            else:
                st.error("Complaint Not Found")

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
                ext = filepath.split(".")[-1].lower()
                if ext in IMAGE_EXTENSIONS:
                    st.image(filepath, width="stretch")
                else:
                    with open(filepath, "rb") as file:
                        st.download_button("Download", file, file_name=os.path.basename(filepath))
            else:
                st.error("File not found")

    with tab_timeline:
        section_header("Case Timeline", icon="🕰️")
        timeline_id = st.number_input("Complaint ID for Timeline", min_value=1, key="timeline")
        if st.button("Load Timeline", width="stretch"):
            try:
                timeline = pd.read_sql(
                    "SELECT action, created_at FROM case_timeline WHERE complaint_id=? ORDER BY created_at DESC",
                    conn, params=(timeline_id,),
                )
                if timeline.empty:
                    empty_state("No timeline events for this case", icon="🕰️")
                else:
                    data_table(timeline)
            except Exception as exc:
                st.error(str(exc))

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
