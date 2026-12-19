import json

import boto3
import pytest
from moto import mock_aws
from test_engine import STAFF, VALID

import app
import bulletins
from storage import Store


@pytest.fixture()
def workflow(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("TABLE_NAME", "notices")
    monkeypatch.setenv("BULLETINS", "ledger")
    with mock_aws():
        db = boto3.resource("dynamodb")
        for name in ["notices", "ledger"]:
            db.create_table(
                TableName=name,
                KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST",
            )
        store = Store(table=db.Table("notices"))
        app.review(VALID, STAFF, store)
        bulletins.client.cache_clear()
        yield store, db.Table("ledger")
        bulletins.client.cache_clear()


def message(key="bd24/regular"):
    return json.dumps({"eventName": "MODIFY", "dynamodb": {"Keys": {"id": {"S": key}}}})


def test_simulated_sqs_partial_failures_and_latest_only(workflow):
    store, ledger = workflow
    sqs = boto3.client("sqs")
    url = sqs.create_queue(QueueName="events")["QueueUrl"]
    for body in [message(), message(), "malformed"]:
        sqs.send_message(QueueUrl=url, MessageBody=body)
    msgs = sqs.receive_message(QueueUrl=url, MaxNumberOfMessages=10)["Messages"]
    records = [{"body": m["Body"], "messageId": m["MessageId"]} for m in msgs]
    failed = next(m["messageId"] for m in records if m["body"] == "malformed")
    assert bulletins.handler({"Records": records}, None) == {
        "batchItemFailures": [{"itemIdentifier": failed}]
    }
    key = {"id": "bd24/regular"}
    first = ledger.get_item(Key=key)["Item"]
    assert first["version"] == 1 and first["mode"] == "online"
    assert set(first) == {"id", "mode", "version", "source", "issued"}
    assert (
        app.review({**VALID, "version": 1, "mode": "withdrawn"}, STAFF, store)[
            "statusCode"
        ]
        == 200
    )
    assert (
        bulletins.project(bulletins.client(), "notices", "ledger", key["id"])
        == "updated"
    )
    assert (
        bulletins.project(bulletins.client(), "notices", "ledger", key["id"])
        == "duplicate"
    )
    assert ledger.get_item(Key=key)["Item"]["mode"] == "withdrawn"


@pytest.mark.parametrize(
    "key", ["bogus/regular", "bd24/bad", "wrong", "bd24/regular/bad"]
)
def test_unrecognized_key_retries_only_bad_record(workflow, key):
    assert bulletins.handler(
        {
            "Records": [
                {"messageId": "1", "body": message(key)},
                {"messageId": "2", "body": message()},
            ]
        },
        None,
    ) == {"batchItemFailures": [{"itemIdentifier": "1"}]}


def test_changed_source_cannot_emit(workflow, monkeypatch):
    _, ledger = workflow
    monkeypatch.setitem(app.DOCS["bd24"], "sha256", "new")
    assert (
        bulletins.project(bulletins.client(), "notices", "ledger", "bd24/regular")
        == "source_changed"
    )
    assert ledger.scan()["Count"] == 0


def test_out_of_order_cannot_downgrade_projection(workflow):
    _, ledger = workflow
    ledger.put_item(Item={"id": "bd24/regular", "version": 7})
    assert (
        bulletins.project(bulletins.client(), "notices", "ledger", "bd24/regular")
        == "duplicate"
    )
    assert ledger.get_item(Key={"id": "bd24/regular"})["Item"]["version"] == 7
