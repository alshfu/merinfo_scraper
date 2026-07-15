"""Delad UI-logik för listvyerna (paginering, CSV-export)."""

import pandas as pd
import streamlit as st

from dashboard_app.config import EXPORT_LIMIT
from dashboard_app.queries import export_query_rows


def render_pagination(total, page_size):
    pages = max(1, (total + page_size - 1) // page_size)
    pc1, pc2, pc3 = st.columns([1, 2, 1])
    with pc1:
        if st.session_state.page > 0 and st.button("◀ Föregående"):
            st.session_state.page -= 1
            st.rerun()
    with pc2:
        st.markdown(
            f"<div style='text-align:center'>Sida {st.session_state.page + 1} / {pages}</div>",
            unsafe_allow_html=True,
        )
    with pc3:
        if st.session_state.page < pages - 1 and st.button("Nästa ▶"):
            st.session_state.page += 1
            st.rerun()


def render_export_button(query, sort_field, sort_dir, filename_prefix, key):
    """CSV-export av HELA det filtrerade urvalet (ej bara aktuell sida)."""
    rows, total = export_query_rows(query, sort_field, sort_dir, EXPORT_LIMIT)
    if not rows:
        return
    df = pd.DataFrame(rows)
    csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
    label = f"📥 Exportera CSV ({len(rows)} rader)"
    st.download_button(
        label, data=csv_bytes, file_name=f"{filename_prefix}_{len(rows)}.csv",
        mime="text/csv", key=key,
    )
    if total > len(rows):
        st.caption(f"⚠️ Exporten visar de första {len(rows)} av {total:,} "
                   "träffar (gräns för prestanda).".replace(",", " "))
