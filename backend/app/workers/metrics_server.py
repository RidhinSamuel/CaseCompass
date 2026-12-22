"""Metrics listener for the ingest worker (CC-104).

The worker is its own process, so the API's `/metrics` cannot show its counters. When
`WORKER_METRICS_PORT` is above 0 the worker starts this tiny stdlib HTTP server in a daemon
thread; it answers `GET /metrics` with the worker's own `app.core.observability.metrics` in the
Prometheus text format and 404 for everything else. It binds `WORKER_METRICS_HOST` (default
127.0.0.1; the compose file uses 0.0.0.0 inside the container and does not publish the port, so
only a scraper on the compose network reaches it). No authentication, no user data in the output.
"""
from __future__ import annotations

import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.core.observability import metrics

log = logging.getLogger(__name__)


class _Handler(BaseHTTPRequestHandler):
    timeout = 10  # seconds: a client that connects and stalls cannot hold a thread forever

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        if self.path.split("?", 1)[0] != "/metrics":
            self.send_error(404)
            return
        body = metrics.render().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - no access log
        return


def start_metrics_server(host: str, port: int) -> ThreadingHTTPServer:
    """Start the listener in a daemon thread and return the server (`shutdown()` stops it)."""
    server = ThreadingHTTPServer((host, port), _Handler)
    threading.Thread(target=server.serve_forever, name="worker-metrics", daemon=True).start()
    log.info("Worker metrics on %s:%d/metrics", host, server.server_address[1])
    return server
