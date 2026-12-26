import streamlit as st

from auth import initialize_session

st.set_page_config(page_title="AI Data Quality Monitor And AutoCorrection Tool", layout="wide")
initialize_session()

# Navigation is intentionally hidden. The authenticated sidebar in auth.py is
# the only visible protected navigation, while retaining both auth routes lets
# logout and direct-page redirects use st.switch_page safely.
logged_in = st.session_state["logged_in"]
pages = [
    st.Page("pages/register.py", title="Registration", icon="📝", default=not logged_in),
    st.Page("pages/login.py", title="Login", icon="🔐"),
    st.Page("pages/uploadfile.py", title="Upload Dataset", icon="📤", default=logged_in),
    st.Page("pages/dashboard.py", title="Dashboard", icon="📊"),
]

st.navigation(pages, position="hidden").run()
