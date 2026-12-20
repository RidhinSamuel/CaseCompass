"""Functional: GET /api/cases on a real database, including isolation between users."""
import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models.document import Document
from app.models.user import User

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]


def _signed_in(app, tag):
    """A client with its own cookie jar, signed in as a new user. Returns (client, id, email)."""
    from app.api.routes import auth as auth_route

    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()
    c = TestClient(app)  # not used as a context manager: no broker connection
    email = f"{tag}-{uuid.uuid4().hex}@example.com"
    r = c.post("/api/auth/register", json={"email": email, "password": "supersecret"})
    assert r.status_code == 201
    assert c.post("/api/auth/login", data={"username": email, "password": "supersecret"}
                  ).status_code == 200
    return c, uuid.UUID(r.json()["id"]), email


def _add(user_id, case_id, status="ready", chunks=0, title="d"):
    with SessionLocal() as db:
        db.add(Document(user_id=user_id, case_id=case_id, title=title, raw_text="x",
                        status=status, chunk_count=chunks))
        db.commit()


@pytest.fixture()
def two_users(app):
    a, a_id, a_email = _signed_in(app, "alice")
    b, b_id, b_email = _signed_in(app, "bob")
    yield a, a_id, b, b_id
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email.in_([a_email, b_email])))
        db.commit()


def test_counts_and_isolation(two_users):
    a, a_id, b, b_id = two_users
    shared = f"SHARED-{uuid.uuid4().hex[:6]}"
    only_a = f"ONLY-A-{uuid.uuid4().hex[:6]}"
    _add(a_id, shared, "ready", 5)
    _add(a_id, shared, "ready", 3)
    _add(a_id, shared, "failed")
    _add(a_id, only_a, "pending")
    _add(a_id, None, "ready", 9)          # no case: not listed
    _add(b_id, shared, "ready", 100)       # same case_id, other user

    cases = {c["case_id"]: c for c in a.get("/api/cases").json()}
    assert set(cases) == {shared, only_a}
    assert cases[shared]["document_count"] == 3 and cases[shared]["chunk_count"] == 8
    assert cases[shared]["status_counts"] == {"ready": 2, "failed": 1}
    assert cases[only_a]["status_counts"] == {"pending": 1}

    # Bob never sees Alice's cases or her numbers, even under the same case_id.
    theirs = {c["case_id"]: c for c in b.get("/api/cases").json()}
    assert set(theirs) == {shared}
    assert theirs[shared]["document_count"] == 1 and theirs[shared]["chunk_count"] == 100
    assert b.get(f"/api/cases/{only_a}").status_code == 404
    assert len(b.get(f"/api/cases/{shared}").json()["documents"]) == 1
    assert len(a.get(f"/api/cases/{shared}").json()["documents"]) == 3


def test_odd_case_ids_round_trip(two_users):
    a, a_id, _b, _b_id = two_users
    from urllib.parse import quote

    for cid in ("x/y", "q?z", "100%", "two words", "a#b"):
        cid = f"{cid}-{uuid.uuid4().hex[:4]}"
        _add(a_id, cid, "ready", 1, title="t")
        r = a.get(f"/api/cases/{quote(cid, safe='')}")
        assert r.status_code == 200, cid
        assert r.json()["case_id"] == cid and r.json()["documents"][0]["title"] == "t"
