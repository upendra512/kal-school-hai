"""Build a portable SAM release from a clean, pinned Linux x86_64 dependency directory."""

import hashlib
import sys
import tempfile
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
files = [
    "app.py",
    "bulletins.py",
    "engine.py",
    "inspection.py",
    "media.py",
    "storage.py",
    "orders.json",
    "calendars.json",
    "review.cedar",
    "web/home.html",
    "web/home.css",
    "web/home.js",
    "web/study.js",
    "web/index.html",
    "web/app.js",
    "web/style.css",
]


def write_entry(archive, name, body, compression=zipfile.ZIP_STORED):
    """Same input bytes produce the same archive on the same toolchain."""
    info = zipfile.ZipInfo(str(name).replace("\\", "/"), date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    info.compress_type = compression
    archive.writestr(info, body)


def build(dependencies, destination):
    if not list((dependencies / "cedarpy").glob("*cpython-312-x86_64-linux-gnu.so")):
        raise ValueError("Expected CPython 3.12 x86_64 Linux Cedar dependencies")
    with tempfile.TemporaryDirectory() as tmp:
        bundle = Path(tmp) / "lambda.zip"
        with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for path in sorted(dependencies.rglob("*")):
                name = path.relative_to(dependencies)
                if (
                    not path.is_file()
                    or "bin" in name.parts
                    or "__pycache__" in name.parts
                    or path.suffix == ".pyc"
                ):
                    continue
                if (
                    path.is_symlink()
                    or path.name.startswith(".env")
                    or (
                        path.suffix in (".pem", ".key")
                        and (
                            name.as_posix() != "botocore/cacert.pem"
                            or b"PRIVATE KEY" in path.read_bytes()
                        )
                    )
                    or str(name) in files
                ):
                    raise ValueError("Unexpected dependency: " + str(name))
                write_entry(z, name.as_posix(), path.read_bytes(), zipfile.ZIP_DEFLATED)
            for name in sorted(files):
                write_entry(z, name, (root / "src" / name).read_bytes(), zipfile.ZIP_DEFLATED)
        template = (root / "template.yaml").read_text(encoding="utf8")
        assert template.count("CodeUri: src/") == 2
        parts = {
            "template.yaml": template.replace(
                "CodeUri: src/", "CodeUri: lambda.zip"
            ).encode(),
            "lambda.zip": bundle.read_bytes(),
            "__main__.py": (root / "tools/deploy_release.py").read_bytes(),
            "tools/reviewer.py": (root / "tools/reviewer.py").read_bytes(),
            "DEPLOY.md": (root / "docs/DEPLOY.md").read_bytes(),
        }
        with zipfile.ZipFile(destination, "w") as out:
            for name, body in sorted(parts.items()):
                write_entry(out, name, body)
            write_entry(
                out,
                "SHA256SUMS",
                "".join(
                    hashlib.sha256(body).hexdigest() + "  " + name + "\n"
                    for name, body in sorted(parts.items())
                ),
            )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
