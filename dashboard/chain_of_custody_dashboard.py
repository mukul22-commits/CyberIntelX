"""Chain of Custody Dashboard — API-first migration.

When MIGRATION_MODE=true, fetches custody data from the FastAPI backend.
Falls back to legacy SQLite when the API is unavailable.
"""
import os

import streamlit as st

from ui_components import page_header, section_header, data_table


def _use_api() -> bool:
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def chain_of_custody_dashboard():
    page_header("Chain Of Custody", subtitle="Secure custody trail for digital evidence.", icon="🔒")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    """Render using backend API endpoints."""
    from dashboard.api_client import APIError, get_client

    client = get_client()

    try:
        # Step 1: Get cases the user has access to
        cases = client.list_cases()
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy mode.")
        _render_legacy_mode()
        return
    except Exception as exc:
        st.error(f"Connection error: {exc}")
        return

    if not cases:
        st.info("No cases found. Custody records are scoped to evidence within cases.")
        return

    # Case selector
    case_options = {f"{c.get('reference_number', c['id'])} - {c.get('title', 'Untitled')}": c["id"] for c in cases}
    selected_case_label = st.selectbox("Select Case", options=list(case_options.keys()))
    selected_case_id = case_options[selected_case_label]

    try:
        # Step 2: Get evidence for the selected case
        evidence_list = client.list_evidence(selected_case_id)
    except APIError as exc:
        st.error(f"Failed to load evidence: {exc.detail}")
        return
    except Exception as exc:
        st.error(f"Connection error: {exc}")
        return

    if not evidence_list:
        st.info("No evidence found for this case.")
        return

    # Evidence selector
    evidence_options = {f"{e.get('evidence_number', e['id'])} - {e.get('original_filename', 'Unknown')}": e["id"] for e in evidence_list}
    selected_evidence_label = st.selectbox("Select Evidence", options=list(evidence_options.keys()))
    selected_evidence_id = evidence_options[selected_evidence_label]

    # Tabs for Custody History and Access History
    tab1, tab2 = st.tabs(["🔒 Custody History", "📋 Access History"])

    with tab1:
        try:
            custody_records = client.get_custody_history(selected_evidence_id)
        except APIError as exc:
            st.error(f"Failed to load custody history: {exc.detail}")
            custody_records = []

        if not custody_records:
            st.warning("No custody records found for this evidence.")
        else:
            section_header("Custody Chain", icon="🔒")
            # Transform for display
            display_data = []
            for record in custody_records:
                display_data.append({
                    "Custody #": record.get("custody_number"),
                    "From": record.get("from_user_id", "—"),
                    "To": record.get("to_user_id", "—"),
                    "Transferred": record.get("transferred_at", "—"),
                    "Received": record.get("received_at", "Pending"),
                    "Reason": record.get("reason", "—"),
                })
            data_table(display_data)

    with tab2:
        try:
            access_records = client.get_access_history(selected_evidence_id)
        except APIError as exc:
            st.error(f"Failed to load access history: {exc.detail}")
            access_records = []

        if not access_records:
            st.warning("No access records found for this evidence.")
        else:
            section_header("Access Log", icon="📋")
            display_data = []
            for record in access_records:
                display_data.append({
                    "Action": record.get("action", "—"),
                    "Result": record.get("result", "—"),
                    "User": record.get("user_id", "—"),
                    "Timestamp": record.get("accessed_at", "—"),
                    "Reason": record.get("reason", "—"),
                    "IP": record.get("ip_address", "—"),
                })
            data_table(display_data)


def _render_legacy_mode():
    """Render using legacy SQLite (global custody_log table)."""
    import sqlite3
    import pandas as pd

    conn = sqlite3.connect("database/chain_of_custody.db")

    try:
        df = pd.read_sql(
            """
            SELECT
                case_id,
                action,
                officer,
                timestamp
            FROM custody_log
            ORDER BY id DESC
            """,
            conn,
        )

        if len(df) == 0:
            st.warning("No custody records found")
        else:
            section_header("Custody Log (Legacy)", icon="🔒")
            data_table(df)

    except Exception as e:
        st.error(str(e))

    finally:
        conn.close()