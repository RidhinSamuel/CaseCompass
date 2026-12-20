"""CC-124: hostile JWTs must all be rejected with 401 by a protected route.

Forged tokens are assembled by hand (base64 + HMAC) so these tests do not depend
on the JWT library under test.
"""
import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest

from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import get_db

pytestmark = pytest.mark.security

USER_ID = uuid.uuid4()
ME = "/api/auth/me"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _forge(header: dict, payload: dict, key: bytes | None, sig: bytes | None = None) -> str:
    signing_input = f"{_b64(json.dumps(header).encode())}.{_b64(json.dumps(payload).encode())}"
    if sig is None:
        sig = hmac.new(key, signing_input.encode(), hashlib.sha256).digest() if key else b""
    return f"{signing_input}.{_b64(sig)}"


def _claims(**overrides) -> dict:
    base = {"sub": str(USER_ID), "exp": int(time.time()) + 600}
    base.update(overrides)
    return {k: v for k, v in base.items() if v is not None}


class _FakeDB:
    """Stands in for a Session: `get(User, id)` returns the configured user."""

    def __init__(self, user):
        self.user = user

    def get(self, _model, _pk):
        return self.user


@pytest.fixture()
def api(app, client):
    active = SimpleNamespace(id=USER_ID, email="a@example.com", full_name=None,
                             is_active=True, created_at="2026-01-01T00:00:00Z")
    state = {"user": active}
    app.dependency_overrides[get_db] = lambda: _FakeDB(state["user"])
    yield client, state
    app.dependency_overrides.clear()


def _get(client, token):
    return client.get(ME, headers={"Authorization": f"Bearer {token}"})


def test_baseline_valid_token_is_accepted(api):
    client, _ = api
    assert _get(client, create_access_token(str(USER_ID))).status_code == 200


def test_no_token_is_401_with_bearer_challenge(api):
    client, _ = api
    r = client.get(ME)
    assert r.status_code == 401
    assert r.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("alg", ["none", "None", "NONE"])
def test_alg_none_rejected(api, alg):
    client, _ = api
    token = _forge({"alg": alg, "typ": "JWT"}, _claims(), None, sig=b"")
    assert _get(client, token).status_code == 401


def test_alg_none_with_non_empty_signature_rejected(api):
    client, _ = api
    token = _forge({"alg": "none", "typ": "JWT"}, _claims(), None, sig=b"junk")
    assert _get(client, token).status_code == 401


def test_wrong_secret_rejected(api):
    client, _ = api
    token = _forge({"alg": "HS256", "typ": "JWT"}, _claims(), b"some-other-secret-value-0123456789")
    assert _get(client, token).status_code == 401


def test_rs256_header_confusion_rejected(api):
    """Header says RS256 but the signature is an HMAC keyed with public-key-like bytes."""
    client, _ = api
    fake_public_key = b"-----BEGIN PUBLIC KEY-----\nMFwwDQYJKoZIhvcNAQEBBQADSwAwSAJBAL\n-----END PUBLIC KEY-----\n"
    token = _forge({"alg": "RS256", "typ": "JWT"}, _claims(), fake_public_key)
    assert _get(client, token).status_code == 401


def test_rs256_header_signed_with_the_real_secret_still_rejected(api):
    """Algorithm is pinned: a header alg other than the configured one is refused."""
    client, _ = api
    token = _forge({"alg": "RS256", "typ": "JWT"}, _claims(), settings.jwt_secret_key.encode())
    assert _get(client, token).status_code == 401


def test_tampered_payload_rejected(api):
    client, _ = api
    good = create_access_token(str(USER_ID))
    header, _payload, sig = good.split(".")
    evil = _b64(json.dumps(_claims(sub=str(uuid.uuid4()))).encode())
    assert _get(client, f"{header}.{evil}.{sig}").status_code == 401


def test_other_users_sub_without_valid_signature_rejected(api):
    client, _ = api
    token = _forge({"alg": "HS256", "typ": "JWT"}, _claims(sub=str(uuid.uuid4())), b"x" * 40)
    assert _get(client, token).status_code == 401


def test_missing_exp_rejected(api):
    client, _ = api
    token = _forge({"alg": "HS256", "typ": "JWT"}, _claims(exp=None), settings.jwt_secret_key.encode())
    assert _get(client, token).status_code == 401


def test_expired_token_rejected(api):
    client, _ = api
    token = create_access_token(str(USER_ID), expires_delta=timedelta(minutes=-5))
    assert _get(client, token).status_code == 401


def test_non_uuid_sub_rejected(api):
    client, _ = api
    token = create_access_token("not-a-uuid")
    assert _get(client, token).status_code == 401


def test_oversized_token_rejected(api):
    client, _ = api
    token = _forge(
        {"alg": "HS256", "typ": "JWT"},
        _claims(pad="A" * 9000),
        settings.jwt_secret_key.encode(),
    )
    assert len(token) > 8 * 1024
    assert _get(client, token).status_code == 401


@pytest.mark.parametrize("junk", ["", "abc", "a.b", "a.b.c", "....", "\x00\x01"])
def test_garbage_rejected(api, junk):
    client, _ = api
    assert _get(client, junk or "x").status_code == 401


def test_token_of_deleted_user_rejected(api):
    client, state = api
    token = create_access_token(str(USER_ID))
    state["user"] = None
    assert _get(client, token).status_code == 401


def test_token_of_inactive_user_rejected(api):
    client, state = api
    token = create_access_token(str(USER_ID))
    state["user"].is_active = False
    assert _get(client, token).status_code == 401
