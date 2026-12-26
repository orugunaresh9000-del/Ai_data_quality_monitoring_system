import os
import sys

import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auth import authenticate, initialize_session

initialize_session()
if st.session_state["logged_in"]:
    st.switch_page("pages/uploadfile.py")

_, form_column, _ = st.columns([1, 2, 1])
with form_column:
    st.title("🛡️ AI Data Quality Monitor And Autocorrection")
    st.subheader("Login")
    st.divider()
    message = st.session_state.pop("auth_message", None)
    if message:
        getattr(st, message[0])(message[1])
    identifier = st.text_input("Username or Email")
    password = st.text_input("Password", type="password")
    if st.button("Login", type="primary", use_container_width=True):
        username = authenticate(identifier, password)
        if username:
            st.session_state["logged_in"] = True
            st.session_state["username"] = username
            st.session_state["auth_message"] = ("success", "✅ Login successful!")
            st.switch_page("pages/uploadfile.py")
        st.error("❌ Invalid username/email or password.")
    st.write("Don't have an account?")
    if st.button("Register", use_container_width=True):
        st.switch_page("pages/register.py")
