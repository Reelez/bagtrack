"""Password hashing (bcrypt) and JWT helpers (ADR-0002)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class InvalidTokenError(Exception):
    """The token is malformed, has a bad signature, is expired or lacks claims."""


def hash_password(password: str) -> str:
    """Return the bcrypt hash of a plain password."""
    return _pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a plain password against a stored bcrypt hash."""
    return _pwd_context.verify(password, password_hash)


def _secret() -> str:
    secret = get_settings().jwt_secret
    if not secret:
        raise RuntimeError("JWT_SECRET is not configured")
    return secret


def create_access_token(
    subject: int | str, role: str, expires_minutes: int | None = None
) -> str:
    """Create a signed JWT with `sub`, `role`, `iat` and `exp` claims."""
    settings = get_settings()
    now = datetime.now(UTC)
    minutes = (
        settings.jwt_expire_minutes if expires_minutes is None else expires_minutes
    )
    claims = {
        "sub": str(subject),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(claims, _secret(), algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT; raise `InvalidTokenError` on any problem."""
    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            _secret(),
            algorithms=[settings.jwt_algorithm],
            options={"require_sub": True, "require_exp": True},
        )
    except JWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
    if "role" not in claims:
        raise InvalidTokenError("missing role claim")
    return claims
