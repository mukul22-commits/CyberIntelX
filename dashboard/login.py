"""Authentication page: login or victim registration."""
import streamlit as st

from processing.login_manager import login_user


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

        st.markdown("</div>", unsafe_allow_html=True)
