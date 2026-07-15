"""Inloggning mot crm_db.users (bcrypt)."""

import bcrypt
import streamlit as st

from dashboard_app.db import users_col


def verify_login(username, password):
    """Returnerar användardokumentet vid korrekt lösenord, annars None."""
    user = users_col().find_one({"username": username})
    if not user or not user.get("password_hash"):
        return None
    try:
        ok = bcrypt.checkpw(password.encode("utf-8"),
                            user["password_hash"].encode("utf-8"))
    except (ValueError, TypeError):
        return None
    return user if ok else None


def require_login():
    """Visar inloggningsformulär och stoppar appen tills man är inloggad.

    Kan stängas av genom att sätta REQUIRE_LOGIN = false i .streamlit/secrets.toml.
    """
    if not st.secrets.get("REQUIRE_LOGIN", True):
        st.session_state.setdefault("auth_user", {
            "username": "gäst", "full_name": "Gäst", "role": "öppen", "_id": None})
        return
    if st.session_state.get("auth_user"):
        return

    st.title("🔐 Merinfo CRM — Logga in")
    with st.form("login_form"):
        username = st.text_input("Användarnamn")
        password = st.text_input("Lösenord", type="password")
        submitted = st.form_submit_button("Logga in", type="primary")
    if submitted:
        user = verify_login(username.strip(), password)
        if user:
            st.session_state.auth_user = {
                "username": user["username"],
                "full_name": user.get("full_name", user["username"]),
                "role": user.get("role", "user"),
                "_id": str(user["_id"]),
            }
            st.rerun()
        else:
            st.error("Fel användarnamn eller lösenord.")
    st.stop()
