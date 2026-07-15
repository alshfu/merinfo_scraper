"""Vy: Ringlista — alla telefonnummer för filtrerade företag, med snabb-loggning av utfall."""

import streamlit as st

from dashboard_app.config import CALL_OUTCOMES, PAGE_SIZE
from dashboard_app.formatting import clean_industry, collect_phones, list_badges, tel_html
from dashboard_app.queries import leads_info_map, quick_log_call, search_companies
from dashboard_app.views.common import render_export_button, render_pagination


def render_call_outcome_buttons(org_number):
    """3 knappar: logga samtalsutfall direkt, utan att öppna detaljvyn."""
    cols = st.columns(len(CALL_OUTCOMES))
    for col, (key, (_, label)) in zip(cols, CALL_OUTCOMES.items()):
        with col:
            if st.button(label, key=f"call_{key}_{org_number}", width="stretch"):
                who = (st.session_state.get("auth_user") or {}).get("full_name")
                quick_log_call(org_number, key, who)
                st.cache_data.clear()
                st.toast(f"{label} — loggat ✓")
                st.rerun()


def render_ringlista(query, sort_field, sort_dir):
    """Ringlista: alla telefonnummer för de filtrerade företagen — tap-to-call."""
    results, total = search_companies(query, st.session_state.page, sort_field, sort_dir)

    top1, top2 = st.columns([3, 1])
    top1.subheader(f"📞 Ringlista — {total:,}".replace(",", " ") + " företag")
    with top2:
        render_export_button(query, sort_field, sort_dir, "ringlista", key="export_ring")
    st.caption("Tips: aktivera filtret **Endast med telefon** i sidopanelen. "
               "Tryck på ett nummer för att ringa, markera utfallet direkt efteråt.")

    if not results:
        st.warning("Inga träffar.")
        return

    info_map = leads_info_map([r["org_number"] for r in results])

    for r in results:
        phones = collect_phones(r)
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            with c1:
                badge = list_badges(info_map.get(r["org_number"]))
                st.markdown(f"**{r.get('name') or '(namnlöst)'}** {badge}",
                            unsafe_allow_html=True)
                st.caption(f"{r.get('org_number', '')} · "
                           f"{clean_industry(r.get('industry')) or '–'}")
            with c2:
                if st.button("Öppna →", key="rl_" + r["org_number"],
                             width="stretch"):
                    st.session_state.selected_org = r["org_number"]
                    st.rerun()
            if phones:
                for p in phones:
                    sub = " · ".join(x for x in [p["name"], p["source"]] if x)
                    st.markdown(
                        tel_html(p["number"])
                        + f" <span style='color:#64748b;font-size:0.85rem'>{sub}</span>",
                        unsafe_allow_html=True,
                    )
                render_call_outcome_buttons(r["org_number"])
            else:
                st.caption("Inga nummer registrerade")

    render_pagination(total, PAGE_SIZE)
