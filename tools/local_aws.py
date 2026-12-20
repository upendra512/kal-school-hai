"""Run, test or verify a fresh loopback demo with AWS's DynamoDB Local and Cedar.

Obtain DynamoDB Local from AWS, extract it, and pass its directory. No AWS login,
cloud credentials, container daemon or infrastructure deployment is required.
"""

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def free_port(port):
    with socket.socket() as sock:
        try:
            # On POSIX, recently closed loopback connections may still be in
            # TIME_WAIT. Match the server's reusable bind, then listen to
            # distinguish an active listener from a harmless closed connection.
            if os.name != "nt":
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", port))
            sock.listen(1)
        except OSError as exc:
            raise SystemExit(
                f"Port {port} is already in use. Stop the other local service first."
            ) from exc


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def ready(proc, port):
    for _ in range(150):
        if proc.poll() is not None:
            raise RuntimeError(
                f"Local process on port {port} exited ({proc.returncode})."
            )
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"Local process on port {port} did not become ready.")


def run(args):
    ddb = args.ddb_dir.resolve()
    jar, lib = ddb / "DynamoDBLocal.jar", ddb / "DynamoDBLocal_lib"
    java = shutil.which("java")
    if not (java and jar.is_file() and lib.is_dir()):
        raise SystemExit(
            "Install Java 17+ and extract DynamoDB Local; supply its directory."
        )
    free_port(8000)
    if args.mode != "tests":
        free_port(8787)
    with (
        tempfile.TemporaryDirectory(prefix="ksh-local-aws-") as directory,
        ExitStack() as cleanup,
    ):
        tmp = Path(directory)
        # Keep real AWS credentials and custom endpoints out of the demo/testing processes.
        env = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
        for key in (
            "TABLE_NAME",
            "BUCKET",
            "BULLETINS",
            "MODEL_ID",
            "POLLY",
            "TEXTRACT",
            "CLIENT_ID",
        ):
            env.pop(key, None)
        env.update(
            AWS_ACCESS_KEY_ID="LOCALONLY",
            AWS_SECRET_ACCESS_KEY="LOCALONLY",
            AWS_DEFAULT_REGION="us-east-1",
            AWS_EC2_METADATA_DISABLED="true",
            AWS_CONFIG_FILE=str(tmp / "no-config"),
            AWS_SHARED_CREDENTIALS_FILE=str(tmp / "no-credentials"),
            DDB_LOCAL="http://127.0.0.1:8000",
            PORT="8787",
            NO_PROXY="127.0.0.1,localhost",
            no_proxy="127.0.0.1,localhost",
            SCHOOL_DB=str(tmp / "unused.sqlite"),
            PYTHONUNBUFFERED="1",
        )
        db_log = cleanup.enter_context((tmp / "dynamodb.log").open("w+"))
        db = subprocess.Popen(
            [
                java,
                f"-Djava.library.path={lib}",
                "-jar",
                str(jar),
                "-sharedDb",
                "-inMemory",
                "-port",
                "8000",
                "-disableTelemetry",
            ],
            cwd=tmp,
            env=env,
            stdout=db_log,
            stderr=subprocess.STDOUT,
        )
        cleanup.callback(stop, db)
        try:
            ready(db, 8000)
            if args.mode == "tests":
                subprocess.run(
                    [sys.executable, "-m", "pytest", "-q"],
                    cwd=ROOT,
                    env=env,
                    check=True,
                )
                return
            server = subprocess.Popen(
                [sys.executable, str(ROOT / "src/local.py")], cwd=ROOT, env=env
            )
            cleanup.callback(stop, server)
            ready(server, 8787)
            if args.mode == "demo":
                print(
                    "Family: http://127.0.0.1:8787/ | School: http://127.0.0.1:8787/staff",
                    flush=True,
                )
                print(
                    "Fresh in-memory DynamoDB Local. Ctrl+C stops both processes and discards demo revisions.",
                    flush=True,
                )
                if server.wait():
                    raise RuntimeError("Demo server stopped unexpectedly.")
            elif args.mode == "browser":
                offline = tmp / "offline.html"
                subprocess.run(
                    [sys.executable, "tools/offline.py", str(offline)],
                    cwd=ROOT,
                    env=env,
                    check=True,
                )
                command = [sys.executable, "tools/family_smoke.py", str(offline)]
                if (ROOT / "originals/bd24.pdf").is_file():
                    command += ["--original", "originals/bd24.pdf"]
                subprocess.run(command, cwd=ROOT, env=env, check=True)
                subprocess.run(
                    [sys.executable, "tools/browser_smoke.py"],
                    cwd=ROOT,
                    env=env,
                    check=True,
                )
            else:
                script = (
                    "tools/verify_local.py"
                    if args.mode == "verify"
                    else "tools/benchmark.py"
                )
                subprocess.run([sys.executable, script], cwd=ROOT, env=env, check=True)
        except (RuntimeError, subprocess.CalledProcessError):
            db_log.seek(0)
            print(db_log.read()[-5000:], file=sys.stderr)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ddb-dir", required=True, type=Path)
    parser.add_argument(
        "--mode",
        choices=("demo", "verify", "tests", "browser", "benchmark"),
        default="demo",
    )
    try:
        run(parser.parse_args())
    except KeyboardInterrupt:
        print("\nLocal demo stopped.")
