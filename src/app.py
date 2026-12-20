"""API Gateway payload v2. The Lambda entry point never accepts demo identities."""

import base64
import hashlib
import json
import math
import os
import re
from datetime import UTC, datetime
from functools import lru_cache
from time import perf_counter

from aws_lambda_powertools import Logger

import bulletins
from engine import (
    BASE,
    DOCS,
    MODES,
    NAMES,
    RULE,
    directory,
    evaluate,
    expand,
    family,
    order,
    parse,
    permission,
    require,
)
from inspection import inspect
from media import archive, extract, speech
from storage import connect

LOG = Logger(service="kal-school-hai")
database = lru_cache(maxsize=1)(connect)
MAX_BODY = 3_500_000
STATIC = {
    "/": ("home.html", "text/html"),
    "/study.js": ("study.js", "text/javascript"),
    "/home.js": ("home.js", "text/javascript"),
    "/home.css": ("home.css", "text/css"),
    "/staff": ("index.html", "text/html"),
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
            "Content-Security-Policy": f"default-src 'self'; connect-src 'self' https://cognito-idp.{region}.amazonaws.com; media-src 'self' blob:; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        },
        "body": value,
        "isBase64Encoded": binary,
    }


def public_notice(record):
    visible = {"version", "mode", "event", "time", "order", "sha256", "invalidated"}
    safe = {k: v for k, v in record.items() if k in visible}
    if "history" in record:
        safe["history"] = [
            {k: v for k, v in item.items() if k in visible}
            for item in record["history"]
        ]
    return safe


