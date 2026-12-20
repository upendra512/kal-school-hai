"""Check only explicit, positive holiday claims. Never infer an open school."""

import json
import re
from datetime import date, timedelta
from pathlib import Path

import cedarpy

BASE = Path(__file__).parent
DOCS = {
    d["id"]: d for d in json.loads((BASE / "orders.json").read_text(encoding="utf8"))
}
RULE = (BASE / "review.cedar").read_text(encoding="utf8")
POLICY = cedarpy.PolicySet.from_str(RULE)
MODES = {
    "hours": ["campus"],
    "choice": ["pending", "online", "campus"],
    "prefer": ["pending", "online", "fallback"],
}
NAMES = {"Budaun": "बदायूँ", "Kanpur Nagar": "कानपुर नगर"}
PATTERN = re.compile(
    r"(Budaun|Kanpur Nagar|बदायूँ|बदायूं|कानपुर नगर)[,।:\s]+(?:classes?|कक्षा)\s*(\d{1,2})\s*(?:to|से|–|-)\s*(\d{1,2})\s*(?:तक)?[,।:\s]+(\d{1,2})(?:\s*(and|to|से|व|और|–|-)\s*(\d{1,2}))?\s+(?:jan(?:uary)?|जनवरी)\s+(\d{4})\s*(?:को|तक)?\s*(?:holiday|closed|छुट्टी|अवकाश)(?: है)?[।.!]?",
    re.IGNORECASE,
)
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def require(ok, message="Invalid input"):
    if not ok:
        raise ValueError(message)


def order(key):
    require(isinstance(key, str) and key in DOCS, "Choose an archived order.")
    return DOCS[key]


