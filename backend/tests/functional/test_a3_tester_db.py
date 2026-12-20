"""Tester A3 (real Postgres): regression tests for defects T-A3-3, T-A3-4, T-A3-5.

The defects are fixed; the former strict-xfail markers are removed.
"""
import asyncio
import os
import time
import unicodedata
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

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
def tc(app, client, monkeypatch):
    """A TestClient that returns 500 responses instead of raising (the `client` fixture
    already stubs the broker connect); publishing is faked; created users are removed."""
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()

    async def fake_publish(_msg):
        return None

    monkeypatch.setattr(documents_route.rabbitmq, "publish", fake_publish)
    emails: list[str] = []
    with TestClient(app, raise_server_exceptions=False) as c:
        c.emails = emails
        yield c
    with SessionLocal() as db:
        for e in emails:
            db.execute(delete(User).where(func.lower(User.email) == e.lower()))
        db.commit()


def _user(c, email=None, password="supersecret"):
    email = email or f"a3t-{uuid.uuid4().hex}@example.com"
    c.emails.append(unicodedata.normalize("NFC", email))
    r = c.post("/api/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    token = c.post("/api/auth/login",
                   data={"username": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# --- T-A3-3 ----------------------------------------------------------------------

@pytest.mark.parametrize("field,value", [
    ("title", "t\x00"),
    ("case_id", "C\x00"),
    ("raw_text", "a\x00b"),
    ("metadata", {"k": "v\x00"}),
    ("metadata", {"k\x00": 1}),
])
def test_nul_in_create_fields_is_not_500(tc, field, value):
    headers = _user(tc)
    body = {"title": "t", "raw_text": "text", field: value}
    r = tc.post("/api/documents", headers=headers, json=body)
    assert r.status_code in (201, 422), (r.status_code, r.text)


def test_nul_in_full_name_is_not_500(tc):
    email = f"a3t-{uuid.uuid4().hex}@example.com"
    tc.emails.append(email)
    r = tc.post("/api/auth/register",
                json={"email": email, "password": "supersecret", "full_name": "a\x00b"})
    assert r.status_code in (201, 422), (r.status_code, r.text)


# --- T-A3-4 ----------------------------------------------------------------------

def test_parallel_uploads_at_last_slot_store_only_one(app, tc, monkeypatch):
    headers = _user(tc)
    monkeypatch.setattr(settings, "max_documents_per_user", 2)
    assert tc.post("/api/documents", headers=headers,
                   json={"title": "t", "raw_text": "x"}).status_code == 201

    original = documents_route._check_quota

    def slow_check(*a, **k):  # widen the window between the check and the commit
        original(*a, **k)
        time.sleep(0.3)

    monkeypatch.setattr(documents_route, "_check_quota", slow_check)

    async def both():
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            rs = await asyncio.gather(*[
                ac.post("/api/documents", headers=headers, json={"title": f"r{i}", "raw_text": "x"})
                for i in range(2)
            ])
        return sorted(r.status_code for r in rs)

    codes = asyncio.run(both())
    with SessionLocal() as db:
        owner = db.execute(select(User.id).where(User.email == tc.emails[-1])).scalar_one()
        stored = db.execute(
            select(func.count(Document.id)).where(Document.user_id == owner)
        ).scalar_one()
    assert codes == [201, 409] and stored == 2, (codes, stored)


# --- T-A3-5 ----------------------------------------------------------------------

def test_login_with_the_exact_nfd_string_used_to_register(tc):
    email = f"cafe\u0301-{uuid.uuid4().hex[:8]}@example.com"  # decomposed e + acute accent
    tc.emails.append(unicodedata.normalize("NFC", email))
    r = tc.post("/api/auth/register", json={"email": email, "password": "supersecret"})
    assert r.status_code == 201, r.text
    r = tc.post("/api/auth/login", data={"username": email, "password": "supersecret"})
    assert r.status_code == 200, r.text


# --- developer additions for the fixes ----------------------------------------------

def test_nul_in_search_and_login_and_upload_form_is_not_500(tc):
    headers = _user(tc)
    r = tc.post("/api/search", headers=headers, json={"query": "a\x00b"})
    assert r.status_code == 422, r.text
    r = tc.post("/api/auth/login", data={"username": "a\x00@example.com", "password": "supersecret"})
    assert r.status_code == 401, r.text
    r = tc.post("/api/documents/upload", headers=headers, data={"title": "t\x00"},
                files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 422, r.text


def test_submitted_text_never_reaches_the_log(tc, caplog):
    """A statement that fails in the database must not copy its parameters into the log."""
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    marker = "SECRET-DOCUMENT-TEXT-4711"
    with SessionLocal() as db, pytest.raises(DBAPIError) as exc:
        db.execute(text("select :v from table_that_does_not_exist"), {"v": marker})
    assert marker not in str(exc.value)
    assert marker not in caplog.text


def test_register_and_login_agree_on_unicode_forms(tc):
    nfc = f"caf\u00e9-{uuid.uuid4().hex[:8]}@example.com"
    tc.emails.append(nfc)
    assert tc.post("/api/auth/register",
                   json={"email": nfc, "password": "supersecret"}).status_code == 201
    nfd = unicodedata.normalize("NFD", nfc).upper()
    r = tc.post("/api/auth/login", data={"username": f" {nfd} ", "password": "supersecret"})
    assert r.status_code == 200, r.text
