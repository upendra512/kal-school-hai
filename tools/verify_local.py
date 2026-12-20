"""Black-box checks of the actual local AWS stack, not a mocked storage client."""

import json
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import boto3

ROOT = "http://127.0.0.1:8787/api/"


def call(route, body=None, *, raw=None):
    request = Request(
        ROOT + route,
        data=raw if raw is not None else None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=15) as response:
            return response.status, json.load(response)
    except HTTPError as response:
        return response.code, json.load(response)


def verify():
    code, boot = call("boot")
    assert code == 200 and boot["local"] and boot["storage"] == "DynamoDB Local"
    assert not any(boot[k] for k in ("polly", "textract", "bedrock"))
    doc = next(d for d in boot["orders"] if d["id"] == "bd24")
    key = {"id": doc["id"], "school": "regular", "sha256": doc["sha256"]}
    query = {**key, "day": doc["dates"][0], "grades": [6, 10]}
    valid = {
        **key,
        "district": doc["district"],
        "low": 1,
        "high": 8,
        "start": doc["dates"][0],
        "end": doc["dates"][-1],
        "kind": "pair",
        "mode": "online",
        "version": 0,
        "demoRole": "reviewer",
        "reviewed": True,
        "requestId": "local-verification-0001",
    }
    checks = []

    def checked(name, condition):
        assert condition, name
        checks.append(name)

    def household(version, codes):
        status, data = call("household", query)
        return (
            status == 200
            and data["notice"]["version"] == version
            and [c["code"] for c in data["children"]] == codes
            and all(k not in data["notice"] for k in ("receipt", "actor", "snapshot"))
        )

    checked("fresh archive reads", household(0, ["holiday", "choice"]))
    status, grid = call("check", {**valid, "high": 12, "kind": "range"})
    checked(
        "32 unsupported claims of 48",
        status == 200 and grid["unsupported"] == 32 and grid["total"] == 48,
    )
    checked(
        "Cedar denies unsupported scope",
        call("review", {**valid, "high": 12})[0] == 403,
    )
    checked(
        "Cedar denies non-reviewer",
        call("review", {**valid, "demoRole": "viewer"})[0] == 403,
    )
    checked(
        "duplicate JSON approval fields are rejected",
        call("review", raw=(json.dumps(valid)[:-1] + ', "version": 0}').encode())[0] == 400,
    )
    checked(
        "invalid household grade is rejected",
        call("household", {**query, "grades": [True, 10]})[0] == 400,
    )
    checked(
        "unknown POST endpoint returns 404",
        call("not-a-route", {"id": doc["id"]})[0] == 404,
    )
    checked("denials do not mutate data", household(0, ["holiday", "choice"]))
    first_status, first = call("review", valid)
    checked("Cedar permits exact scope", first_status == 200 and not first["replay"])
    checked(
        "approval response excludes private audit metadata",
        all(k not in first["notice"] for k in ("receipt", "actor", "snapshot")),
    )
    checked("two children share one revision", household(1, ["holiday", "online"]))
    status, retry = call("review", valid)
    checked(
        "identical retry does not advance revision",
        status == 200 and retry["replay"] and retry["notice"]["version"] == 1,
    )
    checked(
        "stale approval rejected", call("review", {**valid, "mode": "campus"})[0] == 409
    )
    # Two requests at version one; exactly one conditional write can succeed.
    edits = [
        {
            **valid,
            "version": 1,
            "mode": mode,
            "requestId": f"local-verification-race-{idx}",
        }
        for idx, mode in enumerate(("campus", "online"))
    ]
    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda edit: call("review", edit), edits))
    checked(
        "competing DynamoDB writes",
        sorted(status for status, _ in outcomes) == [200, 409],
    )
    checked(
        "stale source pin is rejected",
        call("household", {**query, "sha256": "old"})[0] == 409,
    )
    checked(
        "withdrawal",
        call(
            "review",
            {
                **valid,
                "version": 2,
                "mode": "withdrawn",
                "requestId": "local-verification-withdraw",
            },
        )[0]
        == 200,
    )
    checked(
        "withdrawn schedule returns to source clause",
        household(3, ["holiday", "choice"]),
    )
    status, data = call("household", {**query, "day": "2024-01-25"})
    checked(
        "omitted date remains unknown",
        status == 200
        and [c["code"] for c in data["children"]] == ["outside", "outside"],
    )
    # Independent read of the real local DynamoDB endpoint, using non-secret dummy credentials.
    table = boto3.resource(
        "dynamodb",
        region_name="ap-south-1",
        endpoint_url="http://127.0.0.1:8000",
        aws_access_key_id="LOCALONLY",
        aws_secret_access_key="LOCALONLY",
    ).Table("KalSchoolHai")
    item = table.get_item(Key={"id": "bd24/regular"}, ConsistentRead=True)["Item"]
    saved = json.loads(item["body"])
    checked(
        "independent DynamoDB Local read verifies committed history",
        item["version"] == saved["version"] == 3
        and saved["mode"] == "withdrawn"
        and [r["version"] for r in saved["history"]] == [3, 2, 1],
    )
    return {
        "storage": boot["storage"],
        "policy": "Cedar",
        "checks": checks,
        "passed": len(checks),
        "cloud_calls": False,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
