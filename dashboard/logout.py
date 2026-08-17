"""Sidebar logout control."""
import streamlit as st

from processing.logout_manager import logout_user


def logout_button():
    """Render the logout button and clear the active session."""
    if st.sidebar.button("🚪 Logout", width="stretch"):
        logout_user(st.session_state.get("username", ""))
        st.session_state.clear()
        st.rerun()
