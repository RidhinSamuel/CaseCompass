"""Password hashing and JWT access tokens.

Passwords: the `bcrypt` package directly (passlib is unmaintained). Hashes written
by the earlier passlib-based code are plain `$2b$` bcrypt strings and verify
unchanged.

Access tokens: HS-family JWTs via PyJWT with the algorithm pinned from settings.
Every token carries `sub`, `iat`, `exp`, `jti`, `iss` and `aud`; decoding rejects
a missing claim, a wrong issuer or audience, an expired token, any other
algorithm (including `none`), and anything longer than `MAX_TOKEN_LENGTH`.
"""
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import settings

# Cookie names (the access cookie is sent on every API call; the refresh cookie
# only to /api/auth, see app/api/routes/auth.py).
ACCESS_COOKIE = "cc_access"
REFRESH_COOKIE = "cc_refresh"

# Real tokens are a few hundred bytes; refuse absurd input before parsing it.
MAX_TOKEN_LENGTH = 8 * 1024

_REQUIRED_CLAIMS = ["sub", "iat", "exp", "jti", "iss", "aud"]
# bcrypt only uses the first 72 bytes of the password. Older bcrypt releases cut
# silently, newer ones raise; truncating here keeps both old and new hashes valid.
_BCRYPT_MAX_BYTES = 72


def _pw_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(password: str) -> str:
    """Return a bcrypt hash for the given plaintext password."""
    return bcrypt.hashpw(_pw_bytes(password), bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    """Compare a plaintext password against a bcrypt hash (constant time)."""
    try:
        return bcrypt.checkpw(_pw_bytes(plain), hashed.encode("ascii"))
    except ValueError:  # malformed hash
        return False


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    """Create a signed JWT access token carrying the user's id as `sub`."""
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "jti": uuid.uuid4().hex,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> str | None:
    """Return the subject (`sub`) if the token is valid, else None."""
    if not token or len(token) > MAX_TOKEN_LENGTH:
        return None
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": _REQUIRED_CLAIMS},
        )
    except jwt.PyJWTError:
        return None
    subject = payload.get("sub")
    return subject if isinstance(subject, str) else None
