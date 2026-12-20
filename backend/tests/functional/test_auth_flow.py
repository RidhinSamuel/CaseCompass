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
