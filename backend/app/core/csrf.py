"""CSRF defence for requests authenticated by a cookie.

Cookies are sent by the browser automatically, so a state-changing request from
another site would carry them. Two layers stop that:

1. The auth cookies are `SameSite=Lax`, so browsers do not attach them to
   cross-site POST/PUT/PATCH/DELETE requests.
2. `verify_csrf` (this module) requires the request's `Origin` (or, if absent,
   `Referer`) to be one of the allowed origins (`CORS_ORIGINS`). A missing header
   is refused: browsers always send Origin on cross-origin writes.

Requests authenticated with an `Authorization: Bearer` header are not affected
(a browser never adds that header by itself), so API clients and curl need no Origin.
"""
from urllib.parse import urlsplit

from fastapi import HTTPException, Request, status

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _normalise(origin: str) -> str | None:
    parts = urlsplit(origin.strip())
    if not parts.scheme or not parts.netloc:
        return None  # e.g. "null"
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}"


def verify_csrf(request: Request, allowed_origins: list[str]) -> None:
    """Raise 403 unless a state-changing request comes from an allowed origin."""
    if request.method in SAFE_METHODS:
        return
    claimed = request.headers.get("origin") or request.headers.get("referer")
    origin = _normalise(claimed) if claimed else None
    allowed = {o for o in (_normalise(a) for a in allowed_origins) if o}
    if origin is None or origin not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin not allowed (missing or unknown Origin/Referer).",
        )
