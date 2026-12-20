"""Fail-closed checks of the HTTP, identity, privacy and revision boundaries."""

import base64
import json
import socket
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import Mock

import pytest

import app
import local
from test_engine import VALID
from test_household import BODY

CLAIMS = {
    "token_use": "id",
    "custom:reviewer": "yes",
    "custom:district": "Budaun",
    "sub": "synthetic-reviewer-01",
}


def invoke(route, body, claims=None, **extra):
    return app.handler(
        {
            "rawPath": "/api/" + route,
            "requestContext": {
                "http": {"method": "POST"},
                "authorizer": {"jwt": {"claims": claims}},
            },
            "body": body,
            **extra,
        },
        None,
    )


@pytest.fixture
def no_storage(monkeypatch):
    db = Mock(side_effect=AssertionError("invalid request accessed storage"))
    monkeypatch.setattr(app, "database", db)
    yield db
    db.assert_not_called()


@pytest.mark.parametrize(
    "body,extra",
    [
        ("", {}),
        ("null", {}),
        ("[]", {}),
        (123, {}),
        ('{"id":"bd24","id":"kn07"}', {}),
        ('{"nested":{"a":1,"a":2}}', {}),
        ('{"value": NaN}', {}),
        ('{"value": Infinity}', {}),
        ('{"value": 1e999}', {}),
        ('{"value":"\\ud800"}', {}),
        ('{broken-private-input', {}),
        ("%%%invalid", {"isBase64Encoded": True}),
        (base64.b64encode(b"\xff").decode(), {"isBase64Encoded": True}),
        ("{}", {"isBase64Encoded": "false"}),
        ('{"text":"' + "ह" * 1_200_000 + '"}', {}),
    ],
)
def test_invalid_json_is_rejected_without_echo(no_storage, body, extra):
    result = invoke("review", body, CLAIMS, **extra)
    assert result["statusCode"] == 400
    assert json.loads(result["body"]) == {
        "error": "Use a valid UTF-8 JSON object with unique fields."
    }
    assert "private-input" not in result["body"]


def test_valid_base64_and_hindi_requests():
    payload = json.dumps(
        {"text": "बदायूँ कक्षा १ से ८ तक २४ व २७ जनवरी २०२४ को छुट्टी।", "id": "bd24"},
        ensure_ascii=False,
    )
    plain = invoke("inspect", payload)
    encoded = invoke(
        "inspect", base64.b64encode(payload.encode()).decode(), isBase64Encoded=True
    )
    assert plain["statusCode"] == encoded["statusCode"] == 200
    assert plain["body"] == encoded["body"]
    assert json.loads(plain["body"])["candidate"]["district"] == "Budaun"


@pytest.mark.parametrize("route", ["missing", "boot", "directory"])
def test_post_unknown_or_read_only_route(no_storage, route):
    assert invoke(route, "ignored")["statusCode"] == 404


@pytest.mark.parametrize(
    "claims",
    [
        None,
        [],
        "other",
        {**CLAIMS, "token_use": "access"},
        {**CLAIMS, "custom:reviewer": "no"},
        {**CLAIMS, "custom:district": "Kanpur Nagar"},
        {**CLAIMS, "custom:district": "not-a-district"},
        {**CLAIMS, "custom:district": []},
        {**CLAIMS, "sub": ""},
        {**CLAIMS, "sub": 123},
        {**CLAIMS, "sub": "bad subject"},
    ],
)
@pytest.mark.parametrize("route", ["review", "audit"])
def test_unauthorized_staff_cannot_read_or_mutate(no_storage, claims, route):
    result = invoke(route, json.dumps({**VALID, "demoRole": "reviewer"}), claims)
    assert result["statusCode"] == 403
    assert json.loads(result["body"]) == {"error": "District reviewer required."}


@pytest.mark.parametrize("claims", [None, {**CLAIMS, "sub": None}, {**CLAIMS, "custom:district": "unknown"}])
def test_extraction_denied_before_reader(no_storage, monkeypatch, claims):
    extractor = Mock()
    monkeypatch.setattr(app, "extract", extractor)
    assert invoke("extract", '{"file":"abc"}', claims)["statusCode"] == 403
    extractor.assert_not_called()


def test_public_response_is_explicit_allowlist():
    stored = {
        "version": 2, "mode": "online", "actor": "private",
        "snapshot": "private", "receipt": "private", "futurePrivate": "private",
        "history": [{"version": 1, "mode": "campus", "receipt": "private", "futurePrivate": "private"}],
    }
    assert app.public_notice(stored) == {
        "version": 2, "mode": "online",
        "history": [{"version": 1, "mode": "campus"}],
    }


@pytest.mark.parametrize("changes", [{"day": "secret-date"}, {"grade": True}, {"grade": 13}, {"school": []}])
def test_invalid_family_queries_fail_before_read(no_storage, changes):
    result = invoke("family", json.dumps({**BODY, "grade": 6, **changes}))
    assert result["statusCode"] == 400
    assert "secret-date" not in result["body"]


