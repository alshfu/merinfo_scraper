"""Formattering och normalisering av företagsdata (rena funktioner, ingen I/O)."""

import datetime
import re

from dashboard_app.config import STATUS_COLORS


def parse_sv_number(value):
    """'1 889' -> 1889.0, '104,28 %' -> 104.28, '37 325 tkr' -> 37325.0."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value)
    s = s.replace("tkr", "").replace("kr", "").replace("%", "")
    s = s.replace(" ", "").replace(" ", "").strip()
    s = s.replace(",", ".")
    if s in ("", "-", "n/a", "N/A"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def fmt_tkr(value):
    n = parse_sv_number(value)
    if n is None:
        return "–"
    return f"{n:,.0f} tkr".replace(",", " ")


def fmt_phones(phones):
    """phones kan vara strängar eller {'number','user'}-objekt."""
    out = []
    for p in phones or []:
        if isinstance(p, dict):
            num = p.get("number", "")
            who = p.get("user")
            out.append(f"{num} ({who})" if who else num)
        else:
            out.append(str(p))
    return ", ".join(x for x in out if x) or "–"


def norm_number(number):
    """Rensar ett telefonnummer till tel:-format (endast siffror och +)."""
    return re.sub(r"[^\d+]", "", str(number or ""))


def tel_html(number, size="1.15rem"):
    """Klickbar tap-to-call-länk (fungerar på mobil)."""
    href = norm_number(number)
    return (f"<a href='tel:{href}' style='font-size:{size};font-weight:600;"
            f"text-decoration:none;color:#2563eb'>📞 {number}</a>")


def collect_phones(doc):
    """Alla nummer kopplade till företaget + personer. Deduplicerat.

    Returnerar list av {number, name, source, meta}.
    """
    seen = set()
    out = []

    def add(number, name, source, meta=""):
        key = norm_number(number)
        if not key or key in seen:
            return
        seen.add(key)
        out.append({"number": number, "name": name or "", "source": source, "meta": meta})

    for p in doc.get("all_phones") or []:
        if isinstance(p, dict):
            bits = [x for x in (p.get("type"), p.get("operator"))
                    if x and x not in ("Kontakta oss!", "")]
            add(p.get("number"), p.get("user") or doc.get("name"),
                "Företag", " · ".join(bits))
        else:
            add(p, doc.get("name"), "Företag")
    add(doc.get("phone"), doc.get("name"), "Företag")

    for m in doc.get("board_members") or []:
        mname = m.get("name")
        for p in (m.get("personal_data") or {}).get("phones") or []:
            if isinstance(p, dict):
                add(p.get("number"), p.get("user") or mname, "Styrelse")
            else:
                add(p, mname, "Styrelse")
    return out


def best_phone(doc):
    """Det mest relevanta numret att ringa direkt från listan, eller None.

    Prioritet: företagets huvudnummer -> övriga företagsnummer -> styrelse.
    """
    phones = collect_phones(doc)
    if not phones:
        return None
    company_first = next((p for p in phones if p["source"] == "Företag"), None)
    return company_first or phones[0]


def clean_industry(v):
    """'Butiker, Shopping > Butiker, Shopping' -> 'Butiker, Shopping'."""
    if not v:
        return v
    return v.split(">")[0].strip()


def has_any_phone(doc):
    """True om telefon finns på företaget eller någon kopplad person."""
    if doc.get("phone"):
        return True
    if doc.get("all_phones"):
        return True
    for m in doc.get("board_members") or []:
        if (m.get("personal_data") or {}).get("phones"):
            return True
    return False


def status_badge(status):
    color = STATUS_COLORS.get(status, "#64748b")
    return (
        f'<span style="background:{color};color:#fff;padding:2px 10px;'
        f'border-radius:12px;font-size:0.78rem;font-weight:600;">{status}</span>'
    )


def visited_label(who, when):
    """'✓ Besökt av Alex · 2026-07-01' — 'av' visas bara om namn finns."""
    label = "✓ Besökt"
    if who:
        label += f" av {who}"
    if isinstance(when, datetime.datetime):
        label += f" · {when.strftime('%Y-%m-%d')}"
    return f"<span style='color:#16a34a;font-weight:600'>{label}</span>"


def list_badges(info):
    """HTML-badges för en företagsrad: status, besökt, anteckning."""
    if not info:
        return ""
    parts = []
    if info.get("status"):
        parts.append(status_badge(info["status"]))
    if info.get("visited"):
        parts.append(visited_label(info.get("visited_by"), info.get("visited_at")))
    if info.get("has_note"):
        parts.append("📝")
    return " ".join(parts)
