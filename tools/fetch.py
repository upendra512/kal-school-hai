"""Download the public source originals and verify their pinned digests."""

import hashlib
import json
import sys
from pathlib import Path
from urllib.request import urlopen

manifest = json.loads(
    (Path(__file__).resolve().parents[1] / "src/orders.json").read_text(encoding="utf8")
)
if "--calendars" in sys.argv:
    manifest += json.loads(
        (Path(__file__).resolve().parents[1] / "src/calendars.json").read_text(
            encoding="utf8"
        )
    )
    sys.argv.remove("--calendars")
target = Path(sys.argv[1] if len(sys.argv) > 1 else "originals")
target.mkdir(exist_ok=True)
for doc in manifest:
    raw = urlopen(doc["url"], timeout=25).read()
    digest = hashlib.sha256(raw).hexdigest()
    if not raw.startswith(b"%PDF") or digest != doc["sha256"]:
        raise ValueError("Changed source, review manually: " + doc["id"])
    (target / (doc["id"] + ".pdf")).write_bytes(raw)
    print(doc["id"], digest)
