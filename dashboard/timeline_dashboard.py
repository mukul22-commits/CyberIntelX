"""Investigation Timeline — view all complaints by creation date."""
import os

import pandas as pd
import streamlit as st

from ui_components import page_header, data_table


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def timeline_dashboard():
    page_header("Investigation Timeline", icon="📅")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    from dashboard.api_client import APIError, get_client

    client = get_client()
    try:
        complaints = client.list_complaints(limit=500)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return

    df = pd.DataFrame(complaints) if complaints else pd.DataFrame()
    if df.empty:
        st.info("No complaints found.")
        return

    display_cols = [c for c in [
        "reference_number", "contact_name", "category", "status", "created_at",
    ] if c in df.columns]
    data_table(df[display_cols] if display_cols else df)


def _render_legacy_mode():
    import sqlite3

    conn = sqlite3.connect("database/complaints.db")
    complaints = pd.read_sql("SELECT id, name, created_at, status FROM complaints", conn)
    conn.close()
    data_table(complaints)
