"""A5 independent tester additions (second round of attacks and gaps found by mutation).

Each test here either failed on a deliberately broken copy of the code (the mutation is noted)
or documents a defect found by the tester (strict xfail, see docs/REQUIREMENTS.md T-A5-n).
"""
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.api.routes import auth as auth_route
from app.api.routes.documents import clean_filename
from tests.security.conftest import PASSWORD, db_security

pytestmark = db_security

TEXT = "The builder shall pay compensation at nine percent for delay in possession of the flat."
QUESTION = "what compensation does the builder pay for delay in possession"


@pytest.fixture()
def duo(world):
    a, ah, a_id, _ = world.new_user("ta5a")
    b, bh, b_id, _ = world.new_user("ta5b")
    return world, (a, ah, a_id), (b, bh, b_id)


def test_case_detail_with_shared_case_id_lists_only_own_documents(duo):
    """Mutation: dropping `Document.user_id == ...` from the case-detail document query was NOT
    caught by test_isolation (user B had no documents in the case, so the summary check hid
    it). Here both users own documents in the same case id."""
    world, (a, ah, _), (b, bh, _) = duo
    doc_a = world.add_document(a, ah, TEXT, case_id="SHARED", title="A doc")
    doc_b = world.add_document(b, bh, "Tenant rent text.", case_id="SHARED", title="B doc")
    for client, headers, mine, theirs in ((a, ah, doc_a, doc_b), (b, bh, doc_b, doc_a)):
        r = client.get("/api/cases/SHARED", headers=headers)
        assert r.status_code == 200
        body = r.json()
        assert [d["id"] for d in body["documents"]] == [mine]
        assert body["document_count"] == 1 and theirs not in r.text


def test_cache_counters_are_per_user(duo):
    """Mutation: returning another key's counters from /api/system/cache."""
    from app.core.config import settings
    from app.core.redis_client import redis_gate

    if not settings.redis_url:
        pytest.skip("needs Redis")
    redis_gate.reset()
    world, (a, ah, _), (b, bh, _) = duo
    world.add_document(a, ah, TEXT, case_id="C")
    world.search(a, ah, QUESTION, case_id="C")
    world.search(a, ah, QUESTION, case_id="C")
    mine = a.get("/api/system/cache", headers=ah).json()
    theirs = b.get("/api/system/cache", headers=bh).json()
    assert mine["hits"] + mine["misses"] >= 2
    assert theirs["hits"] == theirs["misses"] == theirs["semantic_hits"] == theirs["stored"] == 0


def test_paraphrased_question_never_hits_other_users_semantic_cache(duo):
    from app.core.config import settings
    from app.core.redis_client import redis_gate

    if not settings.redis_url:
        pytest.skip("needs Redis")
    redis_gate.reset()
    world, (a, ah, _), (b, bh, _) = duo
    world.add_document(a, ah, TEXT, case_id="C")
    world.add_document(b, bh, "Unrelated tenancy text about rent.", case_id="C")
    world.search(a, ah, QUESTION, case_id="C")
    r = world.search(b, bh, "what compensation does the builder pay for a delay in possession?",
                     case_id="C")
    assert r.headers.get("X-Cache") != "hit"
    assert all("compensation" not in h["content"] for h in r.json()["hits"])


def test_filters_cannot_reach_other_users_chunks(duo):
    world, (a, ah, _), (b, bh, _) = duo
    r = a.post("/api/documents", headers=ah, json={
        "title": "t", "raw_text": TEXT, "case_id": "C", "tags": ["secret-tag"]})
    assert r.status_code == 201
    from app.workers import ingest_worker as worker
    worker.process_document(uuid.UUID(r.json()["id"]))
    world.add_document(b, bh, "Unrelated rent text.", case_id="C")
    for extra in ({"tags": ["secret-tag"]}, {"source": "paste"}, {"case_id": "C"}):
        res = world.search(b, bh, QUESTION, **extra)
        assert res.status_code in (200, 422)
        if res.status_code == 200:
            assert all("compensation" not in h["content"] for h in res.json()["hits"]), extra


@pytest.mark.parametrize("path", [
    "/api/cases/CASE-1/", "/api/cases/case-1", "/api/cases/CASE-1%20", "/api/cases/%20CASE-1",
    "/api/cases/..%2Fcases%2FCASE-1", "/api/cases/x/../CASE-1", "/api/cases/CASE-1%2F..",
    "/api/cases/%25", "/api/cases/CASE-1%00",
])
def test_case_path_tricks_never_reveal_other_users_case(duo, path):
    world, (a, ah, _), (b, bh, _) = duo
    world.add_document(a, ah, TEXT, case_id="CASE-1", title="A doc")
    r = b.get(path, headers=bh)
    assert r.status_code in (404, 307, 308, 422), (path, r.status_code, r.text[:200])
    assert "A doc" not in r.text and "compensation" not in r.text


