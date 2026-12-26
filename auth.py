"""Shared authentication, user storage, and navigation helpers."""
from __future__ import annotations

import os
import re
import sqlite3
from contextlib import closing

import bcrypt
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "users.db")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def initialize_session() -> None:
    if "logged_in" not in st.session_state:
        st.session_state["logged_in"] = False


def _connection() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def ensure_users_table() -> None:
    """Inspect and preserve the existing users table; create/migrate only if needed."""
    with closing(_connection()) as connection:
        with connection:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
            if not columns:
                connection.execute("""CREATE TABLE users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL
                )""")
            elif not {"username", "email"}.issubset(columns):
                raise RuntimeError("The existing users table must contain username and email columns.")
            elif "password" not in columns and "password_hash" not in columns:
                connection.execute("ALTER TABLE users ADD COLUMN password TEXT")


def _password_column(connection: sqlite3.Connection) -> str:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
    if "password" in columns:
        return "password"
    if "password_hash" in columns:
        return "password_hash"
    raise RuntimeError("The users table has no password storage column.")


def register_user(username: str, email: str, password: str, confirm_password: str) -> tuple[bool, str, str]:
    username, email = username.strip(), email.strip().lower()
    if not username:
        return False, "warning", "Username cannot be empty."
    if not email:
        return False, "warning", "Email cannot be empty."
    if not EMAIL_PATTERN.fullmatch(email):
        return False, "error", "Please enter a valid email address."
    if not password:
        return False, "warning", "Password cannot be empty."
    if not confirm_password:
        return False, "warning", "Confirm password cannot be empty."
    if password != confirm_password:
        return False, "error", "Password and confirm password must match."

    ensure_users_table()
    with closing(_connection()) as connection:
        with connection:
            duplicate = connection.execute(
                "SELECT 1 FROM users WHERE username = ? OR lower(email) = ? LIMIT 1",
                (username, email),
            ).fetchone()
            if duplicate:
                return False, "error", "Username or email already exists."
            password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
            password_column = _password_column(connection)
            connection.execute(
                f"INSERT INTO users (username, email, {password_column}) VALUES (?, ?, ?)",
                (username, email, password_hash),
            )
    return True, "success", "✅ Registration successful! Please log in."


def authenticate(identifier: str, password: str) -> str | None:
    identifier = identifier.strip()
    if not identifier or not password:
        return None
    ensure_users_table()
    with closing(_connection()) as connection:
        password_column = _password_column(connection)
        row = connection.execute(
            f"SELECT username, {password_column} FROM users "
            "WHERE username = ? OR lower(email) = lower(?) LIMIT 1",
            (identifier, identifier),
        ).fetchone()
    if not row or not row[1]:
        return None
    try:
        return row[0] if bcrypt.checkpw(password.encode("utf-8"), row[1].encode("utf-8")) else None
    except (ValueError, TypeError):
        return None


def require_login() -> None:
    initialize_session()
    if not st.session_state["logged_in"]:
        st.session_state["auth_message"] = ("warning", "Please log in to access that page.")
        st.switch_page("pages/login.py")


def render_sidebar() -> None:
    if not st.session_state.get("logged_in", False):
        return
    with st.sidebar:
        st.title("AI Data Quality Monitor")
        st.caption("Logged in as:")
        st.write(st.session_state.get("username", ""))
        st.divider()
        st.page_link("pages/uploadfile.py", label="Upload Dataset")
        st.page_link("pages/dashboard.py", label="Dashboard")
        st.caption("Reports and auto-correction are available in Upload Dataset.")
        st.divider()
        if st.button("Logout", use_container_width=True):
            logout()


def logout() -> None:
    st.session_state["logged_in"] = False
    st.session_state.pop("username", None)
    for key in ("uploaded_df", "corrected_df", "correction_audit", "uploaded_file_key", "dataset_name", "before_quality", "after_quality"):
        st.session_state.pop(key, None)
    st.session_state["auth_message"] = ("success", "You have been logged out.")
    st.switch_page("pages/login.py")
