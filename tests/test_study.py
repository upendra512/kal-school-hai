import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from study import summarize


def test_synthetic_only(tmp_path):
    record = {
        "id": str(uuid4()),
        "language": "hi",
        "arm": "A",
        "role": "teacher",
        "protocol": 1,
        "rows": [
            {"task": t, "format": f, "answer": a, "ms": ms}
            for t, f, a, ms in [
                (0, "plain", "yes", 1),
                (3, "card", "unsure", 2),
                (4, "plain", "yes", 3),
                (1, "card", "yes", 4),
                (2, "plain", "unknown", 5),
                (5, "card", "unknown", 6),
            ]
        ],
    }
    p = tmp_path / "synthetic.json"
    p.write_text(json.dumps(record))
    assert summarize([p])["card"] == {
        "decisions": 3,
        "errors": 1,
        "unsure": 1,
        "median_ms": 4,
        "false_holidays": 0,
    }
    assert summarize([p])["plain"]["false_holidays"] == 1
    with pytest.raises(ValueError):
        summarize([p, p])
    record["rows"].pop()
    p.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        summarize([p])
    with pytest.raises(ValueError):
        summarize([])


def test_optional_feedback(tmp_path):
    record = {
        "id": str(uuid4()),
        "protocol": 2,
        "arm": "A",
        "language": "en",
        "role": "administrator",
        "rating": None,
        "again": None,
        "rows": [
            {
                "task": t,
                "format": "card" if i % 2 else "plain",
                "answer": "yes",
                "ms": 1200,
            }
            for i, t in enumerate([0, 3, 4, 1, 2, 5])
        ],
    }
    p = tmp_path / "test.json"
    p.write_text(json.dumps(record))
    assert summarize([p])["feedback"]["mean"] is None
    record.update(rating=4, again="maybe")
    p.write_text(json.dumps(record))
    report = summarize([p])
    assert report["feedback"]["mean"] == 4
    assert report["feedback"]["would_reuse"]["maybe"] == 1
    for patch in [
        {"rating": 6},
        {"rating": True},
        {"again": "always"},
        {"name": "unwanted"},
    ]:
        p.write_text(json.dumps({**record, **patch}))
        with pytest.raises(ValueError):
            summarize([p])
