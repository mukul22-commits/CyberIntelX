"""Officer work portal: assigned cases, investigations and evidence."""
import os
import sqlite3

import pandas as pd
import streamlit as st

from processing.case_notes import update_notes
from processing.case_status_manager import update_case_status
from processing.case_timeline import log_timeline
from processing.chain_of_custody import log_custody
from ui_components import data_table, empty_state, footer, page_header, section_header

DB_PATH = "database/complaints.db"
STATUS_OPTIONS = [
    "Pending",
    "Under Investigation",
    "Evidence Review",
    "Escalated",
    "Resolved",
    "Closed",
]
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}


def _load_assigned_cases(conn, username):
    """Load cases assigned to the logged-in officer, with a legacy fallback."""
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


def officer_portal():
    """Render the officer portal."""
    page_header("Officer Portal", "Investigation workspace for assigned cases", icon="👮")

    username = st.session_state.get("username", "")
    conn = sqlite3.connect(DB_PATH)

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

        status = st.selectbox("Update Status", STATUS_OPTIONS)
        notes = st.text_area(
            "Investigation Notes",
            value=str(
                selected["investigation_notes"]
                if "investigation_notes" in selected and selected["investigation_notes"]
                else ""
            ),
        )

        if st.button("Save Investigation", width="stretch"):
            update_case_status(case_id, status)
            update_notes(case_id, notes)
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
