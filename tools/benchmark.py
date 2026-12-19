"""Measure warm loopback HTTP latency with an isolated DynamoDB Local instance."""

import json
from concurrent.futures import ThreadPoolExecutor
from statistics import median, quantiles
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

root = "http://127.0.0.1:8787/api/"
client = build_opener(ProxyHandler({}))
with client.open(root + "boot", timeout=10) as response:
    boot = json.load(response)
if not boot["local"] or boot["storage"] != "DynamoDB Local":
    raise SystemExit("Start a fresh demo against DynamoDB Local.")
doc = next(d for d in boot["orders"] if d["id"] == "bd24")
payload = json.dumps(
    {
        "id": "bd24",
        "day": "2024-01-24",
        "school": "regular",
        "grades": [6, 10],
        "sha256": doc["sha256"],
    }
).encode()


def lookup(_):
    request = Request(
        root + "household", data=payload, headers={"Content-Type": "application/json"}
    )
    start = perf_counter()
    with client.open(request, timeout=10) as response:
        result = json.load(response)
    ms = (perf_counter() - start) * 1000
    if [r["code"] for r in result["children"]] != ["holiday", "choice"]:
        raise ValueError("Expected an unmodified demo database")
    return ms


for i in range(5):
    lookup(i)
with ThreadPoolExecutor(max_workers=4) as pool:
    values = list(pool.map(lookup, range(1000)))
print(
    json.dumps(
        {
            "requests": len(values),
            "workers": 4,
            "p50_ms": round(median(values), 2),
            "p95_ms": round(quantiles(values, n=100, method="inclusive")[94], 2),
            "max_ms": round(max(values), 2),
        }
    )
)
