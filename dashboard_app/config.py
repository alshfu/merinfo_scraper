"""Konstanter, statuskoder och CSS för Merinfo CRM."""

LEAD_STATUSES = [
    "NEW", "CONTACTED", "NO_ANSWER", "THINKING",
    "INTERESTED", "NEGOTIATION", "WON", "LOST", "NOT_INTERESTED",
]
STATUS_COLORS = {
    "NEW": "#64748b", "CONTACTED": "#0ea5e9", "NO_ANSWER": "#f59e0b",
    "THINKING": "#8b5cf6", "INTERESTED": "#14b8a6", "NEGOTIATION": "#6366f1",
    "WON": "#16a34a", "LOST": "#dc2626", "NOT_INTERESTED": "#94a3b8",
}
ACTION_TYPES = ["CALL", "EMAIL", "MEETING", "NOTE", "STATUS_CHANGE"]
PAGE_SIZE = 20
EXPORT_LIMIT = 5000
ANALYTICS_SAMPLE_LIMIT = 3000

# Villkor: har telefon kopplad till företaget ELLER en kopplad person
PHONE_OR = {
    "$or": [
        {"phone": {"$nin": ["", None]}},
        {"all_phones.0": {"$exists": True}},
        {"board_members.personal_data.phones.0": {"$exists": True}},
    ]
}

SORT_OPTIONS = {
    "Namn (A–Ö)": ("name", 1),
    "Namn (Ö–A)": ("name", -1),
    "Nyast registrerad": ("registered_date", -1),
    "Äldst registrerad": ("registered_date", 1),
    "Omsättning (högst)": ("latest_revenue", -1),
    "Omsättning (lägst)": ("latest_revenue", 1),
}

# Utfall vid snabb-loggning av samtal i Ringlistan -> (ny status eller None, historik-etikett)
CALL_OUTCOMES = {
    "answered": ("CONTACTED", "✅ Svarade"),
    "no_answer": ("NO_ANSWER", "🚫 Inte svar"),
    "wrong_number": (None, "❌ Fel nummer"),
}

# CSS för mobilanpassning: stapla kolumner och kompaktare layout på små skärmar
MOBILE_CSS = """
<style>
/* Större, touch-vänliga knappar (WCAG ~44px tap-yta) */
.stButton button { min-height: 2.6rem; border-radius: 10px; font-weight: 600; }
[data-testid="stMetricValue"] { font-size: 1.3rem; }
a[href^='tel:'] { display: inline-block; padding: 3px 0; }
[data-testid="stPopover"] button { min-height: 2rem; padding: 0.2rem 0.6rem; }

@media (max-width: 640px) {
  /* Stapla kolumner på mobil */
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: 0.3rem !important; }
  [data-testid="stColumn"] { min-width: 100% !important; flex: 1 1 100% !important; }
  [data-testid="stMetricValue"] { font-size: 1.1rem !important; }
  h1 { font-size: 1.4rem !important; }
  .block-container { padding: 1rem 0.8rem !important; }
  .stButton button { width: 100% !important; }
  a[href^='tel:'] { font-size: 1.3rem !important; }
}
</style>
"""
