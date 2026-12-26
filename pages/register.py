import os
import sys

import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auth import initialize_session, register_user

initialize_session()
if st.session_state["logged_in"]:
    st.switch_page("pages/uploadfile.py")

_, form_column, _ = st.columns([1, 2, 1])
with form_column:
    st.title("🛡️ AI Data Quality Monitor")
    st.subheader("Create your account")
    st.divider()
    username = st.text_input("Username")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    confirm_password = st.text_input("Confirm Password", type="password")
    if st.button("Register", type="primary", use_container_width=True):
        success, message_type, message = register_user(username, email, password, confirm_password)
        if success:
            st.session_state["auth_message"] = ("success", message)
            st.switch_page("pages/login.py")
        getattr(st, message_type)(message)
    st.write("Already registered?")
    if st.button("Login", use_container_width=True):
        st.switch_page("pages/login.py")
