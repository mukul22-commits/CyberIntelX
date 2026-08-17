"""Victim self-registration page."""
import streamlit as st

from processing.victim_registration import register_victim


def victim_registration():
    """Render the victim registration form."""
    st.subheader("📝 Victim Registration")
    st.caption("Create an account to submit and track cyber crime complaints.")

    full_name = st.text_input("Full Name", placeholder="Your full name")
    email = st.text_input("Email", placeholder="you@example.com")
    mobile = st.text_input("Mobile", placeholder="+91 98765 43210")
    username = st.text_input("Username", placeholder="Choose a username")
    password = st.text_input("Password", type="password", placeholder="Choose a password")

    if st.button("Register", width="stretch"):
        if not all([full_name, email, mobile, username, password]):
            st.error("All fields are required to register.")
            return

        result = register_victim(username, password, full_name, email, mobile)

        if "error" in result:
            st.error(result["error"])
        else:
            st.success("Registration successful. You can now log in with your username and password.")
