"""Retest R1 (independent), T-R1-2: the per-IP failed-login limit is exceeded by a parallel
spray at many different accounts (each account has its own lock, the IP check runs before any
failure of the burst is counted). Measured on 2 uvicorn workers: 150 parallel wrong guesses at
150 different emails from one IP, limit 5: 84 got 401, 66 got 429."""
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.api.routes import auth as auth_route
from tests.security.conftest import db_security

pytestmark = db_security


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="T-R1-2: parallel guesses at different accounts all pass the IP check")
def test_parallel_spray_at_many_accounts_does_not_exceed_the_ip_limit(world, monkeypatch):
    for lim in (auth_route.login_email_limiter, auth_route.login_ip_limiter):
        monkeypatch.setattr(lim, "limit", 5)
        lim.reset()
    real = auth_route.verify_password

    def slow_verify(*args, **kwargs):
        time.sleep(0.3)
        return real(*args, **kwargs)

    monkeypatch.setattr(auth_route, "verify_password", slow_verify)

    def call(i):
        return world.new_client().post(
            "/api/auth/login", data={"username": f"nobody{i}@example.com", "password": "wrong"}
        ).status_code

    with ThreadPoolExecutor(30) as pool:
        codes = list(pool.map(call, range(30)))
    assert codes.count(401) <= 8, codes.count(401)
