"""Victim complaint submission portal."""
import os
import sqlite3
import sys
from difflib import SequenceMatcher

import streamlit as st

sys.path.append("processing")
from complaint_risk_score import calculate_risk
from processing.auto_assign_officer import auto_assign_officer
from processing.case_timeline import log_timeline
from ui_components import page_header, section_header

DB_PATH = "database/complaints.db"
EVIDENCE_FOLDER = "evidence"
ALLOWED_EXTENSIONS = ["jpg", "jpeg", "png", "pdf", "mp4"]

API_CATEGORY_MAP = {
    "Phishing": "phishing",
    "UPI Fraud": "upi_fraud",
    "Investment Scam": "investment_scam",
    "Job Scam": "job_scam",
    "Identity Theft": "identity_theft",
    "Cyber Bullying": "cyber_bullying",
    "Other": "other",
}


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def complaint_form():
    page_header(
        "Victim Complaint Portal",
        "Submit a cyber crime complaint with supporting evidence",
        icon="📝",
    )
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

    st.caption("Fields marked with * are required.")

    name = st.text_input("Full Name *", placeholder="Enter your full name")
    email = st.text_input("Email *", placeholder="you@example.com")
    phone = st.text_input("Phone Number *", placeholder="+91 98765 43210")
    state = st.text_input("State *", placeholder="e.g. Maharashtra")
    category_display = st.selectbox(
        "Complaint Category *",
        list(API_CATEGORY_MAP.keys()),
    )
    description = st.text_area(
        "Incident Description *",
        placeholder="Describe the incident in detail — include dates, amounts and any attacker contact details.",
        height=180,
    )
    uploaded_file = st.file_uploader(
        "Upload Evidence *",
        type=ALLOWED_EXTENSIONS,
        help="Supported formats: JPG, JPEG, PNG, PDF, MP4",
    )

    if st.button("Submit Complaint", width="stretch"):
        if not all([name, email, phone, state, description]):
            st.error("Please fill in all required fields before submitting.")
            return
        if uploaded_file is None:
            st.error("Please upload evidence to support your complaint.")
            return

        risk_score = calculate_risk(description)
        category_value = API_CATEGORY_MAP[category_display]

        try:
            result = client._post(
                "/public/complaints",
                json={
                    "category": category_value,
                    "description": description,
                    "incident_datetime": __import__("datetime").datetime.utcnow().isoformat(),
                    "contact_name": name,
                    "contact_phone": phone,
                    "contact_email": email,
                    "contact_consent": True,
                    "suspected_channel": state,
                },
            )
            ref_number = result["reference_number"]

            file_bytes = uploaded_file.getvalue()
            import requests as _requests
            base_url = client.base_url
            upload_url = f"{base_url}/public/complaints/{ref_number}/evidence"
            headers = {"Authorization": f"Bearer {client.access_token}"} if client.access_token else {}
            resp = _requests.post(
                upload_url,
                files={"file": (uploaded_file.name, file_bytes, uploaded_file.type)},
                headers=headers,
                timeout=30,
            )
            if resp.status_code >= 400:
                st.warning(f"Evidence upload failed: {resp.text}")

            st.success(
                f"Complaint Submitted Successfully\n\n"
                f"Reference Number: {ref_number}\n"
                f"Risk Score: {risk_score}\n"
                f"Status: Submitted"
            )

        except APIError as exc:
            st.error(f"Submission failed: {exc.detail}")


# ---------------------------------------------------------------------------
# Legacy (direct SQLite)
# ---------------------------------------------------------------------------

def _render_legacy_mode():
    def _check_duplicates(cursor, email, phone, description):
        warnings = []
        cursor.execute("SELECT id FROM complaints WHERE email=?", (email,))
        email_match = cursor.fetchone()
        if email_match:
            warnings.append(f"Same email already used — existing case ID: {email_match[0]}")
        cursor.execute("SELECT id FROM complaints WHERE phone=?", (phone,))
        phone_match = cursor.fetchone()
        if phone_match:
            warnings.append(f"Same phone number already used — existing case ID: {phone_match[0]}")
        cursor.execute("SELECT id, description FROM complaints")
        for case_id, old_desc in cursor.fetchall():
            similarity = SequenceMatcher(None, description.lower(), str(old_desc).lower()).ratio()
            if similarity > 0.80:
                warnings.append(
                    f"Possible duplicate description — existing case ID: {case_id} "
                    f"({round(similarity * 100, 2)}% similar)"
                )
                break
        return warnings

    st.caption("Fields marked with * are required.")

    name = st.text_input("Full Name *", placeholder="Enter your full name")
    email = st.text_input("Email *", placeholder="you@example.com")
    phone = st.text_input("Phone Number *", placeholder="+91 98765 43210")
    state = st.text_input("State *", placeholder="e.g. Maharashtra")
    category = st.selectbox(
        "Complaint Category *",
        ["Phishing", "UPI Fraud", "Investment Scam", "Job Scam", "Identity Theft", "Cyber Bullying", "Other"],
    )
    description = st.text_area(
        "Incident Description *",
        placeholder="Describe the incident in detail — include dates, amounts and any attacker contact details.",
        height=180,
    )
    uploaded_file = st.file_uploader(
        "Upload Evidence *",
        type=ALLOWED_EXTENSIONS,
        help="Supported formats: JPG, JPEG, PNG, PDF, MP4",
    )

    if st.button("Submit Complaint", width="stretch"):
        if not all([name, email, phone, state, description]):
            st.error("Please fill in all required fields before submitting.")
            return
        if uploaded_file is None:
            st.error("Please upload evidence to support your complaint.")
            return

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        duplicates = _check_duplicates(cursor, email, phone, description)
        for warning in duplicates:
            st.warning(f"Potential duplicate detected — {warning}")

        os.makedirs(EVIDENCE_FOLDER, exist_ok=True)
        safe_name = os.path.basename(uploaded_file.name)
        filepath = os.path.join(EVIDENCE_FOLDER, safe_name)
        with open(filepath, "wb") as f:
            f.write(uploaded_file.getbuffer())

        risk_score = calculate_risk(description)
        victim_username = st.session_state.get("username", "")

        cursor.execute(
            """INSERT INTO complaints(
                name, email, phone, state, category, description,
                evidence_file, risk_score, victim_username
            ) VALUES(?,?,?,?,?,?,?,?,?)""",
            (name, email, phone, state, category, description, filepath, risk_score, victim_username),
        )
        conn.commit()
        complaint_id = cursor.lastrowid
        conn.close()

        assignment = auto_assign_officer(complaint_id)
        log_timeline(complaint_id, "Complaint Created", victim_username)
        if assignment and assignment.get("assigned_username"):
            log_timeline(complaint_id, "Officer Assigned", assignment["assigned_username"])

        officer_name = assignment.get("officer_name", "Not Assigned") if assignment else "Not Assigned"
        st.success(
            f"Complaint Submitted Successfully\n\n"
            f"Complaint ID: {complaint_id}\n"
            f"Risk Score: {risk_score}\n"
            f"Assigned Officer: {officer_name}"
        )

        if duplicates:
            section_header("Duplicate Advisory", icon="Warning")
            st.info(
                "Your complaint was recorded despite possible duplicates. "
                "An analyst will review the case to confirm or merge records."
            )