@pytest.mark.parametrize("changes", [{"version": True}, {"version": -1}, {"version": 2**53}, {"requestId": "short"}])
def test_invalid_revision_fields_fail_before_store_read(changes):
    db = Mock()
    # Review receives a store only after route authorization; it must validate
    # the revision fields before reading that store.
    with pytest.raises(ValueError):
        app.review({**VALID, **changes}, {"reviewer": True, "district": "Budaun"}, db)
    db.read.assert_not_called()
    db.save.assert_not_called()


@pytest.mark.parametrize("changes", [{}, {"version": True}, {"version": -1}, {"version": 1, "sha256": "old"}])
def test_voice_requires_current_source_and_numeric_revision(no_storage, monkeypatch, changes):
    monkeypatch.setenv("POLLY", "true")
    speak = Mock()
    monkeypatch.setattr(app, "speech", speak)
    result = invoke("voice", json.dumps({**BODY, "grade": 10, **changes}))
    assert result["statusCode"] == 409
    speak.assert_not_called()


def test_voice_synthesizes_only_server_rendered_current_answer(monkeypatch):
    monkeypatch.setenv("POLLY", "true")
    db = Mock()
    db.read.return_value = {"version": 2, "mode": "online", "history": []}
    monkeypatch.setattr(app, "database", lambda: db)
    speak = Mock(return_value=b"mp3")
    monkeypatch.setattr(app, "speech", speak)
    result = invoke("voice", json.dumps({**BODY, "grade": 10, "version": 2, "text": "untrusted"}))
    assert result["statusCode"] == 200 and result["isBase64Encoded"]
    assert speak.call_args.args == (app.family(app.order("bd24"), BODY["day"], 10, BODY["school"], "online")["hi"],)
    db.read.assert_called_once_with("bd24/regular")


@pytest.fixture
def loopback(monkeypatch):
    handler = Mock(return_value=app.answer(200, {"accepted": True}))
    monkeypatch.setattr(local, "logged_request", handler)

    class ShortTimeout(local.Server):
        timeout = 0.2

    http = ThreadingHTTPServer(("127.0.0.1", 0), ShortTimeout)
    thread = Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        yield http.server_port, handler
    finally:
        http.shutdown()
        http.server_close()
        thread.join(timeout=2)


def exchange(port, headers, body=b"{}", *, flush=True):
    with socket.create_connection(("127.0.0.1", port), timeout=3) as conn:
        request = "POST /api/check HTTP/1.1\r\n" + "\r\n".join(headers) + "\r\n\r\n"
        conn.sendall(request.encode() + body)
        if flush:
            conn.shutdown(socket.SHUT_WR)
        with conn.makefile("rb") as stream:
            return int(stream.readline().split()[1])


@pytest.mark.parametrize(
    "headers,body,status",
    [
        (["Host: evil.example"], b"{}", 403),
        (["Host: LOOP", "Host: evil.example"], b"{}", 403),
        (["Host: LOOP", "Origin: https://evil.example"], b"{}", 403),
        (["Host: LOOP", "Origin: http://LOOP", "Origin: https://evil.example"], b"{}", 403),
        (["Host: LOOP", "Transfer-Encoding: chunked"], b"{}", 400),
        (["Host: LOOP", "Content-Type: text/plain", "Content-Length: 2"], b"{}", 415),
        (["Host: LOOP", "Content-Type: application/json", "Content-Type: text/plain", "Content-Length: 2"], b"{}", 415),
        (["Host: LOOP", "Content-Type: application/json"], b"{}", 400),
        (["Host: LOOP", "Content-Type: application/json", "Content-Length: 2", "Content-Length: 2"], b"{}", 400),
        (["Host: LOOP", "Content-Type: application/json", "Content-Length: +2"], b"{}", 400),
        (["Host: LOOP", "Content-Type: application/json", "Content-Length: 3500001"], b"", 413),
        (["Host: LOOP", "Content-Type: application/json", "Content-Length: 5"], b"{}", 400),
        (["Host: LOOP", "Content-Type: application/json", "Content-Length: 1"], b"\xff", 400),
    ],
)
def test_local_transport_rejects_ambiguous_or_cross_origin_input(loopback, headers, body, status):
    port, handler = loopback
    headers = [h.replace("LOOP", f"127.0.0.1:{port}") for h in headers]
    assert exchange(port, headers, body) == status
    handler.assert_not_called()


def test_local_transport_times_out_truncated_body(loopback):
    port, handler = loopback
    headers = [f"Host: 127.0.0.1:{port}", "Content-Type: application/json", "Content-Length: 3"]
    assert exchange(port, headers, flush=False) == 408
    handler.assert_not_called()


def test_local_transport_accepts_unambiguous_same_origin(loopback):
    port, handler = loopback
    headers = [
        f"Host: 127.0.0.1:{port}", f"Origin: http://127.0.0.1:{port}",
        "Content-Type: application/json; charset=utf-8", "Content-Length: 2",
    ]
    assert exchange(port, headers) == 200
    assert handler.call_args.kwargs == {"local": True}
    assert handler.call_args.args[0]["body"] == "{}"
