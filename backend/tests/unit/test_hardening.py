"""CC-053 (error handler, CORS, security headers) and CC-054 (input validation)."""
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.api.routes import auth as auth_route
from app.core.config import settings
from app.db.session import get_db
from app.main import create_app
from app.schemas.user import UserCreate

pytestmark = pytest.mark.unit

ALLOWED = settings.cors_origins[0]
EVIL = "https://evil.example.com"


@pytest.fixture()
def boom_client(monkeypatch):
    """A client whose route raises with a secret in the exception text."""
    app = create_app()

    @app.get("/boom")
    def boom():
        raise RuntimeError("SECRET-DB-PASSWORD hunter2 at /srv/app/db.py line 9")

    return TestClient(app, raise_server_exceptions=False)


# --- CC-053 ---------------------------------------------------------------------

@pytest.mark.security
def test_unhandled_exception_is_clean_500(boom_client):
    r = boom_client.get("/boom")
    assert r.status_code == 500
    assert r.json() == {"detail": "Internal server error"}
    for leak in ("SECRET", "hunter2", "Traceback", "RuntimeError", "/srv/app"):
        assert leak not in r.text


@pytest.mark.security
def test_error_500_still_carries_security_headers(boom_client):
    r = boom_client.get("/boom")
    assert r.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.security
def test_cors_preflight_disallowed_origin_gets_no_allow_origin(client):
    r = client.options("/api/documents", headers={
        "Origin": EVIL, "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers


@pytest.mark.security
def test_cors_preflight_allowed_origin(client):
    r = client.options("/api/documents", headers={
        "Origin": ALLOWED, "Access-Control-Request-Method": "POST"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ALLOWED


@pytest.mark.security
@pytest.mark.parametrize("path", ["/health", "/api/auth/me", "/nope"])
def test_nosniff_on_every_api_response(client, path):
    r = client.get(path)
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "no-referrer"


@pytest.mark.security
def test_api_csp_is_locked_down_on_json_responses(client):
    r = client.get("/health")
    assert r.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"


@pytest.mark.security
def test_docs_page_is_not_broken_by_csp(client):
    # Swagger UI loads scripts from a CDN; the strict API CSP would blank it.
    r = client.get("/docs")
    assert r.status_code == 200
    assert "Content-Security-Policy" not in r.headers
    assert r.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.security
def test_auth_responses_are_no_store(client, app):
    app.dependency_overrides[get_db] = lambda: _Db()  # no real database in the fast CI job
    try:
        _check_no_store(client)
    finally:
        app.dependency_overrides.clear()


def _check_no_store(client):
    r = client.post("/api/auth/login", data={"username": "a@b.co", "password": "x" * 9})
    assert r.headers["Cache-Control"] == "no-store"
    assert client.get("/api/auth/me").headers["Cache-Control"] == "no-store"
    assert "no-store" not in client.get("/health").headers.get("Cache-Control", "")


@pytest.mark.security
def test_hsts_only_over_tls_or_production(client, monkeypatch):
    assert "Strict-Transport-Security" not in client.get("/health").headers
    r = client.get("/health", headers={"X-Forwarded-Proto": "https"})
    assert r.headers["Strict-Transport-Security"].startswith("max-age=")
    assert "includeSubDomains" in r.headers["Strict-Transport-Security"]
    monkeypatch.setattr(type(settings), "is_production", property(lambda self: True))
    assert "Strict-Transport-Security" in client.get("/health").headers


# --- CC-054 ---------------------------------------------------------------------

def test_search_case_id_over_128_is_422(client, app):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())
    try:
        r = client.post("/api/search", json={"query": "q", "case_id": "c" * 129})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 422


def test_full_name_over_255_is_422_not_500(client):
    r = client.post("/api/auth/register", json={
        "email": "a@example.com", "password": "longenough1", "full_name": "n" * 256})
    assert r.status_code == 422
    assert UserCreate(email="a@example.com", password="longenough1", full_name="n" * 255)


class _Result:
    def __init__(self, v):
        self.v = v

    def scalars(self):
        return self

    def first(self):
        return self.v


class _Db:
    def __init__(self, existing=None):
        self.existing = existing
        self.added = []
        self.queries = []

    def execute(self, stmt, *_a, **_k):
        self.queries.append(str(stmt.compile(compile_kwargs={"literal_binds": True})))
        return _Result(self.existing)

    def add(self, o):
        self.added.append(o)

    def commit(self):
        pass

    def refresh(self, o):
        o.id = uuid.uuid4()
        o.is_active = True
        o.created_at = "2026-01-01T00:00:00Z"


@pytest.fixture()
def reg(app, client):
    db = _Db()
    app.dependency_overrides[get_db] = lambda: db
    auth_route.register_limiter.reset()
    yield SimpleNamespace(client=client, db=db)
    app.dependency_overrides.clear()
    auth_route.register_limiter.reset()


def test_register_normalises_email(reg):
    r = reg.client.post("/api/auth/register", json={
        "email": "  Alice@Example.COM ", "password": "longenough1"})
    assert r.status_code == 201, r.text
    assert reg.db.added[0].email == "alice@example.com"
    assert r.json()["email"] == "alice@example.com"


def test_register_duplicate_check_is_case_insensitive(reg):
    reg.client.post("/api/auth/register", json={
        "email": "Alice@Example.com", "password": "longenough1"})
    assert "lower(users.email) = 'alice@example.com'" in reg.db.queries[0]


def test_login_lookup_is_case_insensitive_and_trimmed(reg):
    auth_route.login_email_limiter.reset()
    auth_route.login_ip_limiter.reset()
    r = reg.client.post("/api/auth/login", data={
        "username": " Alice@Example.COM ", "password": "whatever-pw"})
    assert r.status_code == 401
    assert "lower(users.email) = 'alice@example.com'" in reg.db.queries[0]
    auth_route.login_email_limiter.reset()
    auth_route.login_ip_limiter.reset()
