"""Extract candidate fields with verbatim evidence. Nothing here grants a holiday."""

import re
from datetime import date

from engine import DIGITS, expand, order, parse, require

AREA = re.compile(
    r"(?<![a-z])(Budaun|Kanpur\s+Nagar)(?![a-z])|बदायूँ|बदायूं|कानपुर\s+नगर", re.IGNORECASE
)
GRADES = re.compile(
    r"(?:classes|class|कक्षा)\s*[:.]?\s*(\d{1,2})\s*(?:to|through|से|[-–—])\s*(\d{1,2})(?!\d)",
    re.IGNORECASE,
)
TIMES = re.compile(
    r"(?<!\d)(?:[01]?\d|2[0-3])[:.]\d{2}(?:\s*[ap]\.?m\.?)?(?!\d)", re.IGNORECASE
)
DATES = re.compile(r"(?<!\d)(\d{1,2})\s*([./-])\s*(\d{1,2})\s*\2\s*(20\d\d)(?!\d)")
NAMED = re.compile(
    r"(?<!\d)(\d{1,2})(?:\s*(and|व|और|to|through|से|[-–—])\s*(\d{1,2}))?\s+(jan(?:uary)?|जनवरी|dec(?:ember)?|दिसंबर|दिसम्बर)\s*,?\s*(20\d\d)(?!\d)",
    re.IGNORECASE,
)
RISK = re.compile(
    r"\b(?:not|no|except|cancelled|canceled|revoked|unless|reopen|withdrawn|revised)\b|नहीं|निरस्त|संशोध|अपवाद|स्थगित",
    re.IGNORECASE,
)


def inspect(text, source, truncated=False, uncertain=False):
    require(
        isinstance(text, str) and 0 < len(text) <= 6000 and bool(text.strip()),
        "Use 1 to 6000 characters.",
    )
    doc = order(source)
    raw = text.translate(DIGITS)
    fields = []
    alerts = []
    dates = set()

    def add(field, value, m):
        fields.append(
            {
                "field": field,
                "value": value,
                "quote": text[m.start() : m.end()],
                "start": m.start(),
                "end": m.end(),
            }
        )

    def flag(code):
        if code not in alerts:
            alerts.append(code)

    for m in AREA.finditer(raw):
        area = "Budaun" if m[0].lower().startswith(("bud", "बद")) else "Kanpur Nagar"
        add("District", area, m)
        if area != doc["district"]:
            flag("district_mismatch")
    for m in GRADES.finditer(raw):
        lo, high = int(m[1]), int(m[2])
        if not 1 <= lo <= high <= 12:
            flag("invalid_classes")
        else:
            add("Classes", f"{lo}–{high}", m)
    for m in DATES.finditer(raw):
        try:
            d = date(int(m[4]), int(m[3]), int(m[1])).isoformat()
        except ValueError:
            flag("invalid_date")
            continue
        dates.add(d)
        add("Date", d, m)
    for m in NAMED.finditer(raw):
        try:
            month = 1 if m[4].lower().startswith(("jan", "जन")) else 12
            a = date(int(m[5]), month, int(m[1])).isoformat()
            b = date(int(m[5]), month, int(m[3] or m[1])).isoformat()
            kind = "pair" if (m[2] or "").lower() in ("and", "व", "और") else "range"
            days = expand(a, b, kind)
            dates.update(days)
            add("Date", ", ".join(days) if len(days) < 3 else a + " … " + b, m)
        except ValueError:
            flag("invalid_date")
    for m in TIMES.finditer(raw):
        if not any(
            k["field"] == "Date" and k["start"] <= m.start() < k["end"] for k in fields
        ):
            add("Time", m[0].strip(), m)
    for label in ["District", "Classes", "Date"]:
        values = {k["value"] for k in fields if k["field"] == label}
        if not values:
            flag("missing_" + label.lower())
        if len(values) > 1:
            flag("multiple_" + label.lower())
    if RISK.search(raw):
        flag("exception_or_correction")
    if uncertain:
        flag("uncertain_ocr")
    if truncated:
        flag("incomplete_text")
    if any(day[:4] != doc["dates"][0][:4] for day in dates):
        flag("year_mismatch")
    if dates - set(doc["dates"]):
        flag("check_dates")
    candidate = None
    if not truncated and not uncertain and not RISK.search(raw):
        try:
            p = parse(raw)
            expand(p["start"], p["end"], p["kind"])
            if 1 <= p["low"] <= p["high"] <= 12:
                candidate = p
        except ValueError:
            pass
    if candidate is None:
        flag("manual_review")
    return {
        "fields": sorted(fields, key=lambda f: f["start"])[:36],
        "flags": alerts,
        "candidate": candidate,
        "verified": False,
    }
