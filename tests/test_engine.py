import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

import app
from app import review
from engine import DOCS, evaluate, family, parse
from storage import Store, connect

VALID = {
    "id": "bd24",
    "school": "regular",
    "district": "Budaun",
    "low": 1,
    "high": 8,
    "start": "2024-01-24",
    "end": "2024-01-27",
    "kind": "pair",
    "mode": "online",
    "reviewed": True,
    "version": 0,
    "sha256": DOCS["bd24"]["sha256"],
}
STAFF = {"reviewer": True, "district": "Budaun"}


@pytest.mark.parametrize("kind", ["pair", "range"])
@pytest.mark.parametrize("high", range(1, 13))
def test_budaun_matrix(high, kind):
    result = evaluate({**VALID, "kind": kind, "high": high})
    assert result["total"] == high * (2 if kind == "pair" else 4)
    assert result["supported"] == min(high, 8) * 2
    assert result["exact"] == (high == 8 and kind == "pair")


@pytest.mark.parametrize(
    "id,day,school,grade,expected",
    [
        ("bd24", "2024-01-25", "regular", 6, "outside"),
        ("bd24", "2024-01-24", "regular", 8, "holiday"),
        ("bd24", "2024-01-27", "regular", 9, "choice"),
        ("bd20", "2024-01-20", "regular", 10, "hours"),
        ("kn07", "2025-01-10", "regular", 7, "holiday"),
        ("kn07", "2025-01-08", "council", 1, "exception"),
        ("kn13", "2025-01-13", "regular", 11, "prefer"),
        ("kn13", "2025-01-13", "council", 4, "exception"),
        ("kn13", "2025-01-12", "regular", 4, "outside"),
        ("kn13", "2026-01-13", "regular", 3, "outside"),
    ],
)
def test_truth(id, day, school, grade, expected):
    assert family(DOCS[id], day, grade, school, "pending")["code"] == expected


@pytest.mark.parametrize(
    "d",
    [
        {"low": True},
        {"low": 0},
        {"high": 13},
        {"end": "2024-02-31"},
        {"end": "2024-01-01"},
        {"end": "2024-08-29"},
        {"district": "other"},
        {"id": "bad"},
    ],
)
def test_bad_input(d):
    with pytest.raises(ValueError):
        evaluate({**VALID, **d})


@pytest.mark.parametrize(
    "s",
    [
        "Budaun classes 1 to 8 24 and 27 January 2024 holiday",
        "बदायूँ कक्षा १ से ८ तक २४ व २७ जनवरी २०२४ को छुट्टी।",
    ],
)
def test_parser(s):
    assert evaluate({**VALID, **parse(s)})["exact"]
    for bad in (
        s + " except exams",
        s.replace("2024", "").replace("२०२४", ""),
        "closed tomorrow",
        s + " नहीं",
    ):
        with pytest.raises(ValueError):
            parse(bad)


@pytest.mark.parametrize(
    "changes,who,status",
    [
        ({"kind": "range"}, STAFF, 403),
        ({"reviewed": False}, STAFF, 403),
        ({"sha256": "stale"}, STAFF, 409),
        ({"mode": "invalid"}, STAFF, 403),
        ({"high": 12}, STAFF, 403),
        ({"district": "Kanpur Nagar"}, STAFF, 403),
        ({}, {"reviewer": False, "district": "Budaun"}, 403),
        ({}, {"reviewer": True, "district": "Kanpur Nagar"}, 403),
    ],
)
def test_denials(tmp_path, changes, who, status):
    db = Store(tmp_path / "test.sqlite")
    assert review({**VALID, **changes}, who, db)["statusCode"] == status
    assert db.read("bd24/regular")["version"] == 0


def compete(db):
    sync = Barrier(2)
    prior = db.read("bd24/regular")["version"]

    def approve(mode):
        sync.wait()
        return review({**VALID, "version": prior, "mode": mode}, STAFF, db)[
            "statusCode"
        ]

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(approve, ["campus", "online"])) == [200, 409]
    assert db.read("bd24/regular")["version"] == prior + 1
    assert db.read("bd24/council")["version"] == 0
    assert review({**VALID, "version": prior}, STAFF, db)["statusCode"] == 409


def test_local_writers(tmp_path):
    compete(Store(tmp_path / "check.sqlite"))


