"""Shared FastAPI dependencies (auth, DB session)."""
import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.csrf import verify_csrf
from app.core.security import ACCESS_COOKIE, decode_access_token
from app.db.session import get_db
from app.models.user import User

# tokenUrl points at our login endpoint so /docs "Authorize" works. auto_error is
# off because the token may also arrive as a cookie.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_current_user(
    request: Request,
    bearer: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the current user from a Bearer header or the access cookie.

    The header wins when both are present. The token is validated on every
    request and the user is loaded from the database, so a deleted or deactivated
    user is rejected immediately. Cookie-authenticated state-changing requests
    must also pass the CSRF origin check.
    """
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = bearer
    from_cookie = False
    if not token:
        token = request.cookies.get(ACCESS_COOKIE)
        from_cookie = token is not None
    if not token:
        raise credentials_exc
    subject = decode_access_token(token)
    if subject is None:
        raise credentials_exc
    try:
        user_id = uuid.UUID(subject)
    except (ValueError, TypeError):
        raise credentials_exc from None

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise credentials_exc
    if from_cookie:
        verify_csrf(request, settings.cors_origins)
    return user
