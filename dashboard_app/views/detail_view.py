"""Detaljvy för ett företag: översikt, telefon, ekonomi, styrelse, CRM/lead."""

import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from bson import ObjectId

from dashboard_app.config import ACTION_TYPES, LEAD_STATUSES
from dashboard_app.db import companies_col, get_users_map, leads_col
from dashboard_app.formatting import (
    collect_phones,
    parse_sv_number,
    status_badge,
    tel_html,
    visited_label,
)
from dashboard_app.queries import get_lead, latest_financials, save_notes, set_visited


def render_overview(doc):
    st.markdown(f"### {doc.get('name') or '(namnlöst)'}")
    cols = st.columns([1, 1, 1, 1])
    cols[0].metric("Org.nummer", doc.get("org_number") or "–")
    cols[1].metric("Bolagsform", doc.get("company_form") or "–")
    cols[2].metric("Län", doc.get("county") or "–")
    cols[3].metric("Kommun", doc.get("municipality") or "–")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Status:** " + (doc.get("status") or "–"))
        st.markdown("**Bransch:** " + (doc.get("industry") or "–"))
        st.markdown("**Registrerad:** " + (doc.get("registered_date") or "–"))
        st.markdown("**F-skatt:** " + (doc.get("f_skatt") or "–")
                    + "   ·   **Moms:** " + (doc.get("vat_registered") or "–"))
    with c2:
        st.markdown("**Adress:** " + (doc.get("address") or "–"))
        st.markdown("**Telefon:** " + (doc.get("phone") or "–"))
        st.markdown("**Bankgiro:** " + (doc.get("bankgiro") or "–"))
        if doc.get("url"):
            st.markdown(f"[🔗 Merinfo-profil]({doc['url']})")

    if doc.get("description"):
        st.info("📝 " + doc["description"])
    if doc.get("signatory_rules"):
        st.caption("Firmateckning: " + doc["signatory_rules"])
    sni = doc.get("sni_codes") or []
    if sni:
        st.markdown("**SNI-koder:** " + " · ".join(sni))


def render_financials(doc):
    financials = doc.get("financials") or {}
    if not financials:
        st.info("Ingen ekonomisk data.")
        return

    periods = sorted(financials.keys())
    rows = []
    for p in periods:
        row = {"Period": p}
        for k, v in financials[p].items():
            row[k] = parse_sv_number(v)
        rows.append(row)
    df = pd.DataFrame(rows).set_index("Period")

    # Diagram: omsättning + resultat
    oms_key = next((c for c in df.columns if "msättning" in c), None)
    res_key = next((c for c in df.columns if "esultat" in c), None)
    if oms_key or res_key:
        fig = go.Figure()
        if oms_key:
            fig.add_bar(x=df.index, y=df[oms_key], name="Omsättning (tkr)",
                        marker_color="#2563eb")
        if res_key:
            fig.add_trace(go.Scatter(
                x=df.index, y=df[res_key], name="Resultat e. finansnetto (tkr)",
                mode="lines+markers", marker_color="#16a34a", yaxis="y2",
            ))
        fig.update_layout(
            height=340, margin=dict(l=0, r=0, t=20, b=0),
            legend=dict(orientation="h", y=1.15),
            yaxis=dict(title="Omsättning"),
            yaxis2=dict(title="Resultat", overlaying="y", side="right"),
        )
        st.plotly_chart(fig, width="stretch")

    st.markdown("**Nyckeltal per period**")
    st.dataframe(df.T, width="stretch")

    kf = doc.get("key_figures") or {}
    if kf:
        st.markdown("**Key figures**")
        kf_rows = []
        for p in sorted(kf.keys()):
            r = {"Period": p}
            r.update(kf[p])
            kf_rows.append(r)
        st.dataframe(pd.DataFrame(kf_rows).set_index("Period").T,
                     width="stretch")