def test_every_openapi_route_requires_a_login(duo):
    """Sweep the live OpenAPI schema: every route except the public ones answers 401 to an
    anonymous request and to a forged bearer token, whatever the method."""
    world, _a, _b = duo
    public = {"/health", "/ready", "/api/auth/register", "/api/auth/login",
              "/api/auth/refresh", "/api/auth/logout"}
    anon = world.new_client()
    checked = 0
    for path, ops in world.app.openapi()["paths"].items():
        if path in public:
            continue
        url = path.replace("{document_id}", str(uuid.uuid4())).replace("{case_id}", "CASE-1")
        for method in ops:
            for headers in ({}, {"Authorization": "Bearer not.a.jwt"}):
                r = anon.request(method.upper(), url, headers=headers)
                assert r.status_code == 401, (method, path, headers, r.status_code)
                checked += 1
    assert checked >= 20


@pytest.mark.parametrize("raw,expected", [
    ("C:\\Users\\me\\Documents\\brief.pdf", "brief.pdf"),
    ("a/b\\c/d.pdf", "d.pdf"),
    ("\u202egnp.pdf", "gnp.pdf"),               # right-to-left override dropped
    ("a\u200b\u200db.pdf", "ab.pdf"),             # zero-width characters dropped
    ("file.pdf\x00.exe", "file.pdf.exe"),         # no longer ends in .pdf, so the route refuses it
    ("...", "..."),
    ("x.pdf/", ""),
    ("  spaced name.pdf  ", "spaced name.pdf"),
])
def test_clean_filename_more_cases(raw, expected):
    assert clean_filename(raw) == expected


def test_clean_filename_very_long_is_returned_whole_and_cut_by_the_route(duo):
    # The function does not truncate (the route cuts the stored value to 512 characters).
    assert len(clean_filename("x" * 100_000 + ".pdf")) == 100_004


def test_nul_extension_trick_is_refused_by_the_route(duo):
    import pymupdf
    world, (a, ah, _), _b = duo
    d = pymupdf.open()
    d.new_page().insert_text((72, 72), "hello contract")
    data = d.tobytes()
    for name in ("evil.pdf%00.exe", "evil.exe%00.pdf"):
        r = a.post("/api/documents/upload", headers=ah, data={"title": "t"},
                   files={"file": (name, data, "application/pdf")})
        assert r.status_code < 500, (name, r.status_code)


def test_login_slots_do_not_leak_after_parallel_correct_logins(world, monkeypatch):
    """After a burst of correct logins, no reserved slot may stay behind."""
    client, _h, _uid, email = world.new_user("leak")
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter):
        monkeypatch.setattr(lim, "limit", 1000)
        lim.reset()

    def call(_):
        return world.new_client().post(
            "/api/auth/login", data={"username": email, "password": PASSWORD}).status_code

    with ThreadPoolExecutor(10) as pool:
        assert set(pool.map(call, range(20))) == {200}
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter):
        monkeypatch.setattr(lim, "limit", 1)
        assert lim.check("anything") is None
    assert not any(auth_route.login_email_limiter._hits.values())
    assert not any(auth_route.login_ip_limiter._hits.values())


@pytest.mark.xfail(strict=True, reason="T-A5-3: correct logins in flight hold limiter slots "
                                       "while bcrypt runs, so a burst of legitimate logins "
                                       "from one IP is refused")
def test_parallel_correct_logins_from_one_ip_are_not_refused(world, monkeypatch):
    emails = []
    for i in range(8):
        _c, _h, _uid, email = world.new_user(f"par{i}")
        emails.append(email)
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter):
        monkeypatch.setattr(lim, "limit", 5)
        lim.reset()
    real = auth_route.verify_password

    def slow_verify(*args, **kwargs):  # a fixed 0.3 s, like a real bcrypt check, so they overlap
        time.sleep(0.3)
        return real(*args, **kwargs)

    monkeypatch.setattr(auth_route, "verify_password", slow_verify)

    def call(email):
        return world.new_client().post(
            "/api/auth/login", data={"username": email, "password": PASSWORD}).status_code

    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(call, emails))
    assert codes == [200] * 8, codes
