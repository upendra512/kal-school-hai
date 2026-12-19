"""Build an offline family replay. Source PDFs stay on government hosts."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from engine import BASE, directory


def build():
    def read(name):
        return (BASE / "web" / name).read_text(encoding="utf8")

    html = read("home.html")
    payload = json.dumps(
        directory(), ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    html = html.replace(
        '<link rel="stylesheet" href="/home.css" />',
        "<style>" + read("home.css") + "</style>",
    )
    html = html.replace(
        '<script src="/home.js"></script>',
        "<script>window.ARCHIVE="
        + payload
        + ";</script><script>"
        + read("home.js")
        + "</script>",
    )
    html = html.replace(
        '<script src="/study.js"></script>', "<script>" + read("study.js") + "</script>"
    )
    if 'src="/' in html or 'href="/home.' in html:
        raise ValueError("Unbundled dependency")
    # Remove indentation in this static template without changing strings.
    return "\n".join(line.lstrip() for line in html.splitlines())


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build(), encoding="utf8")