def render_board(doc):
    members = doc.get("board_members") or []
    if not members:
        st.info("Inga styrelsemedlemmar registrerade.")
        return
    st.caption(f"{len(members)} personer")
    for m in members:
        pd_ = m.get("personal_data") or {}
        header = f"👤 {m.get('name') or '(namnlös)'}"
        if m.get("roles"):
            header += f"  ·  {m['roles']}"
        if m.get("age"):
            header += f"  ·  {m['age']} år"
        with st.expander(header):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Roll:** " + (m.get("roles") or "–"))
                st.markdown("**Tillsatt:** " + (m.get("appointed_date") or "–"))
                st.markdown("**Ort:** " + (pd_.get("city") or m.get("city") or "–"))
                st.markdown("**Adress:** " + (pd_.get("address") or "–"))
                st.markdown("**Civilstånd:** " + (pd_.get("civil_status") or "–"))
            with c2:
                phones = pd_.get("phones") or []
                if phones:
                    st.markdown("**Telefon:**")
                    for p in phones:
                        num = p.get("number") if isinstance(p, dict) else p
                        st.markdown(tel_html(num), unsafe_allow_html=True)
                else:
                    st.markdown("**Telefon:** –")
                vehicles = pd_.get("vehicles") or []
                if vehicles:
                    st.markdown("**Fordon:**")
                    for v in vehicles:
                        st.markdown(f"- 🚗 {v}")
                else:
                    st.markdown("**Fordon:** –")
            url = pd_.get("url") or m.get("profile_url")
            if url:
                st.markdown(f"[🔗 Personprofil]({url})")


def render_phones(doc):
    """Alla telefonnummer kopplade till företaget — tap-to-call på mobil."""
    phones = collect_phones(doc)
    if not phones:
        st.info("Inga telefonnummer hittades för detta företag.")
        return
    st.caption(f"{len(phones)} nummer — tryck på ett nummer för att ringa 📱")
    for p in phones:
        with st.container(border=True):
            st.markdown(tel_html(p["number"], size="1.4rem"), unsafe_allow_html=True)
            sub = " · ".join(x for x in [p["name"], p["source"], p["meta"]] if x)
            if sub:
                st.caption(sub)


