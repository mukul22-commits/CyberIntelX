"""National Cyber Threat Monitoring Center — display threat feed from backend."""
import os

import pandas as pd
import streamlit as st

from ui_components import page_header, kpi_row, data_table


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def threat_monitoring_dashboard():
    page_header("National Cyber Threat Monitoring Center", icon="🌍")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    from dashboard.api_client import APIError, get_client

    client = get_client()
    try:
        feed = client.list_threat_feed(limit=500)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return

    df = pd.DataFrame(feed) if feed else pd.DataFrame()
    if df.empty:
        st.warning("No threat feed collected yet.")
        return

    kpi_row([{"label": "Threat Articles", "value": len(df)}], cols=1)
    data_table(df)


def _render_legacy_mode():
    import sqlite3

    conn = sqlite3.connect("database/threat_monitoring.db")
    try:
        df = pd.read_sql("SELECT * FROM threat_feed", conn)
    except Exception:
        st.warning("No threat feed collected yet.")
        return
    finally:
        conn.close()

    kpi_row([{"label": "Threat Articles", "value": len(df)}], cols=1)
    data_table(df)
