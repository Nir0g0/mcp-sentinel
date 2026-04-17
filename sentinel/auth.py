"""OAuth/JWT bearer token validation for the MCP proxy."""
from __future__ import annotations

from fastapi import Header, HTTPException, status
from jose import JWTError, jwt

from sentinel.config import Settings, get_settings


class AuthError(HTTPException):
    def __init__(self, detail: str) -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": 'Bearer realm="mcp-sentinel"'},
        )


def _extract_bearer(authorization: str | None) -> str:
    if not authorization:
        raise AuthError("missing Authorization header")
    parts = authorization.split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise AuthError("Authorization header must be Bearer")
    token = parts[1].strip()
    if not token:
        raise AuthError("empty bearer token")
    return token


def decode_token(token: str, settings: Settings) -> dict:
    try:
        return jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
        )
    except JWTError as exc:
        raise AuthError(f"invalid token: {exc}") from exc


async def require_auth(authorization: str | None = Header(default=None)) -> dict:
    """FastAPI dependency. Returns claims dict or raises 401.

    When auth is disabled in settings, returns a synthetic anonymous-client claim
    so downstream code always has a client_id to work with.
    """
    settings = get_settings()
    if not settings.auth_enabled:
        return {"sub": "anonymous", "client_id": "anonymous"}

    token = _extract_bearer(authorization)
    claims = decode_token(token, settings)
    # Normalise: prefer client_id, fall back to sub.
    if "client_id" not in claims and "sub" in claims:
        claims["client_id"] = claims["sub"]
    return claims
