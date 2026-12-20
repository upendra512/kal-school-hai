"""Offline integrity check by default. Use --deploy in an activated AWS sandbox."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


PARTS = {"lambda.zip", "template.yaml", "__main__.py", "tools/reviewer.py", "DEPLOY.md"}


def verify_release(package, folder):
    """Strict manifest and member checks; this detects corruption, not origin."""
    names = package.namelist()
    if len(names) != len(set(names)) or set(names) != PARTS | {"SHA256SUMS"}:
        raise ValueError("Unexpected or duplicate release entries")
    pins = {}
    for line in package.read("SHA256SUMS").decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            raise ValueError("Invalid release checksum manifest")
        digest, name = match.groups()
        if name not in PARTS or name in pins:
            raise ValueError("Unexpected or duplicate checksum entry")
        pins[name] = digest
    if pins.keys() != PARTS:
        raise ValueError("Incomplete release manifest")
    for name, digest in pins.items():
        raw = package.read(name)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Checksum mismatch for " + name)
        if name in ("lambda.zip", "template.yaml"):
            (Path(folder) / name).write_bytes(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--deploy",
        action="store_true",
        help="Upload artifacts to AWS and review a SAM change set. Charges may apply.",
    )
    parser.add_argument("--profile", help="Optional local AWS profile")
    parser.add_argument("--region", default="us-east-1")
    args = parser.parse_args()
    with (
        tempfile.TemporaryDirectory() as folder,
        zipfile.ZipFile(sys.argv[0]) as package,
    ):
        try:
            verify_release(package, folder)
        except (ValueError, zipfile.BadZipFile) as exc:
            raise SystemExit(str(exc)) from exc
        print("Release checksums passed.")
        if not args.deploy:
            return
        if not all(shutil.which(exe) for exe in ("aws", "sam")):
            raise SystemExit(
                "Install AWS CLI v2 and SAM CLI, or use AWS CloudShell with both installed."
            )
        flags = ["--region", args.region]
        if args.profile:
            flags += ["--profile", args.profile]
        caller = json.loads(
            subprocess.check_output(
                [
                    "aws",
                    "sts",
                    "get-caller-identity",
                    "--output",
                    "json",
                    "--no-cli-pager",
                    *flags,
                ]
            )
        )
        if caller["Arn"].endswith(":root"):
            raise SystemExit("Use a limited deployment role instead of root.")
        print(
            "AWS account",
            caller["Account"],
            "Region",
            args.region,
            "Stack kal-school-hai-demo",
        )
        subprocess.run(
            ["sam", "validate", "--template-file", "template.yaml", *flags],
            cwd=folder,
            check=True,
        )
        if (
            input(
                "Upload artifacts to this account? AWS charges may apply. Type DEPLOY to proceed. "
            )
            != "DEPLOY"
        ):
            raise SystemExit("Upload cancelled")
        subprocess.run(
            [
                "sam",
                "deploy",
                "--template-file",
                "template.yaml",
                "--stack-name",
                "kal-school-hai-demo",
                "--resolve-s3",
                "--capabilities",
                "CAPABILITY_IAM",
                "--confirm-changeset",
                "--no-fail-on-empty-changeset",
                *flags,
            ],
            cwd=folder,
            check=True,
        )


if __name__ == "__main__":
    main()
