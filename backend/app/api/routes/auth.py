"""Authentication routes: register, login, refresh, logout, who-am-I.

Session model: login sets two httpOnly cookies, a short-lived access JWT
(`cc_access`) and an opaque refresh token (`cc_refresh`, scoped to /api/auth,
stored hashed in Postgres). `POST /api/auth/refresh` rotates the refresh token
and issues a new access token; `POST /api/auth/logout` revokes it and clears both
cookies. The login body also returns the access token so API clients can use an
`Authorization: Bearer` header instead of cookies.
"""
import math

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.csrf import verify_csrf
from app.core.keyed_lock import InflightCounter, KeyedLock, LockTimeoutError
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    create_access_token,
    hash_password,
    verify_password,
)
from app.core.text_safety import has_nul
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import Token, UserCreate, UserRead, normalise_email
from app.services.auth_tokens import (
    issue_refresh_token,
    revoke_refresh_token,
    rotate_refresh_token,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Counted in Redis when available (shared by all API processes), else in process (see
# app/core/rate_limit.py). Login counts failures only: one limiter keyed by email, one by IP.
login_email_limiter = SlidingWindowLimiter(
    settings.login_rate_limit_per_minute, 60, name="login-email"
)
login_ip_limiter = SlidingWindowLimiter(settings.login_rate_limit_per_minute, 60, name="login-ip")
login_lock = KeyedLock("login")
login_ip_inflight = InflightCounter("login-ip")
register_limiter = SlidingWindowLimiter(
    settings.register_rate_limit_per_minute, 60, name="register"
)

# Verified when the email is unknown so that response time does not reveal
# whether an account exists.
_DUMMY_HASH = hash_password("dummy-password-for-timing")

_REFRESH_COOKIE_PATH = "/api/auth"


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _too_many(wait: float, what: str) -> HTTPException:
    seconds = max(1, math.ceil(wait))
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Too many {what}. Try again in {seconds} seconds.",
        headers={"Retry-After": str(seconds)},
    )


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    secure = settings.is_production
    response.set_cookie(
        ACCESS_COOKIE, access_token, max_age=settings.access_token_expire_minutes * 60,
        path="/", httponly=True, secure=secure, samesite="lax",
    )
    response.set_cookie(
        REFRESH_COOKIE, refresh_token, max_age=settings.refresh_token_expire_days * 86400,
        path=_REFRESH_COOKIE_PATH, httponly=True, secure=secure, samesite="lax",
    )


def _clear_auth_cookies(response: Response) -> None:
    secure = settings.is_production
    response.delete_cookie(
        ACCESS_COOKIE, path="/", httponly=True, secure=secure, samesite="lax"
    )
    response.delete_cookie(
        REFRESH_COOKIE, path=_REFRESH_COOKIE_PATH, httponly=True, secure=secure, samesite="lax"
    )


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserCreate, request: Request, db: Session = Depends(get_db)
) -> User:
    """Create a new user account (rate limited per client IP)."""
    wait = register_limiter.hit(_client_ip(request))
    if wait is not None:
        raise _too_many(wait, "registration attempts")
    existing = db.execute(select(User).where(func.lower(User.email) == payload.email)).scalars().first()
    if existing is not None:
        # Owner decision (Q10): keep 409 with a clear message, even though it
        # reveals that the address is registered.
        raise HTTPException(
            status_code=409, detail="Email already registered. Try signing in instead."
        )
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(
    request: Request,
    response: Response,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Token:
    """Exchange email/password for an access token (body + cookie) and a refresh cookie.

    Failed attempts are counted per email and per client IP; once either reaches
    LOGIN_RATE_LIMIT_PER_MINUTE the next attempt gets 429 with Retry-After.
    """
    # Same normalisation as register (trim, lower-case, Unicode NFC), or an address typed in
    # decomposed form could register but never log in (T-A3-5).
    email_key = normalise_email(form.username)
    ip_key = _client_ip(request)
    # Attempts for ONE account are checked one at a time (T-A5-1, T-A5-3): failures are counted
    # after the password check, so parallel guesses would otherwise all pass the lock-out check
    # before any failure was recorded. Other accounts are not delayed, and parallel correct
    # logins are never refused, they only wait their turn.
    try:
        with login_lock.hold(email_key, timeout=10), login_ip_inflight.running(ip_key) as running:
            # Attempts of this IP running right now count as failures that are not recorded yet
            # (up to a margin), so a parallel spray at many accounts cannot all pass (T-R1-2).
            # Counted only once the attempt holds its account's lock: an attempt that is just
            # waiting for the lock is not guessing (T-D4-4).
            limit = login_ip_limiter.limit
            if limit > 0 and (
                login_ip_limiter.count(ip_key) + running - 1
                >= limit + settings.login_ip_inflight_margin
            ):
                raise _too_many(1, "failed login attempts")
            for limiter, key in ((login_email_limiter, email_key), (login_ip_limiter, ip_key)):
                wait = limiter.check(key)
                if wait is not None:
                    raise _too_many(wait, "failed login attempts")
            # Compared lower-cased on both sides: accounts created before email normalisation
            # may still be stored with capitals, and they must keep working without a migration.
            # A NUL character cannot be in any stored email and would make the database raise,
            # so such a username is treated as an unknown account (same 401 and timing).
            user = None if has_nul(email_key) else db.execute(
                select(User).where(func.lower(User.email) == email_key)
            ).scalars().first()
            # Always run one bcrypt verify, so unknown emails take as long as wrong passwords.
            password_ok = verify_password(
                form.password, user.hashed_password if user is not None else _DUMMY_HASH
            )
            if user is None or not password_ok or not user.is_active:
                login_email_limiter.hit(email_key)
                login_ip_limiter.hit(ip_key)
                raise HTTPException(status_code=401, detail="Invalid credentials")
    except LockTimeoutError:
        raise _too_many(1, "login attempts for this account") from None

    login_email_limiter.clear(email_key)
    access = create_access_token(subject=str(user.id))
    _set_auth_cookies(response, access, issue_refresh_token(db, user))
    return Token(access_token=access)


@router.post("/refresh", response_model=Token)
def refresh(
    request: Request, response: Response, db: Session = Depends(get_db)
) -> Token | JSONResponse:
    """Rotate the refresh cookie and issue a new access token."""
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise HTTPException(status_code=401, detail="No refresh token")
    verify_csrf(request, settings.cors_origins)
    rotated = rotate_refresh_token(db, raw)
    if rotated is None:
        # Not an HTTPException: headers set on the injected Response would be lost.
        failed = JSONResponse(
            status_code=401, content={"detail": "Invalid or expired refresh token"}
        )
        _clear_auth_cookies(failed)
        return failed
    user, new_refresh = rotated
    access = create_access_token(subject=str(user.id))
    _set_auth_cookies(response, access, new_refresh)
    return Token(access_token=access)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    """Revoke the refresh token (if any) and clear both auth cookies."""
    raw = request.cookies.get(REFRESH_COOKIE)
    if raw or request.cookies.get(ACCESS_COOKIE):
        verify_csrf(request, settings.cors_origins)
    if raw:
        revoke_refresh_token(db, raw)
    out = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_auth_cookies(out)
    return out


@router.get("/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user)) -> User:
    """Return the current user (useful for the frontend after login)."""
    return current_user
