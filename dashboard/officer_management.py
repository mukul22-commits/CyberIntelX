import os

import pandas as pd
import streamlit as st

from ui_components import page_header


def _use_api():
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def officer_management():
    page_header("Officer Management", icon="👮")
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

    st.subheader("Add Officer Account")
    with st.form("add_officer_form"):
        email = st.text_input("Email")
        full_name = st.text_input("Full Name")
        password = st.text_input("Password", type="password")
        role = st.selectbox("Role", ["officer", "investigator", "analyst", "supervisor"])
        submitted = st.form_submit_button("Create Account")
        if submitted:
            if not email or not full_name or not password:
                st.error("All fields are required")
            elif len(password) < 8:
                st.error("Password must be at least 8 characters")
            else:
                try:
                    client.create_user({
                        "email": email,
                        "full_name": full_name,
                        "password": password,
                        "role": role,
                    })
                    st.success(f"Account created for {full_name}")
                    st.rerun()
                except APIError as exc:
                    st.error(f"Failed: {exc.detail}")

    st.markdown("---")
    st.subheader("Active Officers")

    try:
        officers = client.list_officers()
    except APIError as exc:
        st.warning(f"API unavailable ({exc.detail}). Falling back to legacy.")
        _render_legacy_mode()
        return

    if not officers:
        st.info("No officers found. Create one above.")
    else:
        df = pd.DataFrame(officers)
        display_cols = [c for c in ["id", "full_name", "email", "role", "is_active"] if c in df.columns]
        st.dataframe(df[display_cols] if display_cols else df, use_container_width=True)


# ---------------------------------------------------------------------------
# Legacy (direct SQLite)
# ---------------------------------------------------------------------------

def _render_legacy_mode():
    import sqlite3

    conn = sqlite3.connect("database/officers.db")
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS officers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE
    )
    """)
    conn.commit()

    officer_name = st.text_input("Officer Name")

    if st.button("Add Officer"):
        try:
            cursor.execute("INSERT INTO officers(name) VALUES(?)", (officer_name,))
            conn.commit()
            st.success("Officer Added")
        except Exception:
            st.warning("Officer Already Exists")

    officers = pd.read_sql("SELECT * FROM officers", conn)
    st.dataframe(officers)
    conn.close()
