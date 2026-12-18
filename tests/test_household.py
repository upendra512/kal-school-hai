import json
from unittest.mock import Mock

import pytest

import app

DOC = app.order("bd24")
BODY = {
    "id": "bd24",
    "day": DOC["dates"][0],
    "school": "regular",
    "grades": [6, 10],
    "sha256": DOC["sha256"],
}


def fetch(monkeypatch, data, **changes):
    store = Mock()
    store.read.return_value = {"version": 1, "mode": "online", "history": [], **changes}
    monkeypatch.setattr(app, "database", lambda: store)
    res = app.handler(
        {
            "requestContext": {"http": {"method": "POST"}},
            "body": json.dumps(data),
            "rawPath": "/api/household",
        },
        None,
    )
    return res["statusCode"], json.loads(res["body"]), store.read


def test_one_consistent_read(monkeypatch):
    code, result, read = fetch(monkeypatch, BODY, receipt="hidden")
    assert code == 200
    read.assert_called_once_with("bd24/regular")
    assert [c["code"] for c in result["children"]] == ["holiday", "online"]
    assert "receipt" not in result["notice"]


def test_expired_source_never_returns_schedule(monkeypatch):
    code, result, _ = fetch(monkeypatch, BODY, sha256="old")
    assert code == 200 and result["notice"]["invalidated"]
    assert result["children"][1]["code"] == "choice"
    code, _, read = fetch(monkeypatch, {**BODY, "sha256": "old"})
    assert code == 409
    read.assert_not_called()


@pytest.mark.parametrize("grades", [[], [1, 2, 3], [False], [1, 13], [0], 6, "10"])
def test_input_rejected_before_read(monkeypatch, grades):
    code, _, read = fetch(monkeypatch, {**BODY, "grades": grades})
    assert code == 400
    read.assert_not_called()
