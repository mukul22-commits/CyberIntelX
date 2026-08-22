"""Officer work portal: assigned cases, investigations and evidence."""
import os
import sqlite3

import pandas as pd
import streamlit as st

from ui_components import data_table, empty_state, footer, page_header, section_header

DB_PATH = "database/complaints.db"
LEGACY_STATUS_OPTIONS = [
    "Pending",
    "Under Investigation",
    "Evidence Review",
    "Escalated",
    "Resolved",
    "Closed",
]
API_STATUS_OPTIONS = [
    "SUBMITTED",
    "UNDER_REVIEW",
    "VERIFIED",
    "CASE_CREATED",
    "CLOSED",
]
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def officer_portal():
    """Render the officer portal."""
    page_header("Officer Portal", "Investigation workspace for assigned cases", icon="👮")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


# ---------------------------------------------------------------------------
# API-first (FastAPI backend)
# ---------------------------------------------------------------------------

def _render_api_mode():
    from dashboard.api_client import APIError, get_client

    client = get_client()
    username = st.session_state.get("username", "")

    section_header("Assigned Cases", icon="📁")
    try:
        complaints = client.list_complaints(assigned_to=username)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return

    if not complaints:
        empty_state("No assigned cases found", icon="📭")
    else:
        df = pd.DataFrame(complaints)
        display_cols = [c for c in [
            "id", "reference_number", "contact_name", "category",
            "status", "officer_assigned",
        ] if c in df.columns]
        st.dataframe(df[display_cols] if display_cols else df, use_container_width=True)

    st.markdown("---")

    section_header("Investigation Workspace", icon="🔎")
    if complaints:
        complaint_map = {c["reference_number"]: c for c in complaints}
        ref = st.selectbox("Select Case", list(complaint_map.keys()))
        selected = complaint_map[ref]

        c1, c2, c3 = st.columns(3)
        c1.metric("Victim", selected.get("contact_name", ""))
        c2.metric("Category", selected.get("category", ""))
        c3.metric("Status", selected.get("status", ""))

        with st.expander("View Incident Description", expanded=False):
            st.write(selected.get("description", ""))

        new_status = st.selectbox("Update Status", API_STATUS_OPTIONS)
        notes = st.text_area(
            "Investigation Notes",
            value=selected.get("internal_notes") or "",
        )

        if st.button("Save Investigation", width="stretch"):
            try:
                client.update_complaint_status(selected["id"], {"status": new_status})
                client.update_complaint_notes(selected["id"], {"internal_notes": notes})
                st.success("Case Updated Successfully")
                st.rerun()
            except APIError as exc:
                st.error(f"Update failed: {exc.detail}")

    st.markdown("---")

    section_header("Evidence Viewer", icon="🗂️")
    if complaints:
        evidence_ref = st.selectbox(
            "Select Case for Evidence",
            [c["reference_number"] for c in complaints],
            key="evidence_ref",
        )
        evidence_complaint = complaint_map.get(evidence_ref)
        if evidence_complaint:
            try:
                files = client.complaint_evidence(evidence_complaint["id"])
            except APIError as exc:
                st.error(f"Failed to load evidence: {exc.detail}")
                files = []

            if not files:
                st.info("No evidence files attached.")
            else:
                for idx, file_meta in enumerate(files):
                    st.write(f"**{file_meta.get('filename', 'Unknown')}** ({file_meta.get('size', 0)} bytes)")
                    try:
                        raw = client.download_complaint_evidence(evidence_complaint["id"], idx)
                        ext = file_meta.get("filename", "").rsplit(".", 1)[-1].lower()
                        if ext in IMAGE_EXTENSIONS:
                            st.image(raw, width="stretch")
                        else:
                            st.download_button(
                                f"Download {file_meta.get('filename', 'file')}",
                                raw,
                                file_name=file_meta.get("filename", "evidence"),
                                key=f"dl_{idx}",
                            )
                    except APIError as exc:
                        st.warning(f"Could not load {file_meta.get('filename')}: {exc.detail}")
    else:
        st.info("Select a case above first.")

    footer()


# ---------------------------------------------------------------------------
# Legacy (direct SQLite)
# ---------------------------------------------------------------------------

def _render_legacy_mode():
    from processing.case_notes import update_notes
    from processing.case_status_manager import update_case_status
    from processing.case_timeline import log_timeline
    from processing.chain_of_custody import log_custody

    username = st.session_state.get("username", "")
    conn = sqlite3.connect(DB_PATH)

    def _load_assigned_cases(conn, username):
        try:
            return pd.read_sql(
                "SELECT * FROM complaints WHERE assigned_username=?",
                conn,
                params=(username,),
            )
        except Exception:
            officer_name = username.split("_")[0] if "_" in username else username
            return pd.read_sql(
                "SELECT * FROM complaints WHERE lower(officer_name) LIKE ?",
                conn,
                params=(f"%{officer_name.lower()}%",),
            )

    def _display_columns(complaints):
        return [c for c in [
            "id", "victim_username", "name", "category", "risk_score", "priority", "status", "officer_name"
        ] if c in complaints.columns]

    complaints = _load_assigned_cases(conn, username)

    section_header("Assigned Cases", icon="📁")
    if complaints.empty:
        empty_state("No assigned cases found", icon="📭")
    else:
        data_table(complaints[_display_columns(complaints)])

    st.markdown("---")

    section_header("Investigation Workspace", icon="🔎")
    if not complaints.empty:
        case_id = st.selectbox("Select Case", complaints["id"])
        selected = complaints[complaints["id"] == case_id].iloc[0]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Victim", selected["name"])
        c2.metric("Category", selected["category"])
        c3.metric("Risk Score", selected["risk_score"])
        c4.metric("Status", selected["status"])

        with st.expander("View Incident Description", expanded=False):
            st.write(selected["description"])

        status = st.selectbox("Update Status", LEGACY_STATUS_OPTIONS)
        notes_val = st.text_area(
            "Investigation Notes",
            value=str(
                selected["investigation_notes"]
                if "investigation_notes" in selected and selected["investigation_notes"]
                else ""
            ),
        )

        if st.button("Save Investigation", width="stretch"):
            update_case_status(case_id, status)
            update_notes(case_id, notes_val)
            log_timeline(case_id, f"Status Changed To {status}", username)
            log_timeline(case_id, "Investigation Notes Updated", username)
            st.success("Case Updated Successfully")
            st.rerun()

    st.markdown("---")

    section_header("Evidence Viewer", icon="🗂️")
    evidence_id = st.number_input("Complaint ID", min_value=1, key="evidence_view")

    if st.button("Load Evidence", width="stretch"):
        cursor = conn.cursor()
        cursor.execute("SELECT evidence_file FROM complaints WHERE id=?", (evidence_id,))
        result = cursor.fetchone()

        if not result:
            st.error("Complaint not found")
        else:
            filepath = result[0]
            log_custody(evidence_id, "Evidence Viewed", username)
            log_timeline(evidence_id, "Evidence Viewed", username)

            st.write(f"Evidence File: {filepath}")

            if filepath and os.path.exists(filepath):
                extension = filepath.split(".")[-1].lower()
                if extension in IMAGE_EXTENSIONS:
                    st.image(filepath, width="stretch")
                else:
                    with open(filepath, "rb") as file:
                        st.download_button(
                            "Download Evidence",
                            file,
                            file_name=os.path.basename(filepath),
                        )
            else:
                st.warning("Evidence file not found")

    conn.close()
    footer()
