"""Unit tests for password hashing and JWT round-trip."""
import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


@pytest.mark.unit
def test_password_hash_verifies():
    h = hash_password("s3cret-pass!")
    assert verify_password("s3cret-pass!", h)
    assert not verify_password("wrong", h)


@pytest.mark.unit
def test_jwt_roundtrip():
    token = create_access_token(subject="user-123")
    assert decode_access_token(token) == "user-123"


@pytest.mark.unit
def test_jwt_bad_token_returns_none():
    assert decode_access_token("not-a-real-token") is None


# --- CC-005: claims, pinned algorithm, size cap, legacy hashes ---

import jwt as pyjwt  # noqa: E402

from app.core.config import settings  # noqa: E402

# Produced by the previous implementation (passlib + bcrypt 3.2.0) before the move
# to the `bcrypt` package; existing users' hashes must keep verifying.
LEGACY_HASH = "$2b$12$LW2opG7LaL59wCIvsqkBRO0jLkTUQqQv.qCZ3t94D.ugo1oMJNdB6"


@pytest.mark.unit
def test_legacy_passlib_bcrypt_hash_still_verifies():
    assert verify_password("legacy-Pass-123", LEGACY_HASH)
    assert not verify_password("legacy-Pass-124", LEGACY_HASH)


@pytest.mark.unit
def test_long_password_is_handled_like_before():
    # bcrypt only reads 72 bytes; passwords up to 128 chars must hash and verify.
    pw = "x" * 128
    assert verify_password(pw, hash_password(pw))


@pytest.mark.unit
def test_token_carries_standard_claims():
    token = create_access_token(subject="user-123")
    claims = pyjwt.decode(token, options={"verify_signature": False})
    assert claims["sub"] == "user-123"
    assert claims["iss"] == settings.jwt_issuer
    assert claims["aud"] == settings.jwt_audience
    assert claims["jti"] and claims["iat"] and claims["exp"]
    assert claims["exp"] - claims["iat"] == settings.access_token_expire_minutes * 60


@pytest.mark.unit
def test_each_token_has_a_unique_jti():
    a = pyjwt.decode(create_access_token("u"), options={"verify_signature": False})["jti"]
    b = pyjwt.decode(create_access_token("u"), options={"verify_signature": False})["jti"]
    assert a != b


@pytest.mark.unit
@pytest.mark.parametrize("claim,value", [("iss", "someone-else"), ("aud", "another-api")])
def test_wrong_issuer_or_audience_rejected(claim, value):
    claims = pyjwt.decode(create_access_token("u"), options={"verify_signature": False})
    claims[claim] = value
    token = pyjwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    assert decode_access_token(token) is None


@pytest.mark.unit
@pytest.mark.parametrize("claim", ["iss", "aud", "exp", "iat", "jti", "sub"])
def test_missing_required_claim_rejected(claim):
    claims = pyjwt.decode(create_access_token("u"), options={"verify_signature": False})
    del claims[claim]
    token = pyjwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    assert decode_access_token(token) is None


@pytest.mark.unit
def test_token_over_8kb_rejected_even_if_signature_is_valid():
    claims = pyjwt.decode(create_access_token("u"), options={"verify_signature": False})
    claims["pad"] = "A" * 9000
    token = pyjwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    assert decode_access_token(token) is None


@pytest.mark.unit
def test_default_access_token_lifetime_is_15_minutes():
    assert settings.access_token_expire_minutes == 15
