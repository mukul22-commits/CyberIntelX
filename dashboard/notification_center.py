"""Notification center: surfaces attention-worthy complaint states."""
import sqlite3

import pandas as pd
import streamlit as st

DB_PATH = "database/complaints.db"


def notification_center():
    """Render summary notifications from the complaints database."""
    st.subheader("🔔 Notification Center")

    try:
        conn = sqlite3.connect(DB_PATH)
        complaints = pd.read_sql("SELECT * FROM complaints", conn)
        conn.close()
    except Exception as exc:
        st.error(f"Notification Error: {exc}")
        return

    if complaints.empty:
        st.caption("No complaints registered yet.")
        return

    critical = complaints[complaints["risk_score"] >= 90]
    high = complaints[(complaints["risk_score"] >= 70) & (complaints["risk_score"] < 90)]
    pending = complaints[complaints["status"] == "Pending"]
    resolved = complaints[complaints["status"] == "Resolved"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🔴 Critical", len(critical), help="Risk score ≥ 90")
    c2.metric("🟠 High Risk", len(high), help="Risk score 70–89")
    c3.metric("🟡 Pending", len(pending))
    c4.metric("🟢 Resolved", len(resolved))

    if len(critical) > 0:
        st.error(f"🔴 {len(critical)} critical complaint(s) need immediate attention.")
    if len(pending) > 0:
        st.warning(f"🟡 {len(pending)} complaint(s) awaiting investigation.")
