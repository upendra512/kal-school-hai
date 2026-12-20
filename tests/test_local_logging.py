"""Local and Lambda request telemetry must not record arbitrary URLs or payloads."""

from unittest.mock import Mock

import app


def test_local_request_log_is_allowlisted(monkeypatch):
    logger = Mock()
    monkeypatch.setattr(app, "LOG", logger)
    event = {
        "rawPath": "/secret-user-input",
        "requestContext": {"http": {"method": "GET"}},
        "body": "private draft",
    }
    result = app.logged_request(event, local=True)
    assert result["statusCode"] == 404
    fields = logger.info.call_args.kwargs["extra"]
    assert fields["route"] == "web"
    assert fields["http_status"] == 404 and fields["elapsed_ms"] >= 0
    assert set(fields) == {"route", "http_status", "elapsed_ms"}
    assert "secret-user-input" not in repr(logger.info.call_args)
    assert "private draft" not in repr(logger.info.call_args)


def test_local_boot_logging_preserves_demo_boundary(monkeypatch):
    logger = Mock()
    monkeypatch.setattr(app, "LOG", logger)
    result = app.logged_request(
        {"rawPath": "/api/boot", "requestContext": {"http": {"method": "GET"}}},
        local=True,
    )
    assert result["statusCode"] == 200
    assert '"local": true' in result["body"]
    assert logger.info.call_args.kwargs["extra"]["route"] == "/api/boot"
