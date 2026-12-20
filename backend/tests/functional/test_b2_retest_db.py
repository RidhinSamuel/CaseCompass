"""Independent retest, batch B2 (fixes for T-B2-1..5) on real Postgres. New defects are
`xfail(strict=True)` with their T-B2 id, so they turn red in CI once fixed (remove the
marker then)."""
import os

import pytest
from sqlalchemy import select

from app.core.config import get_settings, settings
from app.db.session import SessionLocal
from app.models.document import Document
from app.queue.rabbitmq import rabbitmq
from tests.functional import test_b2_tester_db as b2

needs_db = pytest.mark.skipif(
    os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
    reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run.",
)
pytestmark = [pytest.mark.functional, needs_db]
_add = b2._add
two_users = b2.two_users  # same signed-in pair fixture as the B2 tester file

MINIMAL_PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R"
    b"/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
    b"4 0 obj<</Length 44>>stream\nBT /F1 12 Tf 20 100 Td (hello world) Tj ET\nendstream\n"
    b"endobj\n5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF"
)


@pytest.fixture()
def origin():
    return {"Origin": get_settings().cors_origins[0]}


@pytest.fixture()
def no_publish(monkeypatch):
    async def _no_publish(*_a, **_k):
        return None

    monkeypatch.setattr(rabbitmq, "publish", _no_publish)


def test_blank_and_case_ids_stay_isolated_between_users(two_users, origin, no_publish):
    """T-B2-3 retest: user B's stored blank rows and real case are never shown to A; blank
    JSON and upload ids (unicode spaces included) are stored as no case."""
    a, a_id, b, b_id = two_users
    for blank in ("", "   "):
        _add(b_id, blank)
    _add(b_id, "b-real")
    for v in ("", " ", "\t", "\u00a0", "\u2003", "\u3000", " \t\u00a0 "):
        r = a.post("/api/documents", json={"title": "t", "raw_text": "x", "case_id": v},
                   headers=origin)
        assert r.status_code == 201 and r.json()["case_id"] is None, repr(v)
    assert a.get("/api/cases").json() == []
    assert [c["case_id"] for c in b.get("/api/cases").json()] == ["b-real"]
    assert a.get("/api/cases/b-real").status_code == 404
    with SessionLocal() as db:
        assert db.scalars(select(Document.case_id).where(Document.user_id == a_id)).all() == [
            None] * 7


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-B2-6: a NUL byte in title, raw_text, metadata or query gives 500")
def test_nul_in_other_text_fields_is_not_a_500(two_users, origin, no_publish, monkeypatch):
    a, *_ = two_users
    from app.services import rag

    monkeypatch.setattr(rag, "embed_query", lambda _q: [0.0] * settings.embedding_dim)
    statuses = {}
    base = {"title": "t", "raw_text": "hello", "case_id": "c"}
    for field, val in [("title", "t\x00"), ("raw_text", "he\x00llo"),
                       ("metadata", {"k\x00": "v"}), ("metadata", {"k": "v\x00"})]:
        r = a.post("/api/documents", json=dict(base, **{field: val}), headers=origin)
        statuses[f"json {field} {val!r}"] = r.status_code
    r = a.post("/api/documents/upload", data={"title": "t\x00"}, headers=origin,
               files={"file": ("x.pdf", MINIMAL_PDF, "application/pdf")})
    statuses["upload title"] = r.status_code
    r = a.post("/api/search", json={"query": "q\x00"}, headers=origin)
    statuses["search query"] = r.status_code
    assert all(s != 500 for s in statuses.values()), statuses


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-B2-7: SQL trim() strips only spaces, so stored tab/NBSP rows "
                          "are still listed as cases")
def test_stored_unicode_blank_case_ids_are_not_cases(two_users):
    a, a_id, *_ = two_users
    for blank in ("\t", "\n", "\u00a0"):
        _add(a_id, blank)
    assert a.get("/api/cases").json() == []


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-B2-8: a case id of only zero-width characters is kept and shown "
                          "as an invisible case card")
def test_invisible_only_case_id_is_no_case(two_users, origin, no_publish):
    a, *_ = two_users
    r = a.post("/api/documents", json={"title": "t", "raw_text": "x", "case_id": "\u200b"},
               headers=origin)
    assert r.status_code in (201, 422)
    assert a.get("/api/cases").json() == []
