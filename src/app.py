"""API Gateway payload v2. The Lambda entry point never accepts demo identities."""

import base64
import json
import os
from datetime import UTC, datetime
from functools import lru_cache

from aws_lambda_powertools import Logger

from engine import (
    BASE,
    DOCS,
    MODES,
    RULE,
    evaluate,
    family,
    order,
    parse,
    permission,
    require,
)
from media import archive, extract, speech
from storage import connect

LOG = Logger(service="kal-school-hai")
database = lru_cache(maxsize=1)(connect)
STATIC = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


def answer(code, value, mime="application/json"):
    binary = isinstance(value, bytes)
    if binary:
        value = base64.b64encode(value).decode()
    elif mime == "application/json":
        value = json.dumps(value, ensure_ascii=False)
    region = os.environ.get("AWS_REGION", "ap-south-1")
    return {
        "statusCode": code,
        "headers": {
            "Content-Type": mime + ("" if binary else "; charset=utf-8"),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": f"default-src 'self'; connect-src 'self' https://cognito-idp.{region}.amazonaws.com; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        },
        "body": value,
        "isBase64Encoded": binary,
    }


def review(payload, user, store, bucket=None):
    doc = order(payload.get("id"))
    check = evaluate(payload)
    key = doc["id"] + "/" + payload["school"]
    prior = store.read(key)
    version = payload.get("version")
    require(type(version) == int and version >= 0)
    mode = payload.get("mode")
    ctx = {
        "reviewed": payload.get("reviewed") is True,
        "exactScope": check["exact"],
        "modePermitted": mode in MODES[doc["senior"]],
        "current": version == prior["version"]
        and payload.get("sha256") == doc["sha256"],
    }
    allowed = permission(doc, user, ctx)
    LOG.info(
        "review",
        extra={"order_id": key, "allowed": allowed, "version": version, "checks": ctx},
    )
    if not allowed:
        return answer(
            409 if not ctx["current"] else 403,
            {"decision": "Deny", "checks": ctx, "version": prior["version"]},
        )
    record = {
        "version": version + 1,
        "mode": mode,
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "order": key,
        "sha256": doc["sha256"],
    }
    if bucket:
        record["snapshot"] = archive(bucket, record)
    update = {**record, "history": [record] + prior["history"][:19]}
    if not store.save(key, version, update):
        return answer(
            409,
            {
                "decision": "Conflict",
                "error": "A newer revision won the write. Reload before approving.",
            },
        )
    return answer(200, {"decision": "Allow", "checks": ctx, "notice": update})


def dispatch(event, local=False):
    rc = event["requestContext"]
    method = rc["http"]["method"]
    path = event["rawPath"]
    if method == "GET" and path in STATIC:
        name, mime = STATIC[path]
        return answer(200, (BASE / "web" / name).read_text(encoding="utf8"), mime)
    if method == "GET" and path == "/api/boot":
        return answer(
            200,
            {
                "orders": list(DOCS.values()),
                "modes": MODES,
                "policy": RULE,
                "local": local,
                "storage": ("DynamoDB Local" if os.getenv("DDB_LOCAL") else "SQLite")
                if local
                else "DynamoDB",
                "client": os.getenv("CLIENT_ID", ""),
                "region": os.getenv("AWS_REGION", "ap-south-1"),
                "polly": not local and os.getenv("POLLY") == "true",
                "bedrock": not local and bool(os.getenv("MODEL_ID")),
            },
        )
    if method != "POST":
        return answer(404, {"error": "Route not found"})
    raw = event.get("body") or "{}"
    require(len(raw) <= 3500000)
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw, validate=True)
    data = json.loads(raw)
    require(type(data) is dict)
    if path == "/api/parse":
        parsed = parse(data.get("text"))
        evaluate({**parsed, "id": data.get("id"), "school": data.get("school")})
        return answer(200, parsed)
    if path == "/api/check":
        return answer(200, evaluate(data))
    claims = rc.get("authorizer", {}).get("jwt", {}).get("claims", {})
    user = {
        "reviewer": claims.get("token_use") == "id"
        and claims.get("custom:reviewer") == "yes",
        "district": claims.get("custom:district", ""),
    }
    if path == "/api/extract":
        if not local and not user["reviewer"]:
            return answer(403, {"error": "Reviewer access required."})
        return answer(200, extract(data, local))
    doc = order(data.get("id"))
    if path == "/api/review":
        if local:
            user = {
                "reviewer": data.get("demoRole") == "reviewer",
                "district": doc["district"],
            }
        return review(data, user, database(), None if local else os.environ["BUCKET"])
    if path in ("/api/family", "/api/voice"):
        require(data.get("school") in ("regular", "council"))
        notice = database().read(doc["id"] + "/" + data["school"])
        if notice.get("sha256", doc["sha256"]) != doc["sha256"]:
            notice = {
                "version": notice["version"],
                "mode": "pending",
                "history": [],
                "invalidated": True,
            }
        info = family(
            doc, data.get("day"), data.get("grade"), data.get("school"), notice["mode"]
        )
        if path == "/api/voice":
            require(not local and os.getenv("POLLY") == "true", "Use device speech.")
            return answer(200, speech(info["hi"]), "audio/mpeg")
        return answer(200, {"notice": notice, "info": info})
    return answer(404, {"error": "Route not found"})


def guarded(event, local=False):
    try:
        return dispatch(event, local)
    except (ValueError, RecursionError) as exc:
        return answer(400, {"error": str(exc)[:160]})
    except Exception as exc:  # noqa: BLE001 - keep backend errors out of HTTP responses
        LOG.error("Service error", extra={"kind": type(exc).__name__})
        return answer(
            503, {"error": "Service unavailable. Check the source or try again."}
        )


def handler(event, context):
    return guarded(event)
