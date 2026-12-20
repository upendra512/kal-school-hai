"""Run every local release check against disposable state; no AWS cloud login."""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def run(label, *command):
    print(f"\n=== {label} ===", flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def verify(ddb_dir, deps_dir=None, skip_sources=False):
    python = sys.executable
    if not skip_sources:
        run("Offline source integrity", python, "tools/fetch.py", "--calendars", "--verify-only")
    for mode in ("tests", "verify", "browser", "benchmark"):
        run(f"Isolated DynamoDB Local: {mode}", python, "tools/local_aws.py", "--ddb-dir", str(ddb_dir), "--mode", mode)
    run("SAM template validation", python, "-c", "from cfnlint.runner import main; raise SystemExit(main())", "--template", "template.yaml", "--regions", "us-east-1")
    if deps_dir:
        with TemporaryDirectory(prefix="ksh-release-check-") as folder:
            first, second = Path(folder) / "first.zip", Path(folder) / "second.zip"
            run("Build Lambda archive", python, "tools/release.py", str(deps_dir), str(first))
            run("Repeat identical-input build", python, "tools/release.py", str(deps_dir), str(second))
            digest = hashlib.sha256(first.read_bytes()).hexdigest()
            if digest != hashlib.sha256(second.read_bytes()).hexdigest():
                raise RuntimeError("Package is not reproducible with identical dependencies")
            print("Identical package SHA-256:", digest, flush=True)
            run("Outer archive checksums", python, str(first))
            run("Isolated Lambda bundle smoke", python, "tools/package_smoke.py", str(first))
    else:
        print("\nPackaging explicitly not requested; supply --deps-dir for the archive checks.", flush=True)
    print("\nAll requested release checks passed.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ddb-dir", required=True, type=Path)
    parser.add_argument("--deps-dir", type=Path, help="Existing trusted Linux x86_64 CPython 3.12 dependency target")
    parser.add_argument("--skip-sources", action="store_true", help="Skip local PDF checks when originals have not been downloaded")
    args = parser.parse_args()
    verify(args.ddb_dir.resolve(), args.deps_dir.resolve() if args.deps_dir else None, args.skip_sources)