def render_lead(doc):
    org = doc["org_number"]
    lead = get_lead(org)
    users_map = get_users_map()
    user_ids = list(users_map.keys())

    if lead:
        st.markdown("**Nuvarande status:** " + status_badge(lead.get("status", "NEW")),
                    unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        assigned = str(lead.get("assigned_to")) if lead.get("assigned_to") else None
        c1.markdown("**Tilldelad:** " + (users_map.get(assigned, "–")))
        nf = lead.get("next_follow_up")
        c2.markdown("**Nästa uppföljning:** "
                    + (nf.strftime("%Y-%m-%d") if isinstance(nf, datetime.datetime) else "–"))

        st.markdown("#### 📜 Historik")
        for h in reversed(lead.get("history", [])):
            d = h.get("date")
            when = d.strftime("%Y-%m-%d %H:%M") if isinstance(d, datetime.datetime) else "?"
            line = f"**{when}** · `{h.get('action', '')}` — {h.get('details', '')}"
            st.markdown(line)
            if h.get("note"):
                st.caption("💬 " + h["note"])
            if h.get("new_status"):
                st.caption("→ status: " + h["new_status"])
    else:
        st.info("Detta företag är ännu inte i CRM:et. Skapa en lead nedan.")

    st.markdown("#### ➕ Registrera aktivitet")
    with st.form(f"lead_form_{org}", clear_on_submit=True):
        cc1, cc2 = st.columns(2)
        action = cc1.selectbox("Typ", ACTION_TYPES)
        cur_status = lead.get("status") if lead else "NEW"
        new_status = cc2.selectbox(
            "Ny status", LEAD_STATUSES,
            index=LEAD_STATUSES.index(cur_status) if cur_status in LEAD_STATUSES else 0,
        )
        cc3, cc4 = st.columns(2)
        assign_default = 0
        if lead and str(lead.get("assigned_to")) in user_ids:
            assign_default = user_ids.index(str(lead.get("assigned_to")))
        assign_to = cc3.selectbox(
            "Tilldela", user_ids, index=assign_default if user_ids else 0,
            format_func=lambda x: users_map.get(x, x),
        ) if user_ids else None
        follow_up = cc4.date_input(
            "Nästa uppföljning",
            value=(lead.get("next_follow_up").date()
                   if lead and isinstance(lead.get("next_follow_up"), datetime.datetime)
                   else datetime.date.today() + datetime.timedelta(days=7)),
        )
        details = st.text_input("Detaljer", placeholder="Kort beskrivning av vad som hände")
        note = st.text_area("Anteckning", placeholder="Fri anteckning ...")
        submitted = st.form_submit_button("💾 Spara", type="primary")

    if submitted:
        now = datetime.datetime.utcnow()
        entry = {"date": now, "action": action,
                 "details": details or f"{action}", "note": note,
                 "new_status": new_status}
        set_fields = {
            "status": new_status,
            "next_follow_up": datetime.datetime.combine(follow_up, datetime.time()),
        }
        if assign_to:
            set_fields["assigned_to"] = ObjectId(assign_to)
        leads_col().update_one(
            {"org_number": org},
            {
                "$set": set_fields,
                "$push": {"history": entry},
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
        )
        st.success("Sparat!")
        st.cache_data.clear()
        st.rerun()


def render_detail(org_number):
    doc = companies_col().find_one({"org_number": org_number})
    if not doc:
        if st.button("← Tillbaka till listan"):
            st.session_state.selected_org = None
            st.rerun()
        st.error("Företaget hittades inte.")
        return

    lead = get_lead(org_number)
    visited = bool(lead and lead.get("visited"))

    # Åtgärdsrad: tillbaka (till samma filtrerade lista) + markera besökt
    a1, a2 = st.columns(2)
    with a1:
        if st.button("← Tillbaka till listan", width="stretch"):
            st.session_state.selected_org = None
            st.rerun()
    with a2:
        if visited:
            if st.button("✓ Besökt — ångra", width="stretch"):
                set_visited(org_number, False)
                st.cache_data.clear()
                st.rerun()
        else:
            if st.button("📍 Markera som besökt", width="stretch", type="primary"):
                who = (st.session_state.get("auth_user") or {}).get("full_name")
                set_visited(org_number, True, who)
                st.cache_data.clear()
                st.rerun()

    st.markdown(f"## {doc.get('name') or '(namnlöst)'}")
    header_badges = []
    if visited:
        header_badges.append(visited_label(
            lead.get("visited_by") if lead else None,
            lead.get("visited_at") if lead else None))
    if lead and lead.get("status"):
        header_badges.append(status_badge(lead["status"]))
    if header_badges:
        st.markdown(" · ".join(header_badges), unsafe_allow_html=True)

    # Prominent anteckningsruta — så man vet att man haft kontakt
    with st.container(border=True):
        st.markdown("**📝 Viktiga anteckningar**")
        nk = f"notes_{org_number}"
        if nk not in st.session_state:
            st.session_state[nk] = (lead.get("notes") if lead else "") or ""
        st.text_area(
            "Anteckningar", key=nk, label_visibility="collapsed", height=100,
            placeholder="T.ex. 'Ringde 3/7, VD Anna intresserad, återkom nästa vecka'",
        )
        if st.button("💾 Spara anteckning", key=f"savenote_{org_number}"):
            save_notes(org_number, st.session_state[nk])
            st.cache_data.clear()
            st.toast("Anteckning sparad ✓")
            st.rerun()

    tabs = st.tabs(["🏢 Översikt", "📞 Telefonnummer", "📊 Ekonomi",
                    "👥 Styrelse & personer", "🎯 Lead / CRM"])
    with tabs[0]:
        render_overview(doc)
    with tabs[1]:
        render_phones(doc)
    with tabs[2]:
        render_financials(doc)
    with tabs[3]:
        render_board(doc)
    with tabs[4]:
        render_lead(doc)
