"""Check a locally built Lambda bundle in an isolated Python interpreter."""

import argparse
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from deploy_release import verify_release
from release import files, root

SMOKE = r"""
import json
import sys
from pathlib import Path

bundle = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(bundle))
import app
import boto3
import bulletins
import cedarpy
import aws_lambda_powertools

for mod in (app, boto3, bulletins, cedarpy, aws_lambda_powertools):
    assert Path(mod.__file__).resolve().is_relative_to(bundle), mod.__name__

def invoke(path, body=None):
    result = app.handler(
        {
            "requestContext": {"http": {"method": "POST" if body is not None else "GET"}},
            "rawPath": path,
            "body": json.dumps(body) if isinstance(body, dict) else body,
        },
        None,
    )
    return result["statusCode"], result["body"]

for path in app.STATIC:
    code, body = invoke(path)
    assert code == 200 and len(body) > 200
code, body = invoke("/api/directory")
directory = json.loads(body)
assert code == 200 and len(directory["orders"]) + len(directory["calendars"]) == 30
code, body = invoke("/api/inspect", {"id": "bd24", "text": "Budaun classes 1 to 8 24 January 2025 holiday"})
assert code == 200 and "year_mismatch" in json.loads(body)["flags"]
assert invoke("/api/check", '{"id":"bd24","id":"kn07"}')[0] == 400
assert bulletins.handler({"Records": []}, None) == {"batchItemFailures": []}
assert app.permission(
    app.order("bd24"),
    {"reviewer": True, "district": "Budaun"},
    {"reviewed": True, "exactScope": True, "modePermitted": True, "current": True},
)
print("Isolated bundle imports, assets, 30 source entries, Cedar, strict JSON, inspection and queue entry point passed.")
"""


def verify_bundle(path):
    with tempfile.TemporaryDirectory(prefix="ksh-package-") as folder:
        temp = Path(folder)
        with zipfile.ZipFile(path) as package:
            verify_release(package, temp)
        with zipfile.ZipFile(temp / "lambda.zip") as bundle:
            names = bundle.namelist()
            if len(names) != len(set(names)) or any(
                PurePosixPath(name).is_absolute()
                or ".." in PurePosixPath(name).parts
                or "\\" in name
                for name in names
            ):
                raise ValueError("Unsafe or duplicate Lambda archive entries")
            if "local.py" in names:
                raise ValueError("Local simulated reviewer entry point must not be packaged")
            if bundle.testzip() is not None:
                raise ValueError("Bundle CRC mismatch")
            for name in files:
                if bundle.read(name) != (root / "src" / name).read_bytes():
                    raise ValueError("Bundle differs from current source: " + name)
            extracted = temp / "lambda"
            bundle.extractall(extracted)
        # No inherited credentials, custom AWS endpoints or global Python packages.
        env = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
        env.update(AWS_EC2_METADATA_DISABLED="true")
        subprocess.run([sys.executable, "-I", "-S", "-c", SMOKE, str(extracted)], cwd=temp, env=env, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    verify_bundle(parser.parse_args().archive.resolve())
