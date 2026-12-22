"""CC-125: rate limits and abuse controls under parallel load, through the real routes.

Bursts use a thread pool with one TestClient per thread. The limits are set small inside the
tests (the limiter objects are patched) so a 50-request burst crosses them.
"""
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from app.api.routes import auth as auth_route
from app.api.routes import search as search_route
from app.services import rag
from tests.security.conftest import PASSWORD, db_security

pytestmark = db_security

REAL_GENERATE = rag._generate  # captured before the `world` fixture replaces it
BURST = 50
THREADS = 10


def _burst(fn, n=BURST, threads=THREADS):
    with ThreadPoolExecutor(max_workers=threads) as pool:
        return list(pool.map(fn, range(n)))


def _retry_after(r) -> int:
    assert "Retry-After" in r.headers, r.text
    return int(r.headers["Retry-After"])


@pytest.fixture()
def one_user(world):
    client, headers, _uid, email = world.new_user("rl")
    world.add_document(client, headers, "The builder shall pay compensation for delay.")
    return world, client, headers, email


def test_search_burst_never_exceeds_per_user_minute_limit(one_user, monkeypatch):
    world, _c, headers, _e = one_user
    monkeypatch.setattr(search_route.per_minute_limiter, "limit", 10)
    search_route.per_minute_limiter.reset()

    def call(i):
        return world.search(world.new_client(), headers, f"compensation delay {i}")

    codes = [r.status_code for r in _burst(call)]
    assert codes.count(200) == 10, codes
    assert codes.count(429) == BURST - 10, codes
    assert set(codes) == {200, 429}


def test_search_burst_never_exceeds_daily_limit(one_user, monkeypatch):
    world, _c, headers, _e = one_user
    monkeypatch.setattr(search_route.per_day_limiter, "limit", 7)
    search_route.per_day_limiter.reset()
    codes = [r.status_code for r in _burst(
        lambda i: world.search(world.new_client(), headers, f"compensation {i}"))]
    assert codes.count(200) == 7 and codes.count(429) == BURST - 7, codes


def test_limits_are_per_user(world, monkeypatch):
    a, ah, _, _ = world.new_user("rla")
    b, bh, _, _ = world.new_user("rlb")
    world.add_document(a, ah, "The builder shall pay compensation.")
    world.add_document(b, bh, "The tenant shall pay rent.")
    monkeypatch.setattr(search_route.per_minute_limiter, "limit", 5)
    search_route.per_minute_limiter.reset()
    burst_a = [r.status_code for r in _burst(
        lambda i: world.search(world.new_client(), ah, f"compensation {i}"), n=30)]
    assert burst_a.count(200) == 5 and burst_a.count(429) == 25
    # A is exhausted, B has a full allowance.
    assert world.search(a, ah, "again").status_code == 429
    codes_b = [world.search(b, bh, f"rent {i}").status_code for i in range(5)]
    assert codes_b == [200] * 5
    assert world.search(b, bh, "one more").status_code == 429


def test_search_retry_after_is_accurate(one_user, monkeypatch):
    world, client, headers, _e = one_user
    lim = search_route.per_minute_limiter
    monkeypatch.setattr(lim, "limit", 2)
    monkeypatch.setattr(lim, "window", 3)
    lim.reset()
    assert world.search(client, headers, "compensation 1").status_code == 200
    assert world.search(client, headers, "compensation 2").status_code == 200
    blocked = world.search(client, headers, "compensation 3")
    assert blocked.status_code == 429
    wait = _retry_after(blocked)
    assert 1 <= wait <= 3, wait  # never longer than the window
    assert str(wait) in blocked.json()["detail"]
    time.sleep(wait + 0.2)
    assert world.search(client, headers, "compensation 4").status_code == 200


