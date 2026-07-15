"""Mongo-frågor: filterbygge, sökning, export, CRM-uppdateringar."""

import datetime
import re

import streamlit as st
from bson import ObjectId

from dashboard_app.config import CALL_OUTCOMES, EXPORT_LIMIT, PAGE_SIZE, PHONE_OR
from dashboard_app.db import companies_col, leads_col
from dashboard_app.formatting import clean_industry, collect_phones, parse_sv_number

# ─────────────────────────────────────────────────────────────────────────────
#  Filterbygge — brett: fritextsök över många fält + smala fält-filter
# ─────────────────────────────────────────────────────────────────────────────
GLOBAL_SEARCH_FIELDS = [
    "name", "org_number", "address", "municipality", "county",
    "phone", "all_phones.number",
    "board_members.name", "board_members.personal_data.phones.number",
    "sni_codes", "industry",
]


def build_query(f):
    """f: dict med filtervärden (se filters_ui.sidebar_filters). Returnerar Mongo-query."""
    conds = []

    search = (f.get("search") or "").strip()
    if search:
        s = re.escape(search)
        conds.append({"$or": [{field: {"$regex": s, "$options": "i"}}
                               for field in GLOBAL_SEARCH_FIELDS]})

    if f.get("county"):
        conds.append({"county": {"$in": f["county"]}})
    if f.get("municipality"):
        conds.append({"municipality": {"$in": f["municipality"]}})
    if f.get("form"):
        conds.append({"company_form": {"$in": f["form"]}})
    if f.get("status"):
        conds.append({"status": {"$in": f["status"]}})
    if f.get("industry"):
        conds.append({"industry": {"$in": f["industry"]}})
    if f.get("sni"):
        conds.append({"sni_codes": {"$regex": re.escape(f["sni"].strip()), "$options": "i"}})

    phone_filter = f.get("phone_filter")
    if phone_filter == "with":
        conds.append(PHONE_OR)
    elif phone_filter == "without":
        conds.append({"$nor": [PHONE_OR]})

    bg_filter = f.get("bankgiro_filter")
    if bg_filter == "with":
        conds.append({"bankgiro": {"$nin": ["", None]}})
    elif bg_filter == "without":
        conds.append({"bankgiro": {"$in": ["", None]}})

    if f.get("f_skatt_filter") in ("Ja", "Nej"):
        conds.append({"f_skatt": f["f_skatt_filter"]})
    if f.get("vat_filter") in ("Ja", "Nej"):
        conds.append({"vat_registered": f["vat_filter"]})

    if f.get("date_from"):
        conds.append({"registered_date": {"$gte": f["date_from"].isoformat()}})
    if f.get("date_to"):
        conds.append({"registered_date": {"$lte": f["date_to"].isoformat()}})

    if f.get("revenue_min") is not None:
        conds.append({"latest_revenue": {"$gte": f["revenue_min"]}})
    if f.get("revenue_max") is not None:
        conds.append({"latest_revenue": {"$lte": f["revenue_max"]}})
    if f.get("result_min") is not None:
        conds.append({"latest_result": {"$gte": f["result_min"]}})
    if f.get("result_max") is not None:
        conds.append({"latest_result": {"$lte": f["result_max"]}})

    visited_mode = f.get("visited_mode")
    if visited_mode == "hide":
        conds.append({"org_number": {"$nin": f.get("visited_orgs") or []}})
    elif visited_mode == "only":
        conds.append({"org_number": {"$in": f.get("visited_orgs") or []}})

    if f.get("lead_orgs_mode") == "in":
        conds.append({"org_number": {"$in": f.get("lead_orgs") or []}})

    if f.get("assigned_only"):
        conds.append({"org_number": {"$in": f.get("assigned_orgs") or []}})

    if f.get("notes_only"):
        conds.append({"org_number": {"$in": f.get("notes_orgs") or []}})

    if not conds:
        return {}
    if len(conds) == 1:
        return conds[0]
    return {"$and": conds}


