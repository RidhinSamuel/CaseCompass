"""CSRF defence for cookie-authenticated, state-changing requests."""
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.core.csrf import verify_csrf

pytestmark = pytest.mark.unit

ALLOWED = ["http://localhost:5173", "https://app.example.com"]


def _request(method="POST", **headers) -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "method": method, "path": "/x", "headers": raw})


def test_safe_methods_need_no_origin():
    for method in ("GET", "HEAD", "OPTIONS"):
        verify_csrf(_request(method), ALLOWED)


def test_allowed_origin_passes():
    verify_csrf(_request(origin="https://app.example.com"), ALLOWED)


def test_trailing_slash_and_case_are_normalised():
    verify_csrf(_request(origin="HTTPS://App.Example.com/"), ALLOWED)


def test_foreign_origin_rejected():
    with pytest.raises(HTTPException) as exc:
        verify_csrf(_request(origin="https://evil.example"), ALLOWED)
    assert exc.value.status_code == 403


def test_origin_null_rejected():
    with pytest.raises(HTTPException):
        verify_csrf(_request(origin="null"), ALLOWED)


def test_missing_origin_and_referer_rejected():
    with pytest.raises(HTTPException) as exc:
        verify_csrf(_request(), ALLOWED)
    assert exc.value.status_code == 403


def test_referer_is_used_when_origin_is_absent():
    verify_csrf(_request(referer="http://localhost:5173/documents?x=1"), ALLOWED)


def test_foreign_referer_rejected():
    with pytest.raises(HTTPException):
        verify_csrf(_request(referer="https://evil.example/https://app.example.com/"), ALLOWED)


def test_origin_wins_over_referer():
    with pytest.raises(HTTPException):
        verify_csrf(
            _request(origin="https://evil.example", referer="https://app.example.com/a"),
            ALLOWED,
        )


def test_prefix_lookalike_origin_rejected():
    with pytest.raises(HTTPException):
        verify_csrf(_request(origin="https://app.example.com.evil.example"), ALLOWED)
