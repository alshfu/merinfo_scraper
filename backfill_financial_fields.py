"""
Engångsskript: räknar fram `latest_period` / `latest_revenue` / `latest_result`
per företag i merinfo_db.companies.

Varför: dashboarden vill kunna filtrera/sortera på omsättning och resultat direkt
i MongoDB (snabbt, utan att läsa in alla dokument i Python) — men de siffrorna
ligger idag som svenska textsträngar ("1 889", "-1 716") under en dynamisk
periodnyckel i `financials` (t.ex. "2024-06"), vilket Mongo inte kan
filtrera/sortera på direkt.

Idempotent — kan köras om senare (t.ex. efter ny scraping) utan att skada något,
den skriver bara om samma tre fält baserat på bästa tillgängliga period (se
dashboard_app.queries.latest_financials — föredrar senaste perioden med
faktisk omsättning framför en nyare period som råkar visa 0).

Kör:
    .venv/bin/python backfill_financial_fields.py --dry-run   # se vad som skulle hända
    .venv/bin/python backfill_financial_fields.py             # spara på riktigt
"""

import argparse

import certifi
import streamlit as st
from pymongo import MongoClient, UpdateOne

from dashboard_app.formatting import parse_sv_number
from dashboard_app.queries import latest_financials

BATCH_SIZE = 500


def latest_financial_fields(financials):
    period, fin = latest_financials(financials)
    if period is None:
        return None
    return {
        "latest_period": period,
        "latest_revenue": parse_sv_number(fin.get("Omsättning")),
        "latest_result": parse_sv_number(fin.get("Resultat efter finansnetto")),
    }


def main(dry_run):
    uri = st.secrets["MONGO_URI"]
    client = MongoClient(uri, tlsCAFile=certifi.where())
    col = client["merinfo_db"]["companies"]

    total = col.count_documents({})
    print(f"{'DRY RUN — ' if dry_run else ''}Bearbetar {total} företag …")

    updated = skipped = 0
    ops = []

    for i, doc in enumerate(col.find({}, {"financials": 1}), 1):
        fields = latest_financial_fields(doc.get("financials"))
        if fields is None:
            skipped += 1
            continue
        ops.append(UpdateOne({"_id": doc["_id"]}, {"$set": fields}))
        updated += 1
        if len(ops) >= BATCH_SIZE:
            if not dry_run:
                col.bulk_write(ops, ordered=False)
            ops.clear()
        if i % 1000 == 0:
            print(f"  {i}/{total} …")

    if ops and not dry_run:
        col.bulk_write(ops, ordered=False)

    print(f"\n{'Skulle uppdaterat' if dry_run else 'Uppdaterade'} {updated} företag "
          f"({skipped} saknar finansiell data och hoppades över).")
    client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true",
                         help="Räkna och skriv ut utan att spara till MongoDB")
    args = parser.parse_args()
    main(args.dry_run)
