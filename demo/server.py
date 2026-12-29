"""Local-only workload exposing real counters for successful and failed requests."""

from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import parse_qs, urlparse

SERVICES = ("checkout", "catalog")
COUNTERS = Counter({(service, status): 0 for service in SERVICES for status in (200, 503)})
LOCK = Lock()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/metrics":
            with LOCK:
                body = "# HELP http_requests_total Application requests by status.\n"
                body += "# TYPE http_requests_total counter\n"
                body += "".join(f'http_requests_total{{service="{s}",status="{code}"}} {n}\n'
                                for (s, code), n in sorted(COUNTERS.items()))
            self.respond(200, body, "text/plain; version=0.0.4")
            return
        service = url.path.strip("/")
        if service not in SERVICES:
            self.respond(404, "unknown service\n")
            return
        # An intentionally failing endpoint for local incident simulation.
        code = 503 if parse_qs(url.query).get("fail") == ["1"] else 200
        with LOCK:
            COUNTERS[(service, code)] += 1
        self.respond(code, "ok\n" if code == 200 else "simulated failure\n")

    def respond(self, code, body, mime="text/plain"):
        content = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    # Container port is published on loopback only in compose.yaml.
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