# ─────────────────────────────────────────────────────────────────────────────
#  Listning / export
# ─────────────────────────────────────────────────────────────────────────────
LIST_PROJECTION = {
    "org_number": 1, "name": 1, "county": 1, "municipality": 1,
    "company_form": 1, "status": 1, "industry": 1, "financials": 1,
    "phone": 1, "all_phones": 1, "board_members.name": 1,
    "board_members.personal_data.phones": 1,
}

EXPORT_PROJECTION = {
    **LIST_PROJECTION,
    "address": 1, "bankgiro": 1, "registered_date": 1,
}


@st.cache_data(ttl=30)
def search_companies(query, page, sort_field, sort_dir):
    col = companies_col()
    total = col.count_documents(query)
    cursor = (
        col.find(query, LIST_PROJECTION)
        .sort(sort_field, sort_dir)
        .skip(page * PAGE_SIZE)
        .limit(PAGE_SIZE)
    )
    return list(cursor), total


@st.cache_data(ttl=30)
def export_query_rows(query, sort_field, sort_dir, limit=EXPORT_LIMIT):
    """Rader för CSV-export, oberoende av paginering. Returnerar (rows, total)."""
    col = companies_col()
    total = col.count_documents(query)
    cursor = col.find(query, EXPORT_PROJECTION).sort(sort_field, sort_dir).limit(limit)
    rows = []
    for d in cursor:
        phones = collect_phones(d)
        _, fin = latest_financials(d.get("financials"))
        rows.append({
            "Org.nummer": d.get("org_number", ""),
            "Namn": d.get("name", ""),
            "Telefon": "; ".join(p["number"] for p in phones),
            "Adress": d.get("address", ""),
            "Län": d.get("county", ""),
            "Kommun": d.get("municipality", ""),
            "Bransch": clean_industry(d.get("industry")) or "",
            "Bolagsform": d.get("company_form", ""),
            "Status": d.get("status", ""),
            "Omsättning (tkr)": parse_sv_number(fin.get("Omsättning")) if fin else None,
            "Resultat (tkr)": parse_sv_number(fin.get("Resultat efter finansnetto")) if fin else None,
            "Bankgiro": d.get("bankgiro", ""),
            "Registrerad": d.get("registered_date", ""),
        })
    return rows, total


def latest_financials(financials):
    """Bästa periodens ekonomi -> (period, dict).

    Föredrar den senaste perioden med faktisk omsättning (>0) framför en
    nyare period som råkar visa 0 — annars ser bolag med reell historisk
    omsättning ut att sakna intäkt bara för att senaste bokslutet var
    svagt/vilande, vilket gjorde omsättningsfiltret missvisande.
    """
    if not financials:
        return None, {}
    periods_newest_first = sorted(financials.keys(), reverse=True)
    for period in periods_newest_first:
        if parse_sv_number(financials[period].get("Omsättning")):
            return period, financials[period]
    latest = periods_newest_first[0]
    return latest, financials[latest]


# ─────────────────────────────────────────────────────────────────────────────
#  Leads / CRM
# ─────────────────────────────────────────────────────────────────────────────
def get_lead(org_number):
    return leads_col().find_one({"org_number": org_number})


def leads_info_map(org_numbers):
    """{org_number: {status, visited, visited_by, visited_at, has_note}}."""
    out = {}
    for l in leads_col().find(
        {"org_number": {"$in": org_numbers}},
        {"org_number": 1, "status": 1, "visited": 1, "visited_by": 1,
         "visited_at": 1, "notes": 1},
    ):
        out[l["org_number"]] = {
            "status": l.get("status"),
            "visited": bool(l.get("visited")),
            "visited_by": l.get("visited_by"),
            "visited_at": l.get("visited_at"),
            "has_note": bool((l.get("notes") or "").strip()),
        }
    return out


@st.cache_data(ttl=30)
def get_orgs_by_lead_status(statuses):
    if not statuses:
        return []
    return [l["org_number"] for l in
            leads_col().find({"status": {"$in": list(statuses)}}, {"org_number": 1})]


