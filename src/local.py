"""Local-only demonstration host with explicitly simulated reviewer roles."""

import base64
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from app import MAX_BODY, logged_request


class Server(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, format, *args):
        # The shared Powertools logger emits only allowlisted routes and statuses.
        pass

    def respond(self):
        hosts = self.headers.get_all("Host", [])
        origins = self.headers.get_all("Origin", [])
        port = self.server.server_port
        if len(hosts) != 1 or hosts[0] not in (
            f"127.0.0.1:{port}",
            f"localhost:{port}",
        ) or origins not in ([], ["http://" + hosts[0]]):
            return self.send_error(403)
        if self.headers.get_all("Transfer-Encoding"):
            return self.send_error(400)
        body = ""
        if self.command == "POST":
            if len(self.headers.get_all("Content-Type", [])) != 1 or (
                self.headers.get_content_type() != "application/json"
            ):
                return self.send_error(415)
            lengths = self.headers.get_all("Content-Length", [])
            if (
                len(lengths) != 1
                or not lengths[0].isascii()
                or not lengths[0].isdigit()
            ):
                return self.send_error(400)
            try:
                n = int(lengths[0])
                if not 0 < n <= MAX_BODY:
                    return self.send_error(413)
                raw = self.rfile.read(n)
                if len(raw) != n:
                    return self.send_error(400)
                body = raw.decode("utf-8")
            except TimeoutError:
                return self.send_error(408)
            except (TypeError, ValueError):
                return self.send_error(400)
        try:
            path = urlsplit(self.path).path
        except ValueError:
            return self.send_error(400)
        event = {
            "requestContext": {"http": {"method": self.command}},
            "body": body,
            "rawPath": path,
        }
        result = logged_request(event, local=True)
        raw = (
            base64.b64decode(result["body"])
            if result["isBase64Encoded"]
            else result["body"].encode()
        )
        self.send_response(result["statusCode"])
        for name, val in result["headers"].items():
            self.send_header(name, val)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    do_GET = do_POST = respond


if __name__ == "__main__":
    if os.getenv("TABLE_NAME") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        raise SystemExit("Demo roles cannot use cloud storage")
    server = ThreadingHTTPServer(("127.0.0.1", int(os.getenv("PORT", "8787"))), Server)
    print(f"Replay at http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
