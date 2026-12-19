"""Project committed school revisions into a private delivery ledger.

EventBridge Pipes sends only a DynamoDB key to SQS. A retry always re-reads
the current decision, so delayed deliveries can skip superseded schedules.
"""

import json
import os
from functools import lru_cache

import boto3
from aws_lambda_powertools import Logger
from botocore.exceptions import ClientError

from engine import MODES, order, require

LOG = Logger(service="kal-school-bulletins")


@lru_cache(maxsize=1)
def client():
    return boto3.client("dynamodb")


def project(db, source, ledger, key):
    notice_id, school = key.split("/")
    doc = order(notice_id)
    require(school in ("regular", "council"))
    item = db.get_item(
        TableName=source, Key={"id": {"S": key}}, ConsistentRead=True
    ).get("Item")
    if not item:
        return "gone"
    body = json.loads(item["body"]["S"])
    version = int(item["version"]["N"])
    require(body["order"] == key and version == body["version"] and version > 0)
    if body["sha256"] != doc["sha256"]:
        return "source_changed"
    require(body["mode"] in [*MODES[doc["senior"]], "withdrawn"])
    try:
        db.put_item(
            TableName=ledger,
            Item={
                "id": {"S": key},
                "version": {"N": str(version)},
                "mode": {"S": body["mode"]},
                "issued": {"S": body["time"]},
                "source": {"S": doc["sha256"]},
            },
            ConditionExpression="attribute_not_exists(#v) OR #v < :v",
            ExpressionAttributeNames={"#v": "version"},
            ExpressionAttributeValues={":v": {"N": str(version)}},
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return "duplicate"
        raise
    return "updated"


def handler(event, context):
    failures = []
    for message in event["Records"]:
        try:
            record = json.loads(message["body"])
            key = record["dynamodb"]["Keys"]["id"]["S"]
            state = project(
                client(), os.environ["TABLE_NAME"], os.environ["BULLETINS"], key
            )
            LOG.info("bulletin", extra={"outcome": state})
        except Exception as exc:  # noqa: BLE001 - isolate every failed SQS record
            LOG.error("retry", extra={"kind": type(exc).__name__})
            failures.append({"itemIdentifier": message["messageId"]})
    return {"batchItemFailures": failures}
