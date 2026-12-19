"""Summarize only completed, consented KSH exports. No names or free text."""

import json
import sys
from pathlib import Path
from statistics import median
from uuid import UUID


def summarize(files):
    people = set()
    results = []
    for path in files:
        item = json.loads(Path(path).read_text(encoding="utf8"))
        fields = {"protocol", "id", "arm", "role", "language", "rows"}
        if item.get("protocol") == 2:
            fields.update({"rating", "again"})
            score = item.get("rating")
            if (
                score is not None and (type(score) is not int or not 1 <= score <= 5)
            ) or item.get("again") not in (None, "yes", "no", "maybe"):
                raise ValueError("Invalid feedback")
        if (
            set(item) != fields
            or type(item["protocol"]) is not int
            or item["protocol"] not in (1, 2)
        ):
            raise ValueError("Unknown study file")
        sid = UUID(item["id"])
        if sid in people:
            raise ValueError("Duplicate response")
        people.add(sid)
        if (
            item["role"] not in ("parent", "teacher", "administrator")
            or item["language"] not in ("hi", "en")
            or item["arm"] not in list("ABCD")
            or len(item["rows"]) != 6
        ):
            raise ValueError("Invalid or incomplete participant")
        arm = "ABCD".index(item["arm"])
        for i, r in enumerate(item["rows"]):
            if (
                set(r) != {"format", "task", "answer", "ms"}
                or r["format"] != ("card" if (i + arm // 2) % 2 else "plain")
                or r["task"] != ([0, 3, 4, 1, 2, 5][i] ^ (arm % 2))
                or r["answer"] not in ("yes", "unknown", "unsure")
                or type(r["ms"]) is not int
                or r["ms"] <= 0
            ):
                raise ValueError("Unexpected response")
        results.append(item)
    if not results:
        raise ValueError("No completed responses")
    report = {
        "participants": len(people),
        "roles": {
            role: sum(p["role"] == role for p in results)
            for role in ["parent", "teacher", "administrator"]
        },
    }
    for mode in ("plain", "card"):
        rows = [r for p in results for r in p["rows"] if r["format"] == mode]
        report[mode] = {
            "decisions": len(rows),
            "median_ms": median(r["ms"] for r in rows),
            "errors": sum(
                r["answer"] != ("yes" if r["task"] < 2 else "unknown") for r in rows
            ),
            "false_holidays": sum(
                r["task"] >= 2 and r["answer"] == "yes" for r in rows
            ),
            "unsure": sum(r["answer"] == "unsure" for r in rows),
        }
    ratings = [r["rating"] for r in results if r.get("rating") is not None]
    intent = [r["again"] for r in results if r.get("again")]
    report["feedback"] = {
        "ratings": len(ratings),
        "mean": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "would_reuse": {i: intent.count(i) for i in ("yes", "no", "maybe")},
    }
    report["arms"] = {a: sum(p["arm"] == a for p in results) for a in "ABCD"}
    return report


if __name__ == "__main__":
    print(json.dumps(summarize(sys.argv[1:]), indent=2))
