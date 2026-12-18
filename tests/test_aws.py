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
        assert (
            json.load(
                s3.get_object(Bucket="test-ksh-archive", Key=info["snapshot"])["Body"]
            )["mode"]
            == "online"
        )
        event.update(
            rawPath="/api/family",
            body=json.dumps(
                dict(id="bd24", day=VALID["start"], school="regular", grade=9)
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
            dict(
                Text="कक्षा",
                OutputFormat="mp3",
                VoiceId="Aditi",
                Engine="standard",
                LanguageCode="hi-IN",
            ),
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
            dict(
                output={
                    "message": {
                        "role": "assistant",
                        "content": [{"text": "public draft"}],
                    }
                },
                stopReason="end_turn",
                usage=dict(inputTokens=1, outputTokens=2, totalTokens=3),
                metrics=dict(latencyMs=1),
            ),
            {
                "modelId": "amazon.nova-lite-v1:0",
                "messages": ANY,
                "inferenceConfig": ANY,
            },
        )
        assert (
            media.extract(dict(file=base64.b64encode(raw).decode()), False)["text"]
            == "public draft"
        )
