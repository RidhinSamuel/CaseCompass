"""Independent tester, batch B2 (cases API) on real Postgres. T-B2 defects were
`xfail(strict=True)` until fixed; T-B2-1 and T-B2-3 are fixed, so the markers are gone."""
import os
import uuid
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.document import Document
from app.models.user import User

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]


def _signed_in(app, tag):
    from app.api.routes import auth as auth_route

    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter,
                auth_route.register_limiter):
        lim.reset()
    c = TestClient(app, raise_server_exceptions=False)
    email = f"{tag}-{uuid.uuid4().hex}@example.com"
    r = c.post("/api/auth/register", json={"email": email, "password": "supersecret"})
    assert r.status_code == 201
    assert c.post("/api/auth/login", data={"username": email, "password": "supersecret"}
                  ).status_code == 200
    return c, uuid.UUID(r.json()["id"]), email


def _add(user_id, case_id, title="d"):
    with SessionLocal() as db:
        db.add(Document(user_id=user_id, case_id=case_id, title=title, raw_text="x",
                        status="ready", chunk_count=1))
        db.commit()


@pytest.fixture()
def two_users(app):
    a, a_id, a_email = _signed_in(app, "b2a")
    b, b_id, b_email = _signed_in(app, "b2b")
    yield a, a_id, b, b_id
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email.in_([a_email, b_email])))
        db.commit()


def test_hostile_case_ids_are_isolated_and_never_500(two_users):
    """LIKE wildcards, traversal-like, encoded, unicode, HTML and SQL-like ids: the owner
    gets exactly their case, the other user 404, and no id matches another by pattern."""
    a, a_id, b, b_id = two_users
    tag = uuid.uuid4().hex[:4]
    # Starlette's TestClient decodes the path twice, so a `%` followed by two hex digits
    # would be mangled by the harness (a live uvicorn decodes once: checked in the browser
    # run). Keep a non-hex character after every `%` here.
    ids = [f"%z{tag}", f"_{tag}", f"a_c{tag}", f"../etc{tag}", f"../../x/{tag}",
           f"ünï-案件{tag}", f"<script>alert(1)</script>{tag}", f"' OR 1=1 --{tag}",
           f"javascript:alert(1){tag}", "y" * 124 + tag]
    for cid in ids:
        _add(a_id, cid, title=f"A {cid}")
    _add(b_id, f"abc{tag}", title="B")  # would match `a_c` if `_` were a LIKE wildcard
    for cid in ids:
        r = a.get(f"/api/cases/{quote(cid, safe='')}")
        assert r.status_code == 200, cid
        assert r.json()["case_id"] == cid and r.json()["document_count"] == 1
        assert b.get(f"/api/cases/{quote(cid, safe='')}").status_code == 404, cid
    for probe in (f"a%z{tag}", f"%zz{tag}", f"ab_{tag}", "%", "_", "y" * 5000):
        assert a.get(f"/api/cases/{quote(probe, safe='')}").status_code == 404, probe
    assert b.get(f"/api/cases/{quote(f'a_c{tag}', safe='')}").status_code == 404
    assert [c["case_id"] for c in b.get("/api/cases").json()] == [f"abc{tag}"]


def test_unauthenticated_case_and_system_routes_are_401(app):
    c = TestClient(app)
    for path in ("/api/cases", "/api/cases/x", "/api/cases/a%2Fb", "/api/system/info"):
        assert c.get(path).status_code == 401, path


def test_system_info_exposes_only_model_names(two_users):
    a, *_ = two_users
    body = a.get("/api/system/info").json()
    assert set(body) == {"embedding_model", "embedding_dim", "llm_model", "rerank_model"}
    text = str(body).lower()
    for leak in ("key", "secret", "token", "password", "postgres", "amqp", "redis", "aiza"):
        assert leak not in text, leak


def test_nul_in_case_id_is_not_a_500(two_users):
    a, a_id, _b, _b_id = two_users
    with SessionLocal() as db:
        before = db.scalar(select(func.count()).select_from(Document))
    for path in ("/api/cases/%00", "/api/cases/a%00b"):
        assert a.get(path).status_code in (404, 422), path
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Document)) == before


def test_empty_case_id_is_not_a_case(two_users):
    """The upload form stores an empty case id as "no case" (`case_id or None`); the JSON
    create route stores "" as given, so `GET /api/cases` lists a case with id "" whose
    Dashboard card links to `/cases/`, which no route matches (the app redirects to the
    Dashboard)."""
    a, a_id, _b, _b_id = two_users
    from app.queue.rabbitmq import rabbitmq

    async def _no_publish(*_a, **_k):
        return None

    mp = pytest.MonkeyPatch()
    mp.setattr(rabbitmq, "publish", _no_publish)
    try:
        r = a.post("/api/documents", json={"title": "t", "case_id": "", "raw_text": "hello"},
                   headers={"Origin": get_settings().cors_origins[0]})
    finally:
        mp.undo()
    assert r.status_code == 201, r.text
    assert "" not in [c["case_id"] for c in a.get("/api/cases").json()]


def test_stored_blank_case_ids_are_not_cases(two_users):
    """T-B2-3: rows written before blank ids became NULL ("" or whitespace) are not listed
    as cases, and a real case next to them still is."""
    a, a_id, _b, _b_id = two_users
    for blank in ("", "   "):
        _add(a_id, blank)
    _add(a_id, "real-case")
    assert [c["case_id"] for c in a.get("/api/cases").json()] == ["real-case"]
