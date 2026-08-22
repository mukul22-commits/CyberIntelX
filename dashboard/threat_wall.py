"""National Threat Wall — top threat intelligence entries."""
import os

import pandas as pd
import streamlit as st

from ui_components import page_header, kpi_row, data_table


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def threat_wall():
    page_header("National Threat Wall", icon="🚨")

    if _use_api():
        _render_api_mode()
    else:
        _render_legacy_mode()


def _render_api_mode():
    from dashboard.api_client import APIError, get_client

    client = get_client()
    try:
        events = client.list_intel_events(limit=50)
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return

    df = pd.DataFrame(events) if events else pd.DataFrame()
    if df.empty:
        st.info("No threat data available.")
        return

    if "threat_score" in df.columns:
        ts = pd.to_numeric(df["threat_score"], errors="coerce").fillna(0)
        critical = int((ts >= 80).sum())
        high = int(((ts >= 50) & (ts < 80)).sum())
        medium = int(((ts >= 20) & (ts < 50)).sum())
    else:
        critical = high = medium = 0

    kpi_row([
        {"label": "Critical Threats", "value": critical, "tone": "danger"},
        {"label": "High Threats", "value": high, "tone": "warn"},
        {"label": "Medium Threats", "value": medium, "tone": "info"},
    ], cols=3)

    st.markdown("---")
    data_table(df)


def _render_legacy_mode():
    import sqlite3

    conn = sqlite3.connect("database/cybercrime.db")
    df = pd.read_sql(
        "SELECT source, title, threat_score, sentiment FROM intelligence_data ORDER BY threat_score DESC LIMIT 50",
        conn,
    )
    conn.close()

    critical = len(df[df["threat_score"] >= 80])
    high = len(df[(df["threat_score"] >= 50) & (df["threat_score"] < 80)])
    medium = len(df[(df["threat_score"] >= 20) & (df["threat_score"] < 50)])

    kpi_row([
        {"label": "Critical Threats", "value": critical, "tone": "danger"},
        {"label": "High Threats", "value": high, "tone": "warn"},
        {"label": "Medium Threats", "value": medium, "tone": "info"},
    ], cols=3)

    st.markdown("---")
    data_table(df)
