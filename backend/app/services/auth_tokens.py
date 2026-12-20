"""Refresh-token store: issue, rotate, revoke.

The raw token is 256 random bits handed to the client once (as an httpOnly
cookie). Only its SHA-256 hash is stored, so a database leak does not yield
usable tokens. A refresh token is single use: rotating it revokes the old row
and issues a new one, and presenting a revoked or expired token fails.
"""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.refresh_token import RefreshToken
from app.models.user import User


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def issue_refresh_token(db: Session, user: User) -> str:
    """Create a refresh token for `user` and return the raw value (shown once)."""
    raw = secrets.token_urlsafe(32)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    db.commit()
    return raw


def rotate_refresh_token(db: Session, raw: str) -> tuple[User, str] | None:
    """Exchange a valid refresh token for a new one; None if it cannot be used.

    The revoke is a conditional UPDATE, so of two concurrent requests with the
    same token only one wins.
    """
    row = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw))
    ).scalars().first()
    if row is None or row.revoked or row.expires_at <= datetime.now(UTC):
        return None
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        return None
    claimed = db.execute(
        update(RefreshToken)
        .where(RefreshToken.id == row.id, RefreshToken.revoked.is_(False))
        .values(revoked=True)
    )
    if claimed.rowcount != 1:
        db.rollback()
        return None
    db.commit()
    return user, issue_refresh_token(db, user)


def revoke_refresh_token(db: Session, raw: str) -> None:
    """Revoke the token (no-op if unknown)."""
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(raw))
        .values(revoked=True)
    )
    db.commit()
