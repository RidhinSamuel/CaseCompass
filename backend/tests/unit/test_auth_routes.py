"""Route-level unit tests for authentication (CC-003, CC-004, CC-005 cookies/CSRF).

The database is replaced by a tiny fake and the refresh-token store by stubs; the
SQL behind them is covered by tests/functional/test_auth_flow.py.
"""
import re
import uuid
from types import SimpleNamespace

import pytest

from app.api.routes import auth as auth_route
from app.api.routes import search as search_route
from app.core.config import settings
from app.core.security import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    create_access_token,
    hash_password,
)
from app.db.session import get_db
from app.schemas.document import SearchResponse

pytestmark = pytest.mark.unit

PASSWORD = "correct-horse-battery"
ORIGIN = settings.cors_origins[0]


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalars(self):
        return self

    def first(self):
        return self.value


class FakeDB:
    def __init__(self, user=None):
        self.user = user
        self.added = []

    def execute(self, *_args, **_kwargs):
        return FakeResult(self.user)

    def get(self, _model, _pk):
        return self.user

    def add(self, obj):
        self.added.append(obj)

    def commit(self):
        pass

    def refresh(self, obj):
        obj.id = uuid.uuid4()
        obj.is_active = True
        obj.created_at = "2026-01-01T00:00:00Z"


@pytest.fixture()
def user():
    return SimpleNamespace(
        id=uuid.uuid4(),
        email="alice@example.com",
        full_name="Alice",
        hashed_password=hash_password(PASSWORD),
        is_active=True,
        docs_version=0,
        created_at="2026-01-01T00:00:00Z",
    )


@pytest.fixture()
def env(app, client, user, monkeypatch):
    db = FakeDB(user)
    app.dependency_overrides[get_db] = lambda: db
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()
    calls = SimpleNamespace(issued=[], revoked=[], rotated=[])
    monkeypatch.setattr(
        auth_route, "issue_refresh_token",
        lambda _db, u: calls.issued.append(u.id) or "raw-refresh-1",
    )
    monkeypatch.setattr(
        auth_route, "revoke_refresh_token", lambda _db, raw: calls.revoked.append(raw)
    )
    # Requests that pass auth reach /api/search; keep RAG out of these tests.
    monkeypatch.setattr(
        search_route, "answer_question",
        lambda *_a, **_k: SearchResponse(query="q", answer="ok", hits=[]),
    )
    search_route.per_minute_limiter.reset()
    yield SimpleNamespace(client=client, db=db, user=user, calls=calls, mp=monkeypatch)
    app.dependency_overrides.clear()
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()


def _login(client, email="alice@example.com", password=PASSWORD):
    return client.post("/api/auth/login", data={"username": email, "password": password})


# --- CC-003: every route except the public ones requires auth -----------------

PUBLIC = {
    ("POST", "/api/auth/register"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/refresh"),
    ("POST", "/api/auth/logout"),
    ("GET", "/health"),
    ("GET", "/ready"),
}


def _all_routes(app):
    """(METHOD, path) for every operation, read from the generated OpenAPI schema
    (FastAPI nests routers, so `app.routes` is not a flat list)."""
    for path, ops in app.openapi()["paths"].items():
        for method in ops:
            yield method.upper(), path


def _protected_routes(app):
    for method, path in _all_routes(app):
        if (method, path) not in PUBLIC:
            yield method, path


def test_every_non_public_route_rejects_missing_credentials(app, env):
    checked = 0
    for method, path in _protected_routes(app):
        url = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)
        r = env.client.request(method, url)
        assert r.status_code == 401, f"{method} {path} -> {r.status_code}"
        assert r.headers["WWW-Authenticate"] == "Bearer", f"{method} {path}"
        checked += 1
    assert checked >= 8


def test_public_allowlist_has_no_stale_entries(app):
    assert set(_all_routes(app)) >= PUBLIC


def test_inactive_user_is_rejected(env):
    env.user.is_active = False
    token = create_access_token(str(env.user.id))
    r = env.client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


# --- login / cookies ------------------------------------------------------------


