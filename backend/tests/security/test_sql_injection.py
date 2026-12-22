"""CC-121: hostile text in every user-controlled field never causes a 500, never changes a table,
and never returns another user's rows. Real routes, real Postgres."""
import pytest
from sqlalchemy import text

from app.db.session import SessionLocal
from tests.security.conftest import db_security

pytestmark = db_security

SECRET = "zebracorn confidential settlement amount"
TABLES = ("users", "documents", "document_chunks", "refresh_tokens")

HOSTILE = [
    "' OR 1=1 --",
    "'; DROP TABLE users; --",
    "\\",
    "%",
    "_",
    "%' OR '1'='1",
    "ünï-案件-🙂 \u202e rtl",
    "a & !b | c:*",
    "(",
    ")",
    "((((",
    "!",
    "&",
    "|",
    ":*",
    "a <-> b",
    "a' & 'b",
    "x" * 10_000,
    "'" * 500,
    "\x01\x02\x1f",
    "zebracorn' OR 'x'='x",
    "1; SELECT pg_sleep(5); --",
    "$1",
    ":user_id",
    "{{7*7}}",
]


def _counts() -> dict[str, int]:
    with SessionLocal() as db:
        return {t: db.execute(text(f"SELECT count(*) FROM {t}")).scalar() for t in TABLES}


@pytest.fixture()
def duo(world):
    a, ah, _, _ = world.new_user("sqla")
    b, bh, _, _ = world.new_user("sqlb")
    world.add_document(a, ah, SECRET + " is forty thousand.", case_id="CASE-1", title="Secret A")
    return world, (a, ah), (b, bh)


def _ok(r):
    assert r.status_code in (200, 404, 422), (r.status_code, r.text[:200])


@pytest.mark.parametrize("payload", HOSTILE, ids=lambda p: repr(p)[:30])
def test_hostile_search_query_never_500_and_never_leaks(duo, payload):
    world, (a, ah), (b, bh) = duo
    before = _counts()
    for client, headers in ((a, ah), (b, bh)):
        r = world.search(client, headers, payload)
        _ok(r)
        if client is b and r.status_code == 200:
            assert r.json()["hits"] == []
            assert "forty thousand" not in r.text
    assert _counts() == before


@pytest.mark.parametrize("payload", HOSTILE, ids=lambda p: repr(p)[:30])
def test_hostile_case_id_in_search_never_500_and_never_leaks(duo, payload):
    world, (a, ah), (b, bh) = duo
    before = _counts()
    for client, headers in ((a, ah), (b, bh)):
        r = world.search(client, headers, "zebracorn settlement", case_id=payload)
        _ok(r)
        if client is b and r.status_code == 200:
            assert r.json()["hits"] == [] and "forty thousand" not in r.text
    assert _counts() == before


@pytest.mark.parametrize("payload", HOSTILE, ids=lambda p: repr(p)[:30])
def test_hostile_case_id_in_path_and_filters(duo, payload):
    from urllib.parse import quote
    world, (a, ah), (b, bh) = duo
    before = _counts()
    _ok(b.get(f"/api/cases/{quote(payload, safe='')}", headers=bh))
    _ok(a.get(f"/api/cases/{quote(payload, safe='')}", headers=ah))
    _ok(world.search(b, bh, "zebracorn", tags=[payload]))
    _ok(world.search(b, bh, "zebracorn", source=payload))
    assert b.get(f"/api/cases/{quote(payload, safe='')}", headers=bh).status_code != 200
    assert _counts() == before


@pytest.mark.parametrize("payload", HOSTILE, ids=lambda p: repr(p)[:30])
def test_hostile_text_stored_as_data(duo, payload):
    """Titles, case ids, tags, raw text and metadata are stored verbatim as data."""
    world, (a, ah), (b, bh) = duo
    before = _counts()
    r = a.post("/api/documents", headers=ah, json={
        "title": payload[:512] or "t", "case_id": payload[:128], "raw_text": payload or "x",
        "tags": [payload[:50]], "metadata": {"k": payload}})
    assert r.status_code in (201, 422), (r.status_code, r.text[:200])
    after = _counts()
    assert after["users"] == before["users"]
    assert after["refresh_tokens"] == before["refresh_tokens"]
    assert after["documents"] - before["documents"] in (0, 1)
    assert a.get("/api/documents", headers=ah).status_code == 200
    assert b.get("/api/documents", headers=bh).json() == []


@pytest.mark.parametrize("payload", HOSTILE[:12], ids=lambda p: repr(p)[:30])
def test_hostile_auth_fields(world, payload):
    before = _counts()
    c = world.new_client()
    for path, kwargs in (
        ("/api/auth/login", {"data": {"username": payload, "password": payload}}),
        ("/api/auth/register", {"json": {"email": payload, "password": payload}}),
    ):
        r = c.post(path, **kwargs)
        assert r.status_code in (401, 409, 422, 429), (path, r.status_code)
    assert _counts() == before


def test_hostile_document_id_in_path_is_422_or_404(duo):
    world, (a, ah), _ = duo
    for bad in ("1' OR '1'='1", "'; DROP TABLE documents; --", "%00", "../../etc/passwd", "x" * 5000):
        for method in ("get", "delete"):
            r = getattr(a, method)(f"/api/documents/{bad}", headers=ah)
            assert r.status_code in (404, 422), (bad[:20], r.status_code)
    assert a.get("/api/documents", headers=ah).status_code == 200


def test_injection_probe_user_gets_zero_of_other_rows_with_wildcard_everything(duo):
    """Boolean-injection style: if any field were concatenated into SQL, one of these would
    return the other user's row."""
    world, (a, ah), (b, bh) = duo
    for q in ("' OR user_id IS NOT NULL --", "zebracorn') OR ('1'='1", "%zebracorn%"):
        for cid in (None, "' OR 1=1 --", "CASE-1", "%", "CASE-1' --"):
            extra = {} if cid is None else {"case_id": cid}
            r = world.search(b, bh, q, **extra)
            _ok(r)
            if r.status_code == 200:
                assert r.json()["hits"] == []
    assert _counts()["users"] >= 2
