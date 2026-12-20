"""Functional (real Postgres): documents API hardening, CC-010, CC-014, CC-015, CC-054."""
import os
import uuid

import pytest
from sqlalchemy import delete, select, update

from app.api.routes import auth as auth_route
from app.api.routes import documents as documents_route
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.document import Document
from app.models.user import User

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]


@pytest.fixture()
def user(client, monkeypatch):
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()
    published = []

    async def fake_publish(msg):
        published.append(msg)

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    email = f"A3-{uuid.uuid4().hex}@Example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": "supersecret"})
    assert r.status_code == 201, r.text
    assert r.json()["email"] == email.lower()
    token = client.post(
        "/api/auth/login", data={"username": email.upper(), "password": "supersecret"}
    ).json()["access_token"]
    yield {"email": email.lower(), "headers": {"Authorization": f"Bearer {token}"},
           "published": published}
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email == email.lower()))  # documents cascade
        db.commit()


def test_create_document_row_and_message(client, user):
    r = client.post("/api/documents", headers=user["headers"],
                    json={"title": "T", "raw_text": "hello world", "case_id": "C-1",
                          "metadata": {"k": 1, "ingest": {"attempts": 9}}})
    assert r.status_code == 201, r.text
    with SessionLocal() as db:
        doc = db.get(Document, uuid.UUID(r.json()["id"]))
        assert doc.status == "pending" and doc.doc_metadata == {"k": 1}
        owner = db.execute(select(User).where(User.email == user["email"])).scalars().one()
        assert doc.user_id == owner.id
    assert user["published"] == [{"document_id": r.json()["id"]}]


def test_quota_counts_real_rows(client, user, monkeypatch):
    monkeypatch.setattr(settings, "max_documents_per_user", 2)
    post = lambda text: client.post(  # noqa: E731
        "/api/documents", headers=user["headers"], json={"title": "T", "raw_text": text})
    assert post("a").status_code == 201
    assert post("b").status_code == 201
    assert post("c").status_code == 409
    monkeypatch.setattr(settings, "max_documents_per_user", 0)
    monkeypatch.setattr(settings, "max_total_chars_per_user", 10)
    assert post("x" * 9).status_code == 409  # 2 chars stored + 9 > 10
    assert post("x" * 8).status_code == 201  # 2 + 8 = 10


def test_oversized_text_is_422_with_real_app(client, user, monkeypatch):
    monkeypatch.setattr(settings, "max_raw_text_chars", 50)
    r = client.post("/api/documents", headers=user["headers"],
                    json={"title": "T", "raw_text": "x" * 51})
    assert r.status_code == 422


def test_login_works_for_account_stored_with_capitals(client, user):
    """Accounts created before email normalisation keep working (no migration needed)."""
    legacy = user["email"].replace("a3-", "A3-").capitalize()
    with SessionLocal() as db:
        db.execute(update(User).where(User.email == user["email"]).values(email=legacy))
        db.commit()
    r = client.post("/api/auth/login", data={"username": user["email"], "password": "supersecret"})
    try:
        assert r.status_code == 200, r.text
    finally:
        with SessionLocal() as db:
            db.execute(update(User).where(User.email == legacy).values(email=user["email"]))
            db.commit()
    dup = client.post("/api/auth/register",
                      json={"email": user["email"].upper(), "password": "supersecret"})
    assert dup.status_code == 409
