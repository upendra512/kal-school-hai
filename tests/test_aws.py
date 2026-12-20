import base64
import io
import json

import boto3
import pytest
from botocore.response import StreamingBody
from botocore.stub import ANY, Stubber
from moto import mock_aws
from test_engine import VALID

import app
import media


def test_cloud_handler(monkeypatch):
    monkeypatch.delenv("DDB_LOCAL", raising=False)
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("BUCKET", "test-ksh-archive")
    monkeypatch.setenv("TABLE_NAME", "test-notices")
    app.database.cache_clear()
    with mock_aws():
        boto3.client("dynamodb").create_table(
            TableName="test-notices",
            AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
            BillingMode="PAY_PER_REQUEST",
        )
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket="test-ksh-archive")
        event = {
            "rawPath": "/api/review",
            "requestContext": {
                "http": {"method": "POST"},
                "authorizer": {
                    "jwt": {
                        "claims": {
                            "token_use": "id",
                            "sub": "synthetic-staff-subject",
                            "custom:district": "Budaun",
                            "custom:reviewer": "yes",
                        }
                    }
                },
            },
            "body": json.dumps(VALID),
        }
        first = app.handler(event, None)
        assert first["statusCode"] == 200
        assert app.handler(event, None)["statusCode"] == 409
        info = json.loads(first["body"])["notice"]
        assert all(k not in info for k in ("actor", "receipt", "snapshot"))
        audit = app.handler({**event, "rawPath": "/api/audit"}, None)
        assert audit["statusCode"] == 200
        snapshot = json.loads(audit["body"])["history"][0]["snapshot"]
        assert (
            json.load(
                s3.get_object(Bucket="test-ksh-archive", Key=snapshot)["Body"]
            )["mode"]
            == "online"
        )
        event.update(
            rawPath="/api/family",
            body=json.dumps(
                {"id": "bd24", "day": VALID["start"], "school": "regular", "grade": 9}
            ),
        )
        assert json.loads(app.handler(event, None)["body"])["info"]["code"] == "online"
    app.database.cache_clear()


def client(service):
    return boto3.client(
        service,
        region_name="us-east-1",
        aws_access_key_id="stub",
        aws_secret_access_key="stub",
    )


def test_speech_contract(monkeypatch):
    api = client("polly")
    monkeypatch.setattr(media.boto3, "client", lambda service: api)
    with Stubber(api) as stub:
        stub.add_response(
            "synthesize_speech",
            {"AudioStream": StreamingBody(io.BytesIO(b"mp3"), 3)},
            {
                "Text": "कक्षा",
                "OutputFormat": "mp3",
                "VoiceId": "Aditi",
                "Engine": "standard",
                "LanguageCode": "hi-IN",
            },
        )
        assert media.speech("कक्षा") == b"mp3"


@pytest.mark.parametrize(
    "raw", [b"%PDF-1.5 sample", b"\x89PNG\r\n\x1a\nexample", b"\xff\xd8\xffsample"]
)
def test_transcribe_contract(raw, monkeypatch):
    api = client("bedrock-runtime")
    monkeypatch.setenv("MODEL_ID", "amazon.nova-lite-v1:0")
    monkeypatch.setattr(media.boto3, "client", lambda service: api)
    with Stubber(api) as stub:
        stub.add_response(
            "converse",
            {
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [{"text": "public draft"}],
                    }
                },
                "stopReason": "end_turn",
                "usage": {"inputTokens": 1, "outputTokens": 2, "totalTokens": 3},
                "metrics": {"latencyMs": 1},
            },
            {
                "modelId": "amazon.nova-lite-v1:0",
                "messages": ANY,
                "inferenceConfig": ANY,
            },
        )
        assert (
            media.extract({"file": base64.b64encode(raw).decode()}, False)["text"]
            == "public draft"
        )


