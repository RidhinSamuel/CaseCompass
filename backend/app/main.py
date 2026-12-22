"""FastAPI application entrypoint.

Wires up: CORS, security headers, error handlers, logging, health checks, auth,
documents, and search routes.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.routes import auth, cases, documents, health, search, system
from app.core.config import settings
from app.core.logging import setup_logging
from app.core.observability import RequestContextMiddleware, metrics
from app.queue.rabbitmq import rabbitmq

log = logging.getLogger(__name__)


# Interactive docs load scripts and styles from a CDN, so the strict CSP is not sent there.
_DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")
_API_CSP = "default-src 'none'; frame-ancestors 'none'"
_HSTS = "max-age=31536000; includeSubDomains"


def security_headers(scope: Scope) -> dict[str, str]:
    """Headers added to every API response (CC-053).

    The API returns JSON only, so its CSP forbids everything. HSTS is sent in production
    and whenever the request arrived over TLS (directly, or `X-Forwarded-Proto: https` from
    the proxy that terminates TLS); browsers ignore it on plain HTTP. `/api/auth/*`
    responses carry tokens and user data, so they are never cached.
    """
    path = scope.get("path", "")
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
    }
    if not path.startswith(_DOCS_PATHS):
        headers["Content-Security-Policy"] = _API_CSP
    if path.startswith("/api/auth"):
        headers["Cache-Control"] = "no-store"
    forwarded = dict(scope.get("headers") or []).get(b"x-forwarded-proto", b"").decode("latin-1")
    if settings.is_production or scope.get("scheme") == "https" or forwarded.lower() == "https":
        headers["Strict-Transport-Security"] = _HSTS
    return headers


class SecurityHeadersMiddleware:
    """Pure ASGI middleware: sets `security_headers` on every HTTP response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in security_headers(scope).items():
                    headers[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """App lifespan: init logging + open RabbitMQ connection on startup."""
    setup_logging(settings.log_level, settings.log_format)
    try:
        # Warm the RabbitMQ connection so first publish is fast.
        await rabbitmq.connect()
    except Exception:  # noqa: BLE001
        # Don't crash the API if the broker is briefly unavailable;
        # publish() will lazily reconnect.
        log.warning("RabbitMQ unavailable at startup; will retry on first publish")
    yield
    await rabbitmq.close()


def create_app() -> FastAPI:
    # Interactive API docs are disabled in production to reduce attack surface.
    docs_enabled = not settings.is_production
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Judicial RAG platform with hybrid search and user-scoped retrieval.",
        lifespan=lifespan,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    app.add_middleware(SecurityHeadersMiddleware)
    # Outermost of the user middleware: it times the whole request and puts the request id on
    # every response, including the ones CORS and the security headers answer themselves.
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Same 422 shape as FastAPI's default, minus `input` and `ctx`: they echo the
        # request body, and a NaN/Infinity in it cannot be written as JSON (T-A1b-04).
        errors = [{k: e[k] for k in ("type", "loc", "msg") if k in e} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # Log the full traceback server-side; never leak internals to clients.
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        # Starlette runs this handler outside the middleware stack, so add the headers here.
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
            headers={
                **security_headers(request.scope),
                "X-Request-ID": request.scope.get("state", {}).get("request_id", "-"),
            },
        )

    @app.get("/metrics", include_in_schema=False)
    def metrics_endpoint() -> PlainTextResponse:
        """Prometheus text metrics for this process (CC-104). No user data. Not proxied by nginx."""
        if not settings.metrics_enabled:
            return PlainTextResponse("not found", status_code=404)
        return PlainTextResponse(
            metrics.render(), media_type="text/plain; version=0.0.4; charset=utf-8"
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(search.router)
    app.include_router(cases.router)
    app.include_router(system.router)
    return app


app = create_app()
