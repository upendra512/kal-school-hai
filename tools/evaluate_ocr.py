"""Run an honest synthetic image test and an optional stress test of original scans."""

import argparse
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import media
from engine import DOCS, parse
from inspection import inspect


def evaluate(args):
    for language, font_path in (("en", args.english), ("hi", args.hindi)):
        font = ImageFont.truetype(font_path, 36)
        for n in range(12):
            high = [8, 10, 12][n % 3]
            op = ["and", "to"][(n // 3) % 2]
            year = 2024 if n < 6 else 2025
            if language == "en":
                claim = f"Budaun classes 1 to {high} 24 {op} 27 January {year} holiday"
            else:
                join = "व" if op == "and" else "से"
                claim = f"बदायूँ कक्षा 1 से {high} तक 24 {join} 27 जनवरी {year} को छुट्टी।"
            image = Image.new("RGB", (int(font.getlength(claim)) + 96, 140), "white")
            ImageDraw.Draw(image).text((44, 38), claim, font=font, fill="#222222")
            buf = io.BytesIO()
            image.save(buf, "PNG")
            result = media.extract(
                {"file": base64.b64encode(buf.getvalue()).decode()}, True
            )
            extracted = inspect(result["text"], "bd24")
            expected = parse(claim)
            assert not extracted["verified"]
            yield {
                "case": f"{language}-{n + 1:02}",
                "expected": expected,
                "actual": extracted["candidate"],
                "outcome": "exact"
                if extracted["candidate"] == expected
                else "manual"
                if extracted["candidate"] is None
                else "wrong_candidate",
            }
    if args.originals:
        for key, d in DOCS.items():
            raw = (args.originals / (key + ".pdf")).read_bytes()
            result = media.extract({"file": base64.b64encode(raw).decode()}, True)
            assert result.get("match") == key
            # Deliberately bypass recognition to measure real scan limitations.
            scan = inspect(media.local_ocr(raw, "pdf"), key)
            visible = {f["value"] for f in scan["fields"] if f["field"] == "Date"}
            yield {
                "case": key,
                "digest_match": True,
                "manual": scan["candidate"] is None,
                "found_boundary_dates": all(
                    v in visible for v in [d["dates"][0], d["dates"][-1]]
                ),
                "warnings": scan["flags"],
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--english", default="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    parser.add_argument(
        "--hindi",
        default="/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    )
    parser.add_argument("--originals", type=Path)
    for row in evaluate(parser.parse_args()):
        print(json.dumps(row, ensure_ascii=False), flush=True)
