"""Sidebar logout control."""
import os

import streamlit as st

from processing.logout_manager import logout_user


def logout_button():
    """Render the logout button and clear the active session."""
    if st.sidebar.button("Logout", width="stretch"):
        use_api = os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")
        if use_api:
            try:
                from dashboard.api_client import get_client
                client = get_client()
                refresh = st.session_state.get("refresh_token")
                if refresh:
                    client.logout(refresh)
            except Exception:
                pass

        logout_user(st.session_state.get("username", ""))
        st.session_state.clear()
        st.rerun()