def test_login_returns_token_and_sets_httponly_cookies(env):
    r = _login(env.client)
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer" and r.json()["access_token"]
    cookies = {c.split("=", 1)[0]: c for c in r.headers.get_list("set-cookie")}
    access, refresh = cookies[ACCESS_COOKIE], cookies[REFRESH_COOKIE]
    for header in (access, refresh):
        assert "HttpOnly" in header and "SameSite=lax" in header
        assert "Secure" not in header  # APP_ENV=test
    assert f"Max-Age={settings.access_token_expire_minutes * 60}" in access
    assert "Path=/api/auth" in refresh
    assert "raw-refresh-1" in refresh
    assert env.calls.issued == [env.user.id]


def test_cookies_are_secure_in_production(env, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    r = _login(env.client)
    assert all("Secure" in c for c in r.headers.get_list("set-cookie"))


def test_cookie_alone_authenticates_a_read(env):
    token = create_access_token(str(env.user.id))
    env.client.cookies.set(ACCESS_COOKIE, token)
    r = env.client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["email"] == "alice@example.com"


def test_bearer_header_still_works_without_origin(env):
    token = create_access_token(str(env.user.id))
    r = env.client.post(
        "/api/auth/logout", headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 204


def test_tampered_cookie_is_rejected(env):
    env.client.cookies.set(ACCESS_COOKIE, "abc.def.ghi")
    assert env.client.get("/api/auth/me").status_code == 401


def test_wrong_password_and_unknown_email_look_identical(env):
    wrong = _login(env.client, password="nope-nope-nope")
    env.db.user = None
    unknown = _login(env.client, email="ghost@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert "set-cookie" not in unknown.headers


def test_unknown_email_still_runs_a_bcrypt_verify(env):
    env.db.user = None
    seen = []
    real = auth_route.verify_password
    env.mp.setattr(
        auth_route, "verify_password", lambda p, h: seen.append(h) or real(p, h)
    )
    assert _login(env.client, email="ghost@example.com").status_code == 401
    assert len(seen) == 1 and seen[0].startswith("$2")


# --- CC-004: rate limits --------------------------------------------------------


def test_login_blocked_after_n_failures_for_one_email(env):
    env.mp.setattr(auth_route.login_email_limiter, "limit", 3)
    for _ in range(3):
        assert _login(env.client, password="bad-bad-bad").status_code == 401
    r = _login(env.client, password="bad-bad-bad")
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) >= 1
    # Even the right password is refused while blocked.
    assert _login(env.client).status_code == 429


def test_login_blocked_after_n_failures_from_one_ip_across_emails(env):
    env.mp.setattr(auth_route.login_ip_limiter, "limit", 3)
    for i in range(3):
        assert _login(env.client, email=f"u{i}@example.com", password="x" * 9).status_code == 401
    assert _login(env.client, email="other@example.com", password="x" * 9).status_code == 429


def test_successful_logins_do_not_count(env):
    env.mp.setattr(auth_route.login_email_limiter, "limit", 2)
    for _ in range(4):
        assert _login(env.client).status_code == 200


def test_email_limit_is_case_insensitive(env):
    env.mp.setattr(auth_route.login_email_limiter, "limit", 2)
    for e in ("Alice@Example.com", "ALICE@example.com"):
        assert _login(env.client, email=e, password="bad-bad-bad").status_code == 401
    assert _login(env.client, email="alice@example.com").status_code == 429


def test_login_limit_zero_means_off(env):
    env.mp.setattr(auth_route.login_email_limiter, "limit", 0)
    env.mp.setattr(auth_route.login_ip_limiter, "limit", 0)
    for _ in range(4):
        assert _login(env.client, password="bad-bad-bad").status_code == 401


def test_register_rate_limited_per_ip(env):
    env.db.user = None
    env.mp.setattr(auth_route.register_limiter, "limit", 2)
    body = {"email": "new@example.com", "password": "longenough1", "full_name": "N"}
    assert env.client.post("/api/auth/register", json=body).status_code == 201
    assert env.client.post("/api/auth/register", json=body).status_code == 201
    r = env.client.post("/api/auth/register", json=body)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1


def test_duplicate_email_is_409_with_clear_message(env):
    r = env.client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "longenough1"},
    )
    assert r.status_code == 409
    assert "already registered" in r.json()["detail"]


