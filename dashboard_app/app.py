"""
Merinfo CRM — professionell dashboard över företagsdata i MongoDB.

Kör med:  streamlit run dashboard.py

Databaser:
  merinfo_db.companies  — scrapad företagsdata (org.nr, ekonomi, styrelse ...)
  crm_db.users          — säljare/managers
  crm_db.leads          — bearbetning: status, historik, uppföljning
"""

import streamlit as st

from dashboard_app.auth import require_login
from dashboard_app.config import MOBILE_CSS
from dashboard_app.db import get_stats
from dashboard_app.filters_ui import sidebar_filters
from dashboard_app.views.analytics_view import render_analytics
from dashboard_app.views.detail_view import render_detail
from dashboard_app.views.list_view import render_list
from dashboard_app.views.ringlista_view import render_ringlista

st.set_page_config(
    page_title="Merinfo CRM",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main():
    st.session_state.setdefault("selected_org", None)
    st.session_state.setdefault("page", 0)

    st.markdown(MOBILE_CSS, unsafe_allow_html=True)

    require_login()

    with st.sidebar:
        u = st.session_state.auth_user
        st.markdown(f"👤 **{u['full_name']}**  ·  _{u['role']}_")
        if st.button("Logga ut"):
            st.session_state.auth_user = None
            st.rerun()
        st.divider()

    st.title("🏢 Merinfo CRM")

    try:
        stats = get_stats()
        m1, m2, m3 = st.columns(3)
        m1.metric("Företag", f"{stats['companies']:,}".replace(",", " "))
        m2.metric("Leads i arbete", stats["leads"])
        m3.metric("Användare", stats["users"])
    except Exception as e:
        st.error(f"Kunde inte ansluta till MongoDB: {e}")
        st.stop()

    st.divider()

    # Filtren byggs ALLTID (även i detaljvyn) så att widget-state består —
    # det gör att man backar tillbaka till exakt samma filtrerade lista.
    query, sort_field, sort_dir = sidebar_filters()

    if st.session_state.selected_org:
        render_detail(st.session_state.selected_org)
        return

    # Läge sparas i en egen session-nyckel (ej widget-key) så det överlever detaljvyn
    modes = ["🏢 Företag", "📞 Ringlista", "📊 Analys"]
    st.session_state.setdefault("view_mode", modes[0])
    mode = st.radio(
        "Vy", modes, index=modes.index(st.session_state.view_mode),
        horizontal=True, label_visibility="collapsed",
    )
    st.session_state.view_mode = mode
    if mode == "📞 Ringlista":
        render_ringlista(query, sort_field, sort_dir)
    elif mode == "📊 Analys":
        render_analytics(query)
    else:
        render_list(query, sort_field, sort_dir)
