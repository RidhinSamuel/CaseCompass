"""Functional: register -> login -> /me happy path.

Skipped by default in CI unless a Postgres URL is available, because the
User model relies on the real DB. We mark it functional so the base test
suite (smoke + unit) still runs everywhere.
"""
import os
import uuid

import pytest
from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models.user import User

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)


@pytest.mark.functional
@needs_db
def test_register_login_me(client):
    # Unique per run, and deleted afterwards, so the test is repeatable on one DB.
    email = f"alice-{uuid.uuid4().hex}@example.com"
    try:
        _register_login_me(client, email)
    finally:
        with SessionLocal() as db:
            db.execute(delete(User).where(User.email == email))
            db.commit()


def _register_login_me(client, email):
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "supersecret", "full_name": "Alice"},
    )
    assert r.status_code == 201

    r = client.post(
        "/api/auth/login",
        data={"username": email, "password": "supersecret"},
    )
    assert r.status_code == 200
    token = r.json()["access_token"]

    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["email"] == email


# --- cookies, refresh rotation, logout (real database) ----------------------------

from datetime import UTC, datetime, timedelta  # noqa: E402

from sqlalchemy import select, update  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import ACCESS_COOKIE, REFRESH_COOKIE  # noqa: E402
from app.models.refresh_token import RefreshToken  # noqa: E402
from app.services.auth_tokens import hash_token  # noqa: E402

ORIGIN = settings.cors_origins[0]


@pytest.fixture()
def account(client):
    from app.api.routes import auth as auth_route

    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()
    email = f"bob-{uuid.uuid4().hex}@example.com"
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "supersecret", "full_name": "Bob"},
    )
    assert r.status_code == 201
    yield email
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email == email))  # refresh tokens cascade
        db.commit()


def _login_cookies(client, email):
    r = client.post("/api/auth/login", data={"username": email, "password": "supersecret"})
    assert r.status_code == 200
    assert ACCESS_COOKIE in client.cookies and REFRESH_COOKIE in client.cookies
    return r


@pytest.mark.functional
@needs_db
def test_cookie_session_refresh_rotation_and_logout(client, account):
    _login_cookies(client, account)
    assert client.get("/api/auth/me").json()["email"] == account

    old_refresh = client.cookies.get(REFRESH_COOKIE, path="/api/auth")
    r = client.post("/api/auth/refresh", headers={"Origin": ORIGIN})
    assert r.status_code == 200 and r.json()["access_token"]
    new_refresh = client.cookies.get(REFRESH_COOKIE, path="/api/auth")
    assert new_refresh and new_refresh != old_refresh

    # The rotated-out token is dead: replaying it fails.
    stale = client.__class__(client.app, base_url="http://testserver")
    stale.cookies.set(REFRESH_COOKIE, old_refresh, path="/api/auth")
    assert stale.post("/api/auth/refresh", headers={"Origin": ORIGIN}).status_code == 401

    # Only hashes are stored.
    with SessionLocal() as db:
        rows = db.execute(select(RefreshToken)).scalars().all()
        assert new_refresh not in {r.token_hash for r in rows}
        live = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == hash_token(new_refresh))
        ).scalar_one()
        assert not live.revoked

    r = client.post("/api/auth/logout", headers={"Origin": ORIGIN})
    assert r.status_code == 204
    with SessionLocal() as db:
        live = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == hash_token(new_refresh))
        ).scalar_one()
        assert live.revoked
    # Cookies are gone, and the revoked token no longer refreshes.
    assert client.get("/api/auth/me").status_code == 401
    replay = client.__class__(client.app, base_url="http://testserver")
    replay.cookies.set(REFRESH_COOKIE, new_refresh, path="/api/auth")
    assert replay.post("/api/auth/refresh", headers={"Origin": ORIGIN}).status_code == 401


@pytest.mark.functional
@needs_db
def test_expired_refresh_token_is_rejected(client, account):
    _login_cookies(client, account)
    raw = client.cookies.get(REFRESH_COOKIE, path="/api/auth")
    with SessionLocal() as db:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == hash_token(raw))
            .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        db.commit()
    r = client.post("/api/auth/refresh", headers={"Origin": ORIGIN})
    assert r.status_code == 401


@pytest.mark.functional
@needs_db
def test_deleted_user_token_is_rejected(client, account):
    r = _login_cookies(client, account)
    token = r.json()["access_token"]
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email == account))
        db.commit()
    assert client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
    ).status_code == 401


@pytest.mark.functional
@needs_db
def test_duplicate_register_is_409(client, account):
    r = client.post(
        "/api/auth/register", json={"email": account, "password": "supersecret"}
    )
    assert r.status_code == 409
    assert "already registered" in r.json()["detail"]
