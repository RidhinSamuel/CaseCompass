"""Request id, access log and Prometheus-style metrics (CC-104).

`RequestContextMiddleware` is a pure ASGI middleware (no `BaseHTTPMiddleware`, so it adds no
extra task or body buffering to the request path). For every HTTP request it:

- takes `X-Request-ID` from the client when it is 1 to 64 characters of `[A-Za-z0-9._-]`,
  otherwise generates a UUID4 hex; the id is put in a context variable (read by the log
  formatters), in `scope["state"]["request_id"]` and in the response header;
- writes one `app.access` log line: method, path **without the query string**, status and
  duration. Request bodies (search questions, document text) are never touched;
- counts the request in `metrics`, labelled by method, **route template** (so ids in the path
  and scanner URLs do not create series) and status.

Metrics are kept in memory per process (uvicorn runs `WEB_CONCURRENCY` processes, so a scrape
sees one of them; sum or scrape each when it matters). Series are bounded by `max_series`.
No label holds a user, email, case or document id, and no query text.
"""
from __future__ import annotations

import logging
import re
import threading
import time
import uuid
from contextvars import ContextVar

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

access_log = logging.getLogger("app.access")

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

_ID_RE = re.compile(r"[A-Za-z0-9._-]{1,64}")  # used with fullmatch: `$` accepts "abc\n"
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0)
UNMATCHED = "unmatched"
OVERFLOW = "overflow"


def escape_control(text: str) -> str:
    """Make `text` safe for one log line: CR, LF, tab, ESC and every other control character
    (and the Unicode line separators) become visible escapes, so a client-controlled value such
    as a percent-decoded URL path cannot start a forged log line (T-A9-2)."""
    out = []
    for ch in text:
        o = ord(ch)
        if ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif o < 0x20 or o == 0x7F or 0x80 <= o <= 0x9F or o in (0x2028, 0x2029):
            out.append(f"\\x{o:02x}" if o <= 0xFF else f"\\u{o:04x}")
        else:
            out.append(ch)
    return "".join(out)


def new_request_id(incoming: str | None) -> str:
    """The client's id if it is safe to echo and log, else a fresh one."""
    if incoming and _ID_RE.fullmatch(incoming):
        return incoming
    return uuid.uuid4().hex


def _esc(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class Metrics:
    """Thread-safe counters and a latency histogram, rendered in the Prometheus text format."""

    def __init__(self, max_series: int = 500) -> None:
        self.max_series = max_series
        self._lock = threading.Lock()
        self._requests: dict[tuple[str, str, str], int] = {}
        # (method, route) -> [bucket counts..., +Inf count, sum]
        self._latency: dict[tuple[str, str], list[float]] = {}
        self.queue_published_total = 0

    def observe_request(self, method: str, route: str, status: int, seconds: float) -> None:
        with self._lock:
            key = (method, route, str(status))
            if key not in self._requests and len(self._requests) >= self.max_series:
                key = (method, OVERFLOW, str(status))
            self._requests[key] = self._requests.get(key, 0) + 1
            lkey = (method, route)
            if lkey not in self._latency and len(self._latency) >= self.max_series:
                lkey = (method, OVERFLOW)
            row = self._latency.setdefault(lkey, [0.0] * (len(BUCKETS) + 2))
            for i, bound in enumerate(BUCKETS):
                if seconds <= bound:
                    row[i] += 1
            row[len(BUCKETS)] += 1  # +Inf = total count
            row[len(BUCKETS) + 1] += seconds

    def queue_published(self) -> None:
        with self._lock:
            self.queue_published_total += 1

    def render(self) -> str:
        with self._lock:
            requests = dict(self._requests)
            latency = {k: list(v) for k, v in self._latency.items()}
            published = self.queue_published_total
        out = [
            "# HELP casecompass_http_requests_total HTTP requests by method, route template, status.",
            "# TYPE casecompass_http_requests_total counter",
        ]
        for (method, route, status), n in sorted(requests.items()):
            out.append(
                f'casecompass_http_requests_total{{method="{method}",route="{_esc(route)}",'
                f'status="{status}"}} {n}'
            )
        out += [
            "# HELP casecompass_http_request_duration_seconds Request latency.",
            "# TYPE casecompass_http_request_duration_seconds histogram",
        ]
        for (method, route), row in sorted(latency.items()):
            lbl = f'method="{method}",route="{_esc(route)}"'
            for bound, n in zip(BUCKETS, row, strict=False):
                out.append(
                    f'casecompass_http_request_duration_seconds_bucket{{{lbl},le="{bound}"}} {int(n)}'
                )
            total = int(row[len(BUCKETS)])
            out.append(
                f'casecompass_http_request_duration_seconds_bucket{{{lbl},le="+Inf"}} {total}'
            )
            out.append(
                f"casecompass_http_request_duration_seconds_sum{{{lbl}}} {row[len(BUCKETS) + 1]:.6f}"
            )
            out.append(f"casecompass_http_request_duration_seconds_count{{{lbl}}} {total}")
        out += [
            "# HELP casecompass_queue_published_total Ingest messages this process published.",
            "# TYPE casecompass_queue_published_total counter",
            f"casecompass_queue_published_total {published}",
        ]
        return "\n".join(out) + "\n"


metrics = Metrics()


class RequestContextMiddleware:
    """Request id + access log + metrics. See the module docstring."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = dict(scope.get("headers") or []).get(b"x-request-id", b"").decode("latin-1")
        rid = new_request_id(incoming)
        scope.setdefault("state", {})["request_id"] = rid
        token = request_id_var.set(rid)
        start = time.perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = rid
            await send(message)

        failed = False
        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            # The 500 response is built outside this middleware (Starlette's error handler),
            # which reads the id from `scope["state"]`; the context variable is left set so
            # its log line still carries the id (each request runs in its own task).
            failed = True
            raise
        finally:
            elapsed = time.perf_counter() - start
            route = getattr(scope.get("route"), "path", None) or UNMATCHED
            method = scope.get("method", "-")
            metrics.observe_request(method, route, status, elapsed)
            access_log.info(
                "%s %s %d %.1fms", escape_control(method), escape_control(scope.get("path", "")), status, elapsed * 1000
            )
            if not failed:
                request_id_var.reset(token)


def metrics_response_body() -> str:
    return metrics.render()


__all__ = ["Metrics", "escape_control", "RequestContextMiddleware", "metrics", "new_request_id", "request_id_var", "settings"]
