import json

import pytest
from test_engine import STAFF, VALID

import app
from storage import Store


def api(path, data, **claims):
    event = {
        "requestContext": {
            "http": {"method": "POST"},
            "authorizer": {"jwt": {"claims": claims}},
        },
        "rawPath": "/api/" + path,
        "body": json.dumps(data),
    }
    result = app.handler(event, None)
    return result["statusCode"], json.loads(result["body"])


def test_withdrawal_reverts_to_order_and_keeps_private_audit(tmp_path, monkeypatch):
    db = Store(tmp_path / "a.db")
    monkeypatch.setattr(app, "database", lambda: db)
    assert app.review(VALID, STAFF, db, subject="123")["statusCode"] == 200
    retract = {
        **VALID,
        "version": 1,
        "mode": "withdrawn",
        "requestId": "withdraw-request-2345",
    }
    result = app.review(retract, STAFF, db)
    assert result["statusCode"] == 200
    assert json.loads(app.review(retract, STAFF, db)["body"])["replay"]
    _, body = api("household", {**VALID, "grades": [6, 10], "day": VALID["start"]})
    assert [c["code"] for c in body["children"]] == ["holiday", "choice"]
    assert "actor" not in str(body) and "snapshot" not in str(body)
    assert body["notice"]["event"] == "withdrawn"
    assert api("audit", VALID)[0] == 403
    claims = {
        "custom:district": "Kanpur Nagar",
        "custom:reviewer": "yes",
        "token_use": "id",
        "sub": "synthetic-reviewer-subject",
    }
    assert api("audit", VALID, **claims)[0] == 403
    claims["custom:district"] = "Budaun"
    code, log = api("audit", VALID, **claims)
    assert code == 200 and len(log["history"]) == 2
    assert log["history"][1]["actor"] != "123"
    assert app.review({**retract, "version": 2}, STAFF, db)["statusCode"] == 403
    assert (
        app.review({**VALID, "version": 2, "mode": "campus"}, STAFF, db)["statusCode"]
        == 200
    )


@pytest.mark.parametrize(
    "change", [{"reviewed": False}, {"version": 0}, {"high": 12}, {"sha256": "old"}]
)
def test_withdrawal_requires_full_authority(tmp_path, change):
    db = Store(tmp_path / "b.db")
    withdraw = {**VALID, "mode": "withdrawn"}
    assert app.review(withdraw, STAFF, db)["statusCode"] == 403
    app.review(VALID, STAFF, db)
    assert app.review({**withdraw, "version": 1, **change}, STAFF, db)[
        "statusCode"
    ] in (403, 409)
    assert db.read("bd24/regular")["mode"] == "online"
