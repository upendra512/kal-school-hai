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
