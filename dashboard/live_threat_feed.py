"""Live Threat Intelligence Feed — latest intel events."""
import os

import pandas as pd
import streamlit as st

from ui_components import section_header, data_table


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def live_threat_feed():
    section_header("Live Threat Intelligence Feed", icon="🌍")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    from dashboard.api_client import APIError, get_client

    client = get_client()
    try:
        events = client.list_intel_events(limit=10)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return

    df = pd.DataFrame(events) if events else pd.DataFrame()
    if df.empty:
        st.warning("No intelligence feed available.")
        return

    display_cols = [c for c in ["source", "title", "threat_score", "sentiment"] if c in df.columns]
    data_table(df[display_cols] if display_cols else df)


def _render_legacy_mode():
    import sqlite3

    try:
        conn = sqlite3.connect("database/cybercrime.db")
        df = pd.read_sql(
            "SELECT source, title, threat_score FROM intelligence_data ORDER BY rowid DESC LIMIT 10",
            conn,
        )
        conn.close()
        data_table(df)
    except Exception:
        st.warning("No intelligence feed available.")
