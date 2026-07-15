#!/bin/bash
# Kör ett kommando mot testdatabasen (merinfo_db_test / crm_db_test) istället
# för produktionen — använd ALLTID detta för AppTest/Selenium-körningar mot
# dashboard.py, eftersom secrets.toml pekar mot samma Mongo-kluster som VPS:en.
#
# Testdatabasen är en full kopia av companies + en syntetisk testanvändare +
# tomma leads (se dashboard_app/db.py för hur miljövariablerna används).
# Sätt upp/uppdatera testdatabasen igen vid behov genom att köra om kopian
# av merinfo_db.companies -> merinfo_db_test.companies.
#
# Användning:
#   ./run_against_test_db.sh .venv/bin/python mitt_test.py
#   ./run_against_test_db.sh .venv/bin/streamlit run dashboard.py

set -euo pipefail
export MERINFO_COMPANIES_DB=merinfo_db_test
export MERINFO_CRM_DB=crm_db_test
exec "$@"