@pytest.mark.skipif(
    not os.getenv("DDB_LOCAL"),
    reason="Use isolated DynamoDB Local to exercise real conditional puts",
)
def test_dynamo_writers():
    compete(connect())


def test_token_forgery(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "database", lambda: Store(tmp_path / "db.sqlite"))
    monkeypatch.setenv("BUCKET", "test-archive")
    result = app.handler(
        {
            "rawPath": "/api/review",
            "requestContext": {"http": {"method": "POST"}},
            "body": json.dumps({**VALID, "demoRole": "reviewer"}),
        },
        None,
    )
    assert result["statusCode"] == 403


def test_overlapping_archive_entries_block_publication(tmp_path, monkeypatch):
    old = DOCS["bd24"]
    competing = dict(old, id="alternate", dates=[VALID["start"]], senior="hours")
    monkeypatch.setitem(DOCS, competing["id"], competing)
    assert family(old, VALID["start"], 6, "regular", "pending")["code"] == "overlap"
    assert family(old, VALID["start"], 10, "regular", "online")["code"] == "overlap"
    assert family(old, VALID["end"], 6, "regular", "pending")["code"] == "holiday"
    assert evaluate(VALID)["supported"] == 8
    assert review(VALID, STAFF, Store(tmp_path / "db.sqlite"))["statusCode"] == 403


def test_other_district_same_date_is_independent(monkeypatch):
    monkeypatch.setitem(
        DOCS, "alternate", dict(DOCS["kn07"], id="alternate", dates=[VALID["start"]])
    )
    assert evaluate(VALID)["exact"]


def test_retry_bound_to_actor_payload_and_latest_version(tmp_path):
    db = Store(tmp_path / "retry.db")
    body = {**VALID, "requestId": "test-identical-retry"}

    def send(payload=body, actor=STAFF, subject="one"):
        result = review(payload, actor, db, subject=subject)
        assert "receipt" not in result["body"]
        return result["statusCode"], json.loads(result["body"])

    first = send()[1]
    assert not first["replay"]
    assert send()[1] == {**first, "replay": True}
    assert send(subject="two")[0] == 409
    assert send(actor={**STAFF, "reviewer": False})[0] == 403
    assert send({**body, "mode": "campus"})[0] == 409
    assert send({**body, "version": 1, "requestId": "next-idempotent-id"})[0] == 200
    assert send()[0] == 409
    assert len(db.read("bd24/regular")["history"]) == 2


def test_racing_retries_save_one_revision(tmp_path):
    db = Store(tmp_path / "race.db")
    start = Barrier(6)

    def run(_):
        start.wait()
        return review({**VALID, "requestId": "same-request-from-one-user"}, STAFF, db)

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(run, range(6)))
    assert all(r["statusCode"] == 200 for r in results)
    assert sum(not json.loads(r["body"])["replay"] for r in results) == 1
    assert db.read("bd24/regular")["version"] == 1


@pytest.mark.skipif(not os.getenv("DDB_LOCAL"), reason="Requires isolated DynamoDB Local")
def test_dynamo_racing_identical_retries():
    db = connect()
    prior = db.read("bd24/regular")["version"]
    payload = {**VALID, "version": prior, "requestId": "dynamo-identical-race"}
    sync = Barrier(6)

    def approve(_):
        sync.wait()
        result = review(payload, STAFF, db)
        return result["statusCode"], json.loads(result["body"])

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(approve, range(6)))
    assert all(code == 200 for code, _ in results)
    assert sum(not body["replay"] for _, body in results) == 1
    assert db.read("bd24/regular")["version"] == prior + 1


@pytest.mark.skipif(not os.getenv("DDB_LOCAL"), reason="Requires isolated DynamoDB Local")
def test_dynamo_history_retains_latest_twenty():
    db = connect()
    key = "bd24/council"
    prior = db.read(key)["version"]
    for index in range(23):
        result = review(
            {
                **VALID,
                "school": "council",
                "version": prior + index,
                "mode": "online" if index % 2 else "campus",
            },
            STAFF,
            db,
        )
        assert result["statusCode"] == 200
    record = db.read(key)
    assert record["version"] == prior + 23
    assert [r["version"] for r in record["history"]] == list(
        range(prior + 23, prior + 3, -1)
    )