def test_global_llm_cap_holds_under_parallel_burst_across_users(world, monkeypatch):
    """The cap on outgoing LLM calls is global, not per user: 2 users x 25 parallel searches
    make exactly `limit` provider calls; the rest get 429 + Retry-After."""
    calls: list[int] = []

    def counting_generate(messages):
        # Real limiter + real provider-call path, with the HTTP client replaced.
        class _Completions:
            @staticmethod
            def create(**_kw):
                calls.append(1)
                msg = SimpleNamespace(content="ok")
                return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

        class _Client:
            chat = type("C", (), {"completions": _Completions})()

        monkeypatch.setattr(rag, "_get_client", lambda: _Client())
        return REAL_GENERATE(messages)

    monkeypatch.setattr(rag, "_generate", counting_generate)
    monkeypatch.setattr(rag.llm_limiter, "limit", 6)
    rag.llm_limiter.reset()
    a, ah, _, _ = world.new_user("llma")
    b, bh, _, _ = world.new_user("llmb")
    world.add_document(a, ah, "The builder shall pay compensation for delay.")
    world.add_document(b, bh, "The builder shall pay compensation for delay.")
    rag.llm_limiter.reset()
    heads = [ah, bh]

    def call(i):
        return world.search(world.new_client(), heads[i % 2], f"compensation delay builder {i}")

    results = _burst(call, n=50)
    codes = [r.status_code for r in results]
    assert len(calls) == 6, (len(calls), codes)
    assert codes.count(200) == 6 and codes.count(429) == 44, codes
    for r in results:
        if r.status_code == 429:
            assert 1 <= _retry_after(r) <= 60


def test_login_brute_force_is_blocked_after_the_limit(world, monkeypatch):
    client, _h, _uid, email = world.new_user("bf")
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter):
        monkeypatch.setattr(lim, "limit", 5)
        lim.reset()
    codes = []
    for i in range(50):
        r = client.post("/api/auth/login", data={"username": email, "password": f"wrong-{i}"})
        codes.append(r.status_code)
    assert codes[:5] == [401] * 5, codes[:8]
    assert set(codes[5:]) == {429}, codes
    blocked = client.post("/api/auth/login", data={"username": email, "password": PASSWORD})
    assert blocked.status_code == 429  # the right password is refused while blocked
    assert 1 <= _retry_after(blocked) <= 60


def test_login_parallel_brute_force_does_not_exceed_the_limit(world, monkeypatch):
    """50 wrong passwords from 10 threads must not buy more than `limit` guesses (T-A5-1)."""
    client, _h, _uid, email = world.new_user("bfp")
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter):
        monkeypatch.setattr(lim, "limit", 5)
        lim.reset()

    def call(i):
        return world.new_client().post(
            "/api/auth/login", data={"username": email, "password": f"wrong-{i}"})

    codes = [r.status_code for r in _burst(call)]
    assert codes.count(401) <= 5, f"{codes.count(401)} guesses got through a limit of 5"
    assert codes.count(429) >= BURST - 5


def test_login_retry_after_is_accurate(world, monkeypatch):
    client, _h, _uid, email = world.new_user("bfr")
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter):
        monkeypatch.setattr(lim, "limit", 3)
        monkeypatch.setattr(lim, "window", 3)
        lim.reset()
    for _ in range(3):
        assert client.post("/api/auth/login",
                           data={"username": email, "password": "bad"}).status_code == 401
    blocked = client.post("/api/auth/login", data={"username": email, "password": PASSWORD})
    assert blocked.status_code == 429
    wait = _retry_after(blocked)
    assert 1 <= wait <= 3
    time.sleep(wait + 0.2)
    ok = client.post("/api/auth/login", data={"username": email, "password": PASSWORD})
    assert ok.status_code == 200


def test_register_burst_is_limited_per_ip(world, monkeypatch):
    lim = auth_route.register_limiter
    monkeypatch.setattr(lim, "limit", 5)
    lim.reset()
    import uuid

    def call(i):
        email = f"rg-{uuid.uuid4().hex}@example.com"
        world.emails.append(email)
        return world.new_client().post("/api/auth/register",
                                       json={"email": email, "password": PASSWORD})

    codes = [r.status_code for r in _burst(call)]
    assert codes.count(201) == 5 and codes.count(429) == BURST - 5, codes


def test_successful_logins_are_not_counted(world, monkeypatch):
    client, _h, _uid, email = world.new_user("okl")
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter):
        monkeypatch.setattr(lim, "limit", 3)
        lim.reset()
    for _ in range(10):
        assert client.post("/api/auth/login",
                           data={"username": email, "password": PASSWORD}).status_code == 200