def expand(start, end, kind):
    require(
        isinstance(start, str)
        and isinstance(end, str)
        and len(start) == len(end) == 10
        and kind in ("pair", "range"),
        "Choose valid calendar dates.",
    )
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError as exc:
        raise ValueError("Choose valid calendar dates.") from exc
    require(
        0 <= (b - a).days <= 30 and a.isoformat() == start and b.isoformat() == end,
        "Choose up to 31 days in chronological order.",
    )
    return (
        [a.isoformat(), b.isoformat()]
        if kind == "pair" and a != b
        else [(a + timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]
    )


def parse(text):
    require(isinstance(text, str) and len(text) <= 700)
    m = PATTERN.fullmatch(" ".join(text.translate(DIGITS).split()))
    require(
        m,
        "Could not safely read this format. Enter the facts manually or use the example.",
    )
    area, low, high, first, op, last, year = m.groups()
    area = "Budaun" if area.lower() in ("budaun", "बदायूँ", "बदायूं") else "Kanpur Nagar"
    day = lambda n: date(int(year), 1, int(n)).isoformat()
    return {
        "district": area,
        "low": int(low),
        "high": int(high),
        "start": day(first),
        "end": day(last or first),
        "kind": "pair" if (op or "").lower() in ("and", "व", "और") else "range",
    }


def status(doc, district, school, grade, day):
    if district != doc["district"]:
        return "district"
    if day not in doc["dates"]:
        return "outside"
    # Never silently pick a winner when two active records overlap.
    if any(
        other["id"] != doc["id"]
        and other["district"] == district
        and day in other["dates"]
        for other in DOCS.values()
    ):
        return "overlap"
    if doc["senior"] == "prefer" and school == "council":
        return "exception"
    return "holiday" if grade <= 8 else doc["senior"]


def evaluate(data):
    doc = order(data.get("id"))
    low, high = data.get("low"), data.get("high")
    require(
        type(low) == type(high) == int and 1 <= low <= high <= 12,
        "Select classes 1 through 12.",
    )
    district, school = data.get("district"), data.get("school")
    require(
        isinstance(district, str)
        and district in NAMES
        and school in ("regular", "council")
    )
    days = expand(data.get("start"), data.get("end"), data.get("kind"))
    cells = [
        [status(doc, district, school, g, d) for d in days]
        for g in range(low, high + 1)
    ]
    total = len(days) * len(cells)
    ok = sum(row.count("holiday") for row in cells)
    return {
        "cells": cells,
        "days": days,
        "total": total,
        "supported": ok,
        "unsupported": total - ok,
        "exact": low == 1 and high == 8 and days == doc["dates"] and ok == total,
    }


def permission(doc, actor, context):
    user = {"type": "User", "id": "operator"}
    obj = {"type": "Order", "id": doc["id"]}
    req = {
        "principal": user,
        "resource": obj,
        "action": 'Action::"publish"',
        "context": context,
    }
    entities = [
        {"uid": user, "attrs": actor, "parents": []},
        {"uid": obj, "attrs": {"district": doc["district"]}, "parents": []},
    ]
    decision = cedarpy.is_authorized(req, POLICY, entities)
    if decision.diagnostics.errors:
        raise RuntimeError("Invalid policy input")
    return decision.allowed


def family(doc, day, grade, school, mode):
    require(
        type(grade) == int and 1 <= grade <= 12 and school in ("regular", "council")
    )
    expand(day, day, "pair")
    result = status(doc, doc["district"], school, grade, day)
    if (
        result in ("choice", "prefer", "hours")
        and mode in MODES[result]
        and mode != "pending"
    ):
        result = mode
    en, hi = MESSAGES[result]
    return {
        "code": result,
        "grade": grade,
        "day": day,
        "en": f"Archive • {doc['district']} • {day} • Class {grade}. {en}",
        "hi": f"पुराना आदेश • {NAMES[doc['district']]} • {day} • कक्षा {grade}। {hi}",
    }


# A winter break on an academic calendar cannot authorize a district closure.
CALENDARS = {
    row["id"]: row
    for row in json.loads((BASE / "calendars.json").read_text(encoding="utf8"))
}


MESSAGES = {
    "holiday": ("Holiday under clause 1.", "बिंदु 1 के अनुसार अवकाश था।"),
    "overlap": (
        "Two archived orders cover this date. Check with the school.",
        "इस तारीख के लिए दो आदेश हैं। स्कूल से पुष्टि करें।",
    ),
    "outside": (
        "This date is outside this order. Ask the school.",
        "यह तारीख आदेश में नहीं है। स्कूल से पुष्टि करें।",
    ),
    "exception": (
        "Council schools follow a separate provision. Ask the school.",
        "परिषदीय विद्यालयों के लिए अलग आदेश लागू है। स्कूल से पुष्टि करें।",
    ),
    "hours": (
        "Clause 2 limits classes to the 10 AM–3 PM window. Confirm the timetable.",
        "बिंदु 2 के अनुसार कक्षा सुबह 10 से दोपहर 3 बजे के बीच थी। सही समय स्कूल से पूछें।",
    ),
    "choice": (
        "Clause 2 permits online classes or on-site teaching within 10 AM–3 PM. Ask the school.",
        "बिंदु 2 के अनुसार ऑनलाइन या सुबह 10 से दोपहर 3 के बीच स्कूल में कक्षा हो सकती थी। स्कूल से पुष्टि करें।",
    ),
    "prefer": (
        "If no separate holiday applies, online where possible. Otherwise within 10 AM–3 PM. Confirm with school.",
        "अलग से छुट्टी न होने पर संभव हो तो ऑनलाइन कक्षा, अन्यथा सुबह 10 से दोपहर 3 के बीच स्कूल में। स्कूल से पूछें।",
    ),
    "online": (
        "Demo school chose online classes under clause 2. Check for separate holidays.",
        "बिंदु 2 के तहत उदाहरण के स्कूल ने ऑनलाइन कक्षा चुनी। अलग अवकाश की पुष्टि करें।",
    ),
    "campus": (
        "Demo school selected on-site classes within 10 AM–3 PM. Confirm exact hours.",
        "उदाहरण के स्कूल में सुबह 10 से दोपहर 3 के बीच कक्षा। सही समय स्कूल से पूछें।",
    ),
    "fallback": (
        "Demo school has no online option. If no other holiday applies, classes within 10 AM–3 PM.",
        "उदाहरण के स्कूल में ऑनलाइन सुविधा नहीं है। अन्य अवकाश न होने पर सुबह 10 से दोपहर 3 के बीच कक्षा।",
    ),
}


def directory():
    """Compile offline decisions with exactly the same precedence as the API."""
    return {
        "messages": MESSAGES,
        "districts": NAMES,
        "orders": [
            {
                **doc,
                "lookup": {
                    school: {
                        day: [
                            status(doc, doc["district"], school, g, day) for g in (1, 9)
                        ]
                        for day in doc["dates"]
                    }
                    for school in ("regular", "council")
                },
            }
            for doc in DOCS.values()
        ],
        "calendars": list(CALENDARS.values()),
    }
