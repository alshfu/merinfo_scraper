"""Vy: företagslista med kort, snabbsamtal direkt från kortet och CSV-export."""

import streamlit as st

from dashboard_app.config import PAGE_SIZE
from dashboard_app.formatting import (
    best_phone,
    clean_industry,
    collect_phones,
    fmt_tkr,
    has_any_phone,
    list_badges,
    tel_html,
)
from dashboard_app.queries import latest_financials, leads_info_map, search_companies
from dashboard_app.views.common import render_export_button, render_pagination


def render_quick_call(r):
    """Bästa numret som klickbar tel:-länk + popover med övriga nummer."""
    phones = collect_phones(r)
    if not phones:
        st.caption("☎️ Inget nummer")
        return
    primary = best_phone(r)
    st.markdown(tel_html(primary["number"]), unsafe_allow_html=True)
    if len(phones) > 1:
        with st.popover(f"+{len(phones) - 1} till", key=f"pop_{r['org_number']}"):
            for p in phones:
                if p["number"] == primary["number"]:
                    continue
                st.markdown(tel_html(p["number"]), unsafe_allow_html=True)
                sub = " · ".join(x for x in [p["name"], p["source"]] if x)
                if sub:
                    st.caption(sub)


def render_list(query, sort_field, sort_dir):
    results, total = search_companies(query, st.session_state.page, sort_field, sort_dir)

    top1, top2 = st.columns([3, 1])
    top1.subheader(f"Företag — {total:,}".replace(",", " ") + " träffar")
    with top2:
        render_export_button(query, sort_field, sort_dir, "foretag", key="export_list")

    if not results:
        st.warning("Inga träffar.")
        return

    info_map = leads_info_map([r["org_number"] for r in results])

    for r in results:
        with st.container(border=True):
            phone_icon = "📞" if has_any_phone(r) else ""
            badge = list_badges(info_map.get(r["org_number"]))
            _, fin = latest_financials(r.get("financials"))
            oms = fin.get("Omsättning") if fin else None
            res = fin.get("Resultat efter finansnetto") if fin else None

            c1, c2, c3 = st.columns([3, 1.4, 1])
            with c1:
                st.markdown(
                    f"**{r.get('name') or '(namnlöst)'}** {phone_icon}&nbsp;&nbsp;{badge}",
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"{r.get('org_number', '')} · "
                    f"{r.get('county') or '–'} · {r.get('company_form') or '–'}"
                )
                st.caption(
                    f"{clean_industry(r.get('industry')) or '–'}  ·  "
                    f"Oms: {fmt_tkr(oms)} · Res: {fmt_tkr(res)}"
                )
            with c2:
                render_quick_call(r)
            with c3:
                if st.button("Öppna →", key="open_" + r["org_number"],
                             width="stretch"):
                    st.session_state.selected_org = r["org_number"]
                    st.rerun()

    render_pagination(total, PAGE_SIZE)