def test_changed_file_never_receives_hash_match(monkeypatch):
    import hashlib

    raw = b"%PDF-1.5 example"
    monkeypatch.setattr(
        media,
        "DOCS",
        {"known": {"id": "known", "sha256": hashlib.sha256(raw).hexdigest()}},
    )
    monkeypatch.delenv("MODEL_ID", raising=False)

    def check(data):
        return media.extract({"file": base64.b64encode(data).decode()}, False)

    assert check(raw)["match"] == "known"
    with pytest.raises(ValueError, match="disabled"):
        check(raw + b"!")


def test_source_digest_change_invalidates_old_schedule(monkeypatch, tmp_path):
    from storage import Store

    db = Store(tmp_path / "replay.sqlite")
    monkeypatch.setattr(app, "database", lambda: db)
    assert (
        app.review(VALID, {"reviewer": True, "district": "Budaun"}, db)["statusCode"]
        == 200
    )
    monkeypatch.setitem(app.DOCS["bd24"], "sha256", "a" * 64)
    result = app.handler(
        {
            "rawPath": "/api/family",
            "requestContext": {"http": {"method": "POST"}},
            "body": json.dumps(
                {"id": "bd24", "day": VALID["start"], "grade": 9, "school": "regular"}
            ),
        },
        None,
    )
    body = json.loads(result["body"])
    assert body["notice"]["invalidated"] and body["notice"]["mode"] == "pending"
    assert body["info"]["code"] == "choice"


def test_public_paths_do_not_reach_telemetry(monkeypatch):
    from unittest.mock import Mock

    log = Mock()
    monkeypatch.setattr(app, "LOG", log)
    result = app.handler(
        {
            "requestContext": {"http": {"method": "GET"}},
            "rawPath": "/private/anything",
            "body": "sensitive",
        },
        None,
    )
    assert result["statusCode"] == 404
    assert log.info.call_args.kwargs["extra"]["route"] == "web"
    assert "private" not in str(log.mock_calls) and "sensitive" not in str(
        log.mock_calls
    )


def test_stale_audio_fails_before_synthesis(monkeypatch):
    from unittest.mock import Mock

    from test_household import BODY

    db = Mock()
    db.read.return_value = {"version": 2, "mode": "online", "history": []}
    monkeypatch.setattr(app, "database", lambda: db)
    monkeypatch.setenv("POLLY", "true")
    speak = Mock()
    monkeypatch.setattr(app, "speech", speak)
    result = app.handler(
        {
            "requestContext": {"http": {"method": "POST"}},
            "rawPath": "/api/voice",
            "body": json.dumps({**BODY, "grade": 10, "version": 1}),
        },
        None,
    )
    assert result["statusCode"] == 409
    speak.assert_not_called()


@pytest.mark.parametrize(
    "confidence,kind,unsafe",
    [(99, "PRINTED", False), (75, "PRINTED", True), (99, "HANDWRITING", True)],
)
def test_textract_opt_in_and_unverified_candidates(
    monkeypatch, confidence, kind, unsafe
):
    api = client("textract")
    monkeypatch.setattr(media.boto3, "client", lambda service: api)
    raw = b"%PDF-1.5 test"
    req = {"reader": "textract", "file": base64.b64encode(raw).decode()}
    monkeypatch.delenv("TEXTRACT", raising=False)
    with pytest.raises(ValueError):
        media.extract(req, False)
    monkeypatch.setenv("TEXTRACT", "true")
    with Stubber(api) as stub:
        stub.add_response(
            "detect_document_text",
            {
                "Blocks": [
                    {
                        "BlockType": "LINE",
                        "Text": "Budaun classes 1 to 8 24 and 27 January 2024 holiday",
                        "Confidence": 99.0,
                    },
                    {
                        "BlockType": "WORD",
                        "Text": "24",
                        "Confidence": confidence,
                        "TextType": kind,
                    },
                ]
            },
            {"Document": {"Bytes": raw}},
        )
        output = media.extract(req, False)
    assert output["uncertain"] is unsafe
    event = {
        "rawPath": "/api/inspect",
        "requestContext": {"http": {"method": "POST"}},
        "body": json.dumps({**output, "id": "bd24"}),
    }
    report = json.loads(app.handler(event, None)["body"])
    assert not report["verified"]
    assert (report["candidate"] is None) == unsafe
