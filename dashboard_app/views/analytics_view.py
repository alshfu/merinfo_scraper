"""Vy: Analys — aggregerad översikt för det aktuella filtret (inte hela databasen)."""

import plotly.graph_objects as go
import streamlit as st

from dashboard_app.config import ANALYTICS_SAMPLE_LIMIT, STATUS_COLORS
from dashboard_app.db import has_financial_backfill
from dashboard_app.formatting import clean_industry
from dashboard_app.queries import (
    count_matches,
    group_counts,
    lead_funnel_counts,
    matched_org_numbers,
    top_revenue_industries,
)

COUNT_COLOR = "#2563eb"
REVENUE_COLOR = "#0ea5e9"


def _bar(labels, values, color, value_suffix=""):
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h",
        marker_color=color,
        text=[f"{v:,.0f}{value_suffix}".replace(",", " ") for v in values],
        textposition="outside",
    ))
    fig.update_layout(
        height=max(220, 34 * len(labels)),
        margin=dict(l=0, r=10, t=10, b=10),
        yaxis=dict(autorange="reversed"),
        xaxis=dict(showgrid=True, gridcolor="rgba(128,128,128,0.15)"),
        showlegend=False,
    )
    return fig


def render_analytics(query):
    st.subheader("📊 Analys av filtrerat urval")
    st.caption("Alla diagram nedan speglar de filter som är valda i sidopanelen just nu.")

    total = count_matches(query)
    org_numbers = matched_org_numbers(query, limit=ANALYTICS_SAMPLE_LIMIT)
    st.metric("Företag i urvalet", f"{total:,}".replace(",", " "))
    if len(org_numbers) < total:
        st.caption(f"⚠️ Lead-statistiken nedan baseras på ett urval av de första "
                   f"{len(org_numbers):,} av {total:,} träffarna."
                   .replace(",", " "))

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Företag per län** (topp 15)")
        rows = group_counts(query, "county")
        if rows:
            st.plotly_chart(_bar([r["_id"] for r in rows], [r["count"] for r in rows],
                                  COUNT_COLOR), width="stretch")
        else:
            st.info("Ingen data.")
    with c2:
        st.markdown("**Företag per bransch** (topp 15)")
        rows = group_counts(query, "industry")
        if rows:
            labels = [clean_industry(r["_id"]) for r in rows]
            st.plotly_chart(_bar(labels, [r["count"] for r in rows],
                                  COUNT_COLOR), width="stretch")
        else:
            st.info("Ingen data.")

    c3, c4 = st.columns(2)
    with c3:
        st.markdown("**Företag per bolagsform**")
        rows = group_counts(query, "company_form")
        if rows:
            st.plotly_chart(_bar([r["_id"] for r in rows], [r["count"] for r in rows],
                                  COUNT_COLOR), width="stretch")
        else:
            st.info("Ingen data.")
    with c4:
        st.markdown("**Lead-status i urvalet**")
        funnel = lead_funnel_counts(tuple(org_numbers))
        if funnel:
            labels = [r["_id"] or "Okänd" for r in funnel]
            values = [r["count"] for r in funnel]
            no_lead = len(org_numbers) - sum(values)
            if no_lead > 0:
                labels.append("Ingen lead ännu")
                values.append(no_lead)
            colors = [STATUS_COLORS.get(l, "#94a3b8") for l in labels]
            fig = _bar(labels, values, COUNT_COLOR)
            fig.data[0].marker.color = colors
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Inga leads registrerade för urvalet ännu.")

    st.markdown("**Omsättning per bransch** (senaste period, topp 10)")
    if has_financial_backfill():
        rows = top_revenue_industries(query)
        if rows:
            labels = [clean_industry(r["_id"]) or "(okänd)" for r in rows]
            st.plotly_chart(_bar(labels, [r["revenue"] for r in rows],
                                  REVENUE_COLOR, value_suffix=" tkr"), width="stretch")
        else:
            st.info("Ingen ekonomisk data för urvalet.")
    else:
        st.caption("💡 Kräver att `backfill_financial_fields.py` körts en gång "
                   "(räknar fram omsättning/resultat per företag).")
