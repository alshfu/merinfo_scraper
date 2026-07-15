"""Databasanslutning och cachade uppslag mot MongoDB.

Databasnamnen kan skrivas över med miljövariabler (MERINFO_COMPANIES_DB /
MERINFO_CRM_DB) — används av testerna för att peka mot en separat testdatabas
(t.ex. merinfo_db_test / crm_db_test) i samma kluster, så att AppTest/Selenium-
körningar aldrig skriver i produktionsdatan. Produktionen (VPS) sätter inga
sådana miljövariabler och använder därför alltid merinfo_db/crm_db som förut.
"""

import os

import certifi
import streamlit as st
from pymongo import MongoClient

from dashboard_app.formatting import clean_industry

COMPANIES_DB = os.environ.get("MERINFO_COMPANIES_DB", "merinfo_db")
CRM_DB = os.environ.get("MERINFO_CRM_DB", "crm_db")


@st.cache_resource
def get_client():
    uri = st.secrets["MONGO_URI"]
    client = MongoClient(uri, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=8000)
    client.admin.command("ping")
    return client


def companies_col():
    return get_client()[COMPANIES_DB]["companies"]


def leads_col():
    return get_client()[CRM_DB]["leads"]


def users_col():
    return get_client()[CRM_DB]["users"]


@st.cache_data(ttl=300)
def get_filter_options():
    col = companies_col()
    # bransch: visa städat namn, men behåll råvärdet för query
    industry_map = {}
    for raw in col.distinct("industry"):
        if raw:
            industry_map[clean_industry(raw)] = raw
    return {
        "county": sorted(x for x in col.distinct("county") if x),
        "municipality": sorted(x for x in col.distinct("municipality") if x),
        "company_form": sorted(x for x in col.distinct("company_form") if x),
        "status": sorted(x for x in col.distinct("status") if x),
        "industry_map": dict(sorted(industry_map.items())),
    }


@st.cache_data(ttl=300)
def has_financial_backfill():
    """True om latest_revenue/latest_result har räknats fram (se backfill_financial_fields.py)."""
    return companies_col().count_documents({"latest_revenue": {"$exists": True}}, limit=1) > 0


@st.cache_data(ttl=60)
def get_stats():
    return {
        "companies": companies_col().count_documents({}),
        "leads": leads_col().count_documents({}),
        "users": users_col().count_documents({}),
    }


@st.cache_data(ttl=120)
def get_users_map():
    """{_id_str: label}."""
    out = {}
    for u in users_col().find({}, {"full_name": 1, "username": 1}):
        label = u.get("full_name") or u.get("username") or str(u["_id"])
        out[str(u["_id"])] = label
    return out


@st.cache_data(ttl=30)
def get_visited_orgs():
    """Lista med org.nr som markerats som besökta."""
    return [l["org_number"] for l in
            leads_col().find({"visited": True}, {"org_number": 1})]