def request_body(event):
    """Accept only an unambiguous, bounded UTF-8 JSON object."""

    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError("Duplicate JSON field")
            obj[key] = value
        return obj

    def finite(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Non-finite JSON number")
        return number

    try:
        raw = event.get("body")
        require(isinstance(raw, str) and len(raw) <= MAX_BODY)
        encoded = event.get("isBase64Encoded", False)
        require(type(encoded) is bool)
        if encoded:
            raw = base64.b64decode(raw, validate=True).decode("utf-8")
        require(len(raw.encode("utf-8")) <= MAX_BODY)
        data = json.loads(
            raw, object_pairs_hook=unique, parse_float=finite, parse_constant=finite
        )
        require(type(data) is dict)
        # Escaped lone surrogates can parse successfully but cannot be encoded
        # in a UTF-8 response or stored as a valid document.
        json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return data
    except (ValueError, UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError("Use a valid UTF-8 JSON object with unique fields.") from exc


def reviewer_identity(context):
    """The gateway validates the JWT; the handler still checks its staff claims."""
    auth = context.get("authorizer")
    jwt = auth.get("jwt") if isinstance(auth, dict) else None
    claims = jwt.get("claims") if isinstance(jwt, dict) else None
    if not isinstance(claims, dict):
        claims = {}
    subject = claims.get("sub")
    district = claims.get("custom:district")
    reviewer = (
        claims.get("token_use") == "id"
        and claims.get("custom:reviewer") == "yes"
        and isinstance(subject, str)
        and re.fullmatch("[A-Za-z0-9-]{1,128}", subject) is not None
        and isinstance(district, str)
        and district in NAMES
    )
    return {"reviewer": reviewer, "district": district if reviewer else ""}, subject


def review(payload, user, store, bucket=None, subject="local"):
    doc = order(payload.get("id"))
    check = evaluate(payload)
    key = doc["id"] + "/" + payload["school"]
    version = payload.get("version")
    require(type(version) == int and 0 <= version < 2**53 - 1)
    mode = payload.get("mode")
    request_id = payload.get("requestId")
    receipt = None
    if request_id is not None:
        require(
            isinstance(request_id, str)
            and re.fullmatch("[a-zA-Z0-9-]{16,64}", request_id)
        )
        # Only the immediately preceding, identical operation can be replayed.
        serial = json.dumps([subject, payload], sort_keys=True, separators=(",", ":"))
        receipt = hashlib.sha256(serial.encode()).hexdigest()

    prior = store.read(key)

    def repeated(item):
        return bool(
            receipt
            and item.get("receipt") == receipt
            and item["version"] == version + 1
            and item.get("sha256") == doc["sha256"]
        )

    withdrawal = mode == "withdrawn"
    can_withdraw = withdrawal and (
        repeated(prior)
        or (
            prior["version"] > 0
            and prior["mode"] not in ("pending", "withdrawn")
            and prior.get("sha256") == doc["sha256"]
        )
    )
    ctx = {
        "reviewed": payload.get("reviewed") is True,
        "exactScope": check["exact"],
        "modePermitted": mode in MODES[doc["senior"]] or can_withdraw,
        "current": (version == prior["version"] or repeated(prior))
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

    def accepted(item, replay):
        return answer(
            200,
            {
                "decision": "Allow",
                "checks": ctx,
                "notice": public_notice(item),
                "replay": replay,
            },
        )

    if repeated(prior):
        return accepted(prior, True)
    record = {
        "version": version + 1,
        "mode": mode,
        "actor": "demo"
        if subject == "local"
        else hashlib.sha256(subject.encode()).hexdigest()[:16],
        "event": "withdrawn" if withdrawal else "corrected" if version else "published",
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "order": key,
        "sha256": doc["sha256"],
    }
    if bucket:
        record["snapshot"] = archive(bucket, record)
    update = {**record, "history": [record] + prior["history"][:19]}
    if receipt:
        update["receipt"] = receipt
    if not store.save(key, version, update):
        if receipt:
            winner = store.read(key)
            if repeated(winner):
                return accepted(winner, True)
        return answer(
            409,
            {
                "decision": "Conflict",
                "error": "A newer revision won the write. Reload before approving.",
            },
        )
    return accepted(update, False)


def dispatch(event, local=False):
    rc = event["requestContext"]
    method = rc["http"]["method"]
    path = event["rawPath"]
    if method == "GET" and path in STATIC:
        name, mime = STATIC[path]
        return answer(200, (BASE / "web" / name).read_text(encoding="utf8"), mime)
    if method == "GET" and path == "/api/directory":
        return answer(
            200, {**directory(), "polly": not local and os.getenv("POLLY") == "true"}
        )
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
                "textract": not local and os.getenv("TEXTRACT") == "true",
                "bedrock": not local and bool(os.getenv("MODEL_ID")),
            },
        )
    if method != "POST" or path not in POST_ROUTES:
        return answer(404, {"error": "Route not found"})
    data = request_body(event)
    if path == "/api/inspect":
        return answer(
            200,
            inspect(
                data.get("text"),
                data.get("id"),
                data.get("truncated") is True,
                data.get("uncertain") is True,
            ),
        )
    if path == "/api/parse":
        parsed = parse(data.get("text"))
        evaluate({**parsed, "id": data.get("id"), "school": data.get("school")})
        return answer(200, parsed)
    if path == "/api/check":
        return answer(200, evaluate(data))
    user, subject = reviewer_identity(rc)
    if path == "/api/extract":
        if not local and not user["reviewer"]:
            return answer(403, {"error": "Reviewer access required."})
        return answer(200, extract(data, local))
    doc = order(data.get("id"))
    if path == "/api/audit":
        require(data.get("school") in ("regular", "council"))
        if not local and not (user["reviewer"] and user["district"] == doc["district"]):
            return answer(403, {"error": "District reviewer required."})
        key = doc["id"] + "/" + data["school"]
        stored = database().read(key)
        delivery = None
        if not local and os.getenv("BULLETINS"):
            item = (
                bulletins.client()
                .get_item(
                    TableName=os.environ["BULLETINS"],
                    Key={"id": {"S": key}},
                    ConsistentRead=True,
                )
                .get("Item")
            )
            delivery = (
                int(item["version"]["N"])
                if item and item["source"]["S"] == doc["sha256"]
                else 0
            )
        return answer(
            200,
            {
                "history": stored["history"],
                "ledgerVersion": delivery,
                "invalidated": stored.get("sha256", doc["sha256"]) != doc["sha256"],
            },
        )
    if path == "/api/review":
        if local:
            user = {
                "reviewer": data.get("demoRole") == "reviewer",
                "district": doc["district"],
            }
        elif not (user["reviewer"] and user["district"] == doc["district"]):
            return answer(403, {"error": "District reviewer required."})
        return review(
            data,
            user,
            database(),
            None if local else os.environ["BUCKET"],
            "local" if local else subject,
        )
    if path in ("/api/family", "/api/voice", "/api/household"):
        require(data.get("school") in ("regular", "council"))
        expand(data.get("day"), data.get("day"), "pair")
        if path == "/api/household":
            grades = data.get("grades")
            require(
                type(grades) is list
                and 1 <= len(grades) <= 2
                and all(type(g) is int and 1 <= g <= 12 for g in grades)
            )
            if data.get("sha256") != doc["sha256"]:
                return answer(
                    409,
                    {"error": "Source changed. Refresh to view the revised document."},
                )
        else:
            grade = data.get("grade")
            require(type(grade) is int and 1 <= grade <= 12)
        if path == "/api/voice":
            require(not local and os.getenv("POLLY") == "true", "Use device speech.")
            if (
                type(data.get("version")) is not int
                or data["version"] < 0
                or data.get("sha256") != doc["sha256"]
            ):
                return answer(
                    409, {"error": "Refresh the displayed answer before listening."}
                )
        notice = database().read(doc["id"] + "/" + data["school"])
        if notice.get("sha256", doc["sha256"]) != doc["sha256"]:
            notice = {
                "version": notice["version"],
                "mode": "pending",
                "history": [],
                "invalidated": True,
            }
        notice = public_notice(notice)
        if path == "/api/household":
            children = [
                family(doc, data.get("day"), g, data["school"], notice["mode"])
                for g in grades
            ]
            return answer(200, {"notice": notice, "children": children})
        info = family(
            doc, data.get("day"), data.get("grade"), data.get("school"), notice["mode"]
        )
        if path == "/api/voice":
            if data["version"] != notice["version"]:
                return answer(
                    409, {"error": "Refresh the displayed answer before listening."}
                )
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


ROUTES = frozenset(
    {
        "/api/boot",
        "/api/directory",
        "/api/check",
        "/api/inspect",
        "/api/parse",
        "/api/household",
        "/api/family",
        "/api/voice",
        "/api/review",
        "/api/audit",
        "/api/extract",
    }
)
POST_ROUTES = ROUTES - {"/api/boot", "/api/directory"}


def logged_request(event, local=False):
    start = perf_counter()
    response = guarded(event, local=local)
    path = event.get("rawPath")
    # Never log a raw, user-controlled URL, request body, token or query string.
    LOG.info(
        "request",
        extra={
            "route": path if isinstance(path, str) and path in ROUTES else "web",
            "http_status": response["statusCode"],
            "elapsed_ms": round((perf_counter() - start) * 1000, 2),
        },
    )
    return response


def handler(event, context):
    return logged_request(event)