@st.cache_data(ttl=30)
def get_orgs_assigned_to(user_id):
    if not user_id:
        return []
    return [l["org_number"] for l in
            leads_col().find({"assigned_to": ObjectId(user_id)}, {"org_number": 1})]


@st.cache_data(ttl=30)
def get_orgs_with_notes():
    return [l["org_number"] for l in
            leads_col().find({"notes": {"$regex": r"\S"}}, {"org_number": 1})]


def set_visited(org_number, visited, visited_by=None):
    now = datetime.datetime.utcnow()
    update = {"$set": {"visited": visited}, "$setOnInsert": {"created_at": now}}
    if visited:
        update["$set"]["visited_at"] = now
        if visited_by:
            update["$set"]["visited_by"] = visited_by
    leads_col().update_one({"org_number": org_number}, update, upsert=True)


def save_notes(org_number, notes):
    now = datetime.datetime.utcnow()
    leads_col().update_one(
        {"org_number": org_number},
        {"$set": {"notes": notes}, "$setOnInsert": {"created_at": now}},
        upsert=True,
    )


def quick_log_call(org_number, outcome_key, who=None):
    """Loggar ett snabbt samtalsutfall (Ringlistan) utan att öppna detaljvyn.

    Sätter alltid visited=True (ett samtal räknas som besök) och, om utfallet
    har en ny status (Svarade/Inte svar), uppdaterar lead-status.
    """
    new_status, label = CALL_OUTCOMES[outcome_key]
    now = datetime.datetime.utcnow()
    entry = {"date": now, "action": "CALL", "details": label, "note": ""}
    set_fields = {"visited": True, "visited_at": now}
    if who:
        set_fields["visited_by"] = who
    if new_status:
        set_fields["status"] = new_status
        entry["new_status"] = new_status
    leads_col().update_one(
        {"org_number": org_number},
        {
            "$set": set_fields,
            "$push": {"history": entry},
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
#  Analys / aggregeringar
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_data(ttl=30)
def count_matches(query):
    return companies_col().count_documents(query)


def _with_extra_match(query, extra):
    merged = dict(query) if query else {}
    merged.update(extra)
    return merged


@st.cache_data(ttl=60)
def group_counts(query, field, limit=15):
    """Antal företag per värde i `field`, för det aktuella filtret."""
    pipeline = [
        {"$match": query},
        {"$group": {"_id": f"${field}", "count": {"$sum": 1}}},
        {"$match": {"_id": {"$nin": [None, ""]}}},
        {"$sort": {"count": -1}},
        {"$limit": limit},
    ]
    return list(companies_col().aggregate(pipeline))


@st.cache_data(ttl=60)
def matched_org_numbers(query, limit=20000):
    return [d["org_number"] for d in
            companies_col().find(query, {"org_number": 1}).limit(limit)]


@st.cache_data(ttl=60)
def lead_funnel_counts(org_numbers):
    if not org_numbers:
        return []
    pipeline = [
        {"$match": {"org_number": {"$in": org_numbers}}},
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    return list(leads_col().aggregate(pipeline))


@st.cache_data(ttl=300)
def numeric_field_bounds(field):
    """(min, max) för ett backfillat numeriskt fält, eller None om det inte finns."""
    pipeline = [
        {"$match": {field: {"$exists": True}}},
        {"$group": {"_id": None, "lo": {"$min": f"${field}"}, "hi": {"$max": f"${field}"}}},
    ]
    res = list(companies_col().aggregate(pipeline))
    if not res:
        return None
    return res[0]["lo"], res[0]["hi"]


@st.cache_data(ttl=60)
def top_revenue_industries(query, limit=10):
    """Kräver att backfill_financial_fields.py körts (latest_revenue finns)."""
    pipeline = [
        {"$match": _with_extra_match(query, {"latest_revenue": {"$exists": True}})},
        {"$group": {"_id": "$industry", "revenue": {"$sum": "$latest_revenue"},
                     "count": {"$sum": 1}}},
        {"$sort": {"revenue": -1}},
        {"$limit": limit},
    ]
    return list(companies_col().aggregate(pipeline))
