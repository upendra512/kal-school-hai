"""Local-only demonstration host with explicitly simulated reviewer roles."""

import base64
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from app import logged_request


class Server(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # The shared Powertools logger emits only allowlisted routes and statuses.
        pass

    def respond(self):
        host = self.headers.get("Host")
        port = self.server.server_port
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}") or self.headers.get(
            "Origin"
        ) not in (None, "http://" + host):
            return self.send_error(403)
        body = ""
        if self.command == "POST":
            if self.headers.get_content_type() != "application/json":
                return self.send_error(415)
            try:
                n = int(self.headers["Content-Length"])
                if not 0 < n <= 3500000:
                    return self.send_error(413)
                body = self.rfile.read(n).decode()
            except (TypeError, ValueError):
                return self.send_error(400)
        event = {
            "requestContext": {"http": {"method": self.command}},
            "body": body,
            "rawPath": urlsplit(self.path).path,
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
