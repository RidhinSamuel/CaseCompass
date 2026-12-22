"""Stand-in backend for ci/nginx_test.sh: answers every request with the request headers as JSON.

The nginx test points the proxy at this server to see exactly which X-Forwarded-For and
X-Real-IP values nginx sends upstream (T-A3-12). Usage: python ci/header_echo.py [port]
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class Echo(BaseHTTPRequestHandler):
    def _answer(self) -> None:
        body = json.dumps({k.lower(): v for k, v in self.headers.items()}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if self.headers.get("X-Test-Backend-Headers"):
            # Imitate the real API's SecurityHeadersMiddleware (production) so ci/nginx_test.sh can
            # check that nginx hides them and the client gets exactly one of each (T-D3-3).
            for k, v in (
                ("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"),
                ("Referrer-Policy", "no-referrer"),
                ("X-Frame-Options", "DENY"),
                ("X-Content-Type-Options", "nosniff"),
                ("Strict-Transport-Security", "max-age=31536000; includeSubDomains"),
                ("Cache-Control", "no-store"),
            ):
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = _answer  # noqa: N815  (names fixed by BaseHTTPRequestHandler)

    def log_message(self, *args) -> None:  # keep CI output quiet
        pass


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", int(sys.argv[1]) if len(sys.argv) > 1 else 8000), Echo).serve_forever()
