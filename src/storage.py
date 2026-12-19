"""Optimistic compare-and-swap. One small item per district order, no child records."""

import json
import os
import sqlite3
from contextlib import closing
from threading import Lock

import boto3


class Store:
    def __init__(self, path="school.sqlite", table=None):
        self.path = path
        self.table = table
        if not self.table:
            with closing(sqlite3.connect(path)) as db, db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS notices(id TEXT PRIMARY KEY, version INTEGER, body TEXT)"
                )

    def read(self, key):
        if self.table:
            item = self.table.get_item(Key={"id": key}, ConsistentRead=True).get("Item")
            body = item and item["body"]
        else:
            with closing(sqlite3.connect(self.path)) as db:
                row = db.execute(
                    "SELECT body FROM notices WHERE id=?", (key,)
                ).fetchone()
                body = row and row[0]
        return (
            json.loads(body)
            if body
            else {"version": 0, "mode": "pending", "history": []}
        )

    def save(self, key, previous, new):
        body = json.dumps(new)
        if self.table:
            params = {
                "Item": {"id": key, "version": previous + 1, "body": body},
                "ConditionExpression": "attribute_not_exists(id)",
            }
            if previous:
                params.update(
                    ConditionExpression="#v = :prev",
                    ExpressionAttributeNames={"#v": "version"},
                    ExpressionAttributeValues={":prev": previous},
                )
            try:
                self.table.put_item(**params)
            except self.table.meta.client.exceptions.ConditionalCheckFailedException:
                return False
            return True
        with closing(sqlite3.connect(self.path)) as db, db:
            if previous:
                cur = db.execute(
                    "UPDATE notices SET body=?,version=version+1 WHERE id=? AND version=?",
                    (body, key, previous),
                )
            else:
                cur = db.execute(
                    "INSERT OR IGNORE INTO notices VALUES(?,1,?)", (key, body)
                )
            return cur.rowcount == 1


_bootstrap = Lock()


def connect():
    # The local HTTP server may race its first dashboard requests.
    with _bootstrap:
        return _connect()


def _connect():
    endpoint = os.getenv("DDB_LOCAL")
    if endpoint:
        if endpoint != "http://127.0.0.1:8000":
            raise ValueError("Unexpected local endpoint")
        client = boto3.resource(
            "dynamodb",
            region_name="ap-south-1",
            endpoint_url=endpoint,
            aws_access_key_id="LOCALONLY",
            aws_secret_access_key="LOCALONLY",
        )
        table = client.Table("KalSchoolHai")
        try:
            table.load()
        except client.meta.client.exceptions.ResourceNotFoundException:
            table = client.create_table(
                TableName=table.name,
                KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST",
            )
            table.wait_until_exists()
        return Store(table=table)
    if os.getenv("TABLE_NAME"):
        return Store(table=boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"]))
    return Store(os.getenv("SCHOOL_DB", "school.sqlite"))
