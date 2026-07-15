"""Sidopanelens breda filterpanel."""

import datetime

import streamlit as st

from dashboard_app.config import LEAD_STATUSES, SORT_OPTIONS
from dashboard_app.db import get_filter_options, get_visited_orgs, has_financial_backfill
from dashboard_app.queries import (
    build_query,
    get_orgs_assigned_to,
    get_orgs_by_lead_status,
    get_orgs_with_notes,
    numeric_field_bounds,
)


def sidebar_filters():
    """Bygger sidopanelens filter och returnerar (query, sort_field, sort_dir)."""
    opts = get_filter_options()
    industry_map = opts["industry_map"]
    backfilled = has_financial_backfill()

    st.sidebar.header("🔎 Sök & filter")
    search = st.sidebar.text_input(
        "Sök", key="f_search",
        placeholder="Namn, org.nr, adress, telefon, ort, styrelsemedlem, SNI …",
        help="Söker samtidigt i namn, org.nr, adress, ort/kommun, telefon "
             "(företag + styrelse), styrelsemedlemmars namn, SNI-kod och bransch.",
    )

    st.sidebar.markdown("**🏭 Bransch**")
    industry_labels = st.sidebar.multiselect(
        "Bransch", list(industry_map.keys()),
        label_visibility="collapsed", key="f_industry",
        placeholder="Välj bransch …")
    industry = [industry_map[lbl] for lbl in industry_labels]

    sni = st.sidebar.text_input("SNI-kod", key="f_sni", placeholder="t.ex. 45320")

    st.sidebar.markdown("**📞 Telefon**")
    phone_choice = st.sidebar.radio(
        "Telefon", ["Alla", "Endast med telefon", "Endast utan telefon"],
        label_visibility="collapsed", key="f_phone",
    )
    phone_filter = {"Alla": None, "Endast med telefon": "with",
                    "Endast utan telefon": "without"}[phone_choice]

    st.sidebar.markdown("**🏦 Bankgiro**")
    bg_choice = st.sidebar.radio(
        "Bankgiro", ["Alla", "Endast med bankgiro", "Endast utan bankgiro"],
        label_visibility="collapsed", key="f_bankgiro",
    )
    bankgiro_filter = {"Alla": None, "Endast med bankgiro": "with",
                       "Endast utan bankgiro": "without"}[bg_choice]

    st.sidebar.markdown("**✅ Besökta**")
    visited_choice = st.sidebar.radio(
        "Besökta", ["Visa alla", "Dölj besökta", "Endast besökta"],
        label_visibility="collapsed", key="f_visited",
    )
    visited_mode = {"Visa alla": None, "Dölj besökta": "hide",
                    "Endast besökta": "only"}[visited_choice]
    visited_orgs = get_visited_orgs() if visited_mode else []

    with st.sidebar.expander("Fler filter", expanded=False):
        county = st.multiselect("Län", opts["county"], key="f_county",
                                 placeholder="Välj län …")
        municipality = st.multiselect("Kommun", opts["municipality"], key="f_municipality",
                                       placeholder="Välj kommun …")
        form = st.multiselect("Bolagsform", opts["company_form"], key="f_form",
                              placeholder="Välj bolagsform …")
        status = st.multiselect("Bolagsstatus", opts["status"], key="f_status",
                                 placeholder="Välj status …")

        c1, c2 = st.columns(2)
        f_skatt_filter = c1.radio("F-skatt", ["Alla", "Ja", "Nej"], key="f_fskatt")
        vat_filter = c2.radio("Moms-reg.", ["Alla", "Ja", "Nej"], key="f_vat")

        st.markdown("**Registrerad**")
        d1, d2 = st.columns(2)
        date_from = d1.date_input("Från", value=None, key="f_date_from",
                                   min_value=datetime.date(1900, 1, 1))
        date_to = d2.date_input("Till", value=None, key="f_date_to",
                                 min_value=datetime.date(1900, 1, 1))

        revenue_min = revenue_max = None
        result_min = result_max = None
        if backfilled:
            rev_bounds = numeric_field_bounds("latest_revenue")
            if rev_bounds and rev_bounds[0] != rev_bounds[1]:
                lo, hi = rev_bounds
                revenue_min, revenue_max = st.slider(
                    "Omsättning (tkr, senaste period)",
                    min_value=float(lo), max_value=float(hi),
                    value=(float(lo), float(hi)), key="f_revenue",
                )
                if revenue_min <= lo:
                    revenue_min = None
                if revenue_max >= hi:
                    revenue_max = None
            res_bounds = numeric_field_bounds("latest_result")
            if res_bounds and res_bounds[0] != res_bounds[1]:
                lo, hi = res_bounds
                result_min, result_max = st.slider(
                    "Resultat e. finansnetto (tkr, senaste period)",
                    min_value=float(lo), max_value=float(hi),
                    value=(float(lo), float(hi)), key="f_result",
                )
                if result_min <= lo:
                    result_min = None
                if result_max >= hi:
                    result_max = None
        else:
            st.caption("💡 Filter på omsättning/resultat kräver att "
                       "`backfill_financial_fields.py` körts en gång.")

        st.markdown("**🎯 Lead / CRM**")
        lead_status = st.multiselect("Lead-status", LEAD_STATUSES, key="f_leadstatus",
                                     placeholder="Välj lead-status …")
        user = st.session_state.get("auth_user") or {}
        assigned_only = False
        if user.get("_id"):
            assigned_only = st.checkbox("Endast tilldelade mig", key="f_assigned_only")
        notes_only = st.checkbox("Endast med anteckning", key="f_notes_only")

    lead_orgs = get_orgs_by_lead_status(tuple(sorted(lead_status))) if lead_status else []
    assigned_orgs = get_orgs_assigned_to(user.get("_id")) if assigned_only else []
    notes_orgs = get_orgs_with_notes() if notes_only else []

    sort_label = st.sidebar.selectbox(
        "↕️ Sortera efter", list(SORT_OPTIONS.keys()), key="f_sort")
    sort_field, sort_dir = SORT_OPTIONS[sort_label]

    filters = {
        "search": search, "county": county, "municipality": municipality,
        "form": form, "status": status, "industry": industry, "sni": sni,
        "phone_filter": phone_filter, "bankgiro_filter": bankgiro_filter,
        "f_skatt_filter": f_skatt_filter, "vat_filter": vat_filter,
        "date_from": date_from, "date_to": date_to,
        "revenue_min": revenue_min, "revenue_max": revenue_max,
        "result_min": result_min, "result_max": result_max,
        "visited_mode": visited_mode, "visited_orgs": visited_orgs,
        "lead_orgs_mode": "in" if lead_status else None, "lead_orgs": lead_orgs,
        "assigned_only": assigned_only, "assigned_orgs": assigned_orgs,
        "notes_only": notes_only, "notes_orgs": notes_orgs,
    }

    filt_key = (
        search, tuple(county), tuple(municipality), tuple(form), tuple(status),
        tuple(industry), sni, phone_filter, bankgiro_filter, f_skatt_filter,
        vat_filter, date_from, date_to, revenue_min, revenue_max,
        result_min, result_max, visited_mode, tuple(visited_orgs),
        tuple(lead_status), assigned_only, notes_only, sort_label,
    )
    if filt_key != st.session_state.get("last_filter"):
        st.session_state.page = 0
        st.session_state.last_filter = filt_key

    query = build_query(filters)
    return query, sort_field, sort_dir
