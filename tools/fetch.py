"""Download or offline-verify public source PDFs against pinned digests."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MAX_PDF = 20_000_000


def documents(calendars=False):
    paths = [ROOT / "src/orders.json"]
    if calendars:
        paths.append(ROOT / "src/calendars.json")
    return [row for path in paths for row in json.loads(path.read_text(encoding="utf8"))]


def check(raw, doc):
    digest = hashlib.sha256(raw).hexdigest()
    if not (len(raw) <= MAX_PDF and raw.startswith(b"%PDF") and digest == doc["sha256"]):
        raise ValueError("Changed source, review manually: " + doc["id"])
    return digest


def verify_sources(manifest, target, *, verify_only=False):
    target = Path(target)
    if not verify_only:
        target.mkdir(parents=True, exist_ok=True)
    seen = set()
    names = []
    # Never overwrite or interpret arbitrary paths from a malformed manifest.
    for doc in manifest:
        source = doc["id"]
        if not re.fullmatch(r"[a-z0-9-]+", source) or source in seen:
            raise ValueError("Invalid or duplicate source ID")
        seen.add(source)
        names.append((doc, target / (source + ".pdf")))

    verified = []
    for doc, path in names:
        if verify_only:
            if not path.is_file():
                raise ValueError("Missing pinned PDF: " + doc["id"])
            with path.open("rb") as file:
                raw = file.read(MAX_PDF + 1)
            digest = check(raw, doc)
        else:
            with urlopen(doc["url"], timeout=25) as response:
                raw = response.read(MAX_PDF + 1)
            digest = check(raw, doc)
            # A failed/downloading process must not replace a good local original.
            with tempfile.NamedTemporaryFile(dir=target, delete=False) as file:
                temporary = Path(file.name)
                try:
                    file.write(raw)
                    file.flush()
                    file.close()
                    os.replace(temporary, path)
                finally:
                    temporary.unlink(missing_ok=True)
        verified.append({"id": doc["id"], "sha256": digest})
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, nargs="?", default=Path("originals"))
    parser.add_argument("--calendars", action="store_true")
    parser.add_argument("--verify-only", action="store_true", help="Check local files without network access or writes")
    args = parser.parse_args()
    try:
        results = verify_sources(documents(args.calendars), args.target, verify_only=args.verify_only)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Source check failed: {exc}\n")
    for item in results:
        print(item["id"], item["sha256"])
    print(f"{len(results)} pinned PDF digests matched.")


if __name__ == "__main__":
    main()