# --- CSRF on cookie-authenticated writes ---------------------------------------


def _cookie_client(env):
    env.client.cookies.set(ACCESS_COOKIE, create_access_token(str(env.user.id)))
    return env.client


def test_cookie_write_without_origin_is_403(env):
    r = _cookie_client(env).post("/api/search", json={"query": "anything"})
    assert r.status_code == 403
    assert "origin" in r.json()["detail"].lower()


def test_cookie_write_with_foreign_origin_is_403(env):
    r = _cookie_client(env).post(
        "/api/search", json={"query": "anything"}, headers={"Origin": "https://evil.example"}
    )
    assert r.status_code == 403


def test_cookie_write_with_allowed_origin_passes_csrf(env):
    r = _cookie_client(env).post(
        "/api/search", json={"query": "x" * 3}, headers={"Origin": ORIGIN}
    )
    assert r.status_code == 200


def test_cookie_read_needs_no_origin(env):
    assert _cookie_client(env).get("/api/auth/me").status_code == 200


def test_bearer_write_ignores_csrf(env):
    token = create_access_token(str(env.user.id))
    r = env.client.post(
        "/api/search", json={"query": "x" * 3}, headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200


# --- refresh / logout -----------------------------------------------------------


def test_refresh_without_cookie_is_401(env):
    r = env.client.post("/api/auth/refresh", headers={"Origin": ORIGIN})
    assert r.status_code == 401


def test_refresh_with_unknown_token_is_401_and_clears_cookies(env):
    env.mp.setattr(auth_route, "rotate_refresh_token", lambda _db, _raw: None)
    env.client.cookies.set(REFRESH_COOKIE, "bogus", path="/api/auth")
    r = env.client.post("/api/auth/refresh", headers={"Origin": ORIGIN})
    assert r.status_code == 401
    assert any("Max-Age=0" in c for c in r.headers.get_list("set-cookie"))


def test_refresh_rotates_and_sets_new_cookies(env):
    seen = []
    env.mp.setattr(
        auth_route, "rotate_refresh_token",
        lambda _db, raw: seen.append(raw) or (env.user, "raw-refresh-2"),
    )
    env.client.cookies.set(REFRESH_COOKIE, "raw-refresh-1", path="/api/auth")
    r = env.client.post("/api/auth/refresh", headers={"Origin": ORIGIN})
    assert r.status_code == 200
    assert seen == ["raw-refresh-1"]
    joined = " ".join(r.headers.get_list("set-cookie"))
    assert "raw-refresh-2" in joined and ACCESS_COOKIE in joined


def test_refresh_requires_allowed_origin(env):
    env.client.cookies.set(REFRESH_COOKIE, "raw-refresh-1", path="/api/auth")
    r = env.client.post("/api/auth/refresh")
    assert r.status_code == 403


def test_logout_revokes_and_clears_cookies(env):
    env.client.cookies.set(REFRESH_COOKIE, "raw-refresh-1", path="/api/auth")
    r = env.client.post("/api/auth/logout", headers={"Origin": ORIGIN})
    assert r.status_code == 204
    assert env.calls.revoked == ["raw-refresh-1"]
    cleared = r.headers.get_list("set-cookie")
    assert any(c.startswith(f"{ACCESS_COOKIE}=") and "Max-Age=0" in c for c in cleared)
    assert any(c.startswith(f"{REFRESH_COOKIE}=") and "Max-Age=0" in c for c in cleared)


def test_logout_without_cookies_is_still_204(env):
    r = env.client.post("/api/auth/logout")
    assert r.status_code == 204
    assert env.calls.revoked == []


def test_logout_with_cookie_and_foreign_origin_is_403(env):
    env.client.cookies.set(REFRESH_COOKIE, "raw-refresh-1", path="/api/auth")
    r = env.client.post("/api/auth/logout", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert env.calls.revoked == []
