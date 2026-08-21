"""Authentication page: login or victim registration.

Supports two modes:
  - API mode (MIGRATION_MODE=True): authenticates via FastAPI backend JWT.
  - Direct mode (default): authenticates via SQLite users.db (legacy).

Set MIGRATION_MODE=true in .env or environment to enable API auth.
"""
import os

import streamlit as st

from processing.login_manager import login_user


def _migration_mode() -> bool:
    return os.environ.get("MIGRATION_MODE", "false").lower() in ("true", "1", "yes")


def login_page():
    """Render the login / registration gate for the platform."""
    _, col, _ = st.columns([1, 1.4, 1])

    with col:
        st.markdown(
            """
            <div class="ui-login-card">
                <div class="ui-login-icon">🛡️</div>
                <div class="ui-login-title">Cyber Intelligence Command Center</div>
                <div class="ui-login-subtitle">
                    Cyber Crime Intelligence &amp; Investigation Platform
                </div>
            """,
            unsafe_allow_html=True,
        )

        menu = st.radio(
            "Select",
            ["Login", "Register as Victim"],
            horizontal=True,
            label_visibility="collapsed",
        )

        if menu == "Register as Victim":
            from dashboard.victim_registration import victim_registration

            victim_registration()
        else:
            _render_login_form()

        st.markdown("</div>", unsafe_allow_html=True)


def _render_login_form():
    use_api = _migration_mode()

    if use_api:
        _api_login_form()
    else:
        _direct_login_form()


def _api_login_form():
    """Login via the FastAPI backend (JWT)."""
    from dashboard.api_client import api_login, is_api_available

    # Optional: pre-check if backend is reachable
    if "api_checked" not in st.session_state:
        st.session_state["api_checked"] = True
        if not is_api_available():
            st.warning("Backend API not reachable. Falling back to direct login.")
            _direct_login_form()
            return

    username = st.text_input(
        "Email", placeholder="you@example.com", autocomplete="email"
    )
    password = st.text_input(
        "Password", type="password", placeholder="Enter your password", autocomplete="current-password"
    )

    if st.button("Login", width="stretch"):
        if not username or not password:
            st.error("Please enter both email and password.")
        else:
            try:
                data = api_login(username, password)
                user_info = data.get("user", {})
                role = user_info.get("role", "officer")
                st.session_state["logged_in"] = True
                st.session_state["username"] = user_info.get("email", username)
                st.session_state["role"] = role.capitalize() if role else "Officer"
                st.session_state.pop("page", None)
                st.session_state.pop("api_checked", None)
                st.rerun()
            except Exception as exc:
                st.error(f"Login failed: {exc}")


def _direct_login_form():
    """Legacy login via SQLite users.db."""
    username = st.text_input(
        "Username", placeholder="Enter your username", autocomplete="username"
    )
    password = st.text_input(
        "Password", type="password", placeholder="Enter your password", autocomplete="current-password"
    )

    if st.button("Login", width="stretch"):
        if not username or not password:
            st.error("Please enter both username and password.")
        else:
            role = login_user(username, password)
            if role:
                st.session_state["logged_in"] = True
                st.session_state["username"] = username
                st.session_state["role"] = role
                st.session_state.pop("page", None)
                st.rerun()
            else:
                st.error("Invalid credentials. Please try again.")
