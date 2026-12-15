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


STAFF_TOKEN_TYPE = "staff"  # noqa: S105  # nosec B105 - type label, not a secret
TICKET_TOKEN_TYPE = "ticket"  # noqa: S105  # nosec B105 - type label, not a secret


def _encode(claims: dict[str, Any]) -> str:
    return jwt.encode(claims, _secret(), algorithm=get_settings().jwt_algorithm)


def _decode(token: str, expected_type: str) -> dict[str, Any]:
    """Decode a JWT and require `typ == expected_type` (token isolation, ADR-0009)."""
    try:
        claims = jwt.decode(
            token,
            _secret(),
            algorithms=[get_settings().jwt_algorithm],
            options={"require_sub": True, "require_exp": True},
        )
    except JWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
    if claims.get("typ") != expected_type:
        raise InvalidTokenError(f"not a {expected_type} token")
    return claims


def _now_and_expiry(minutes: int) -> tuple[int, int]:
    now = datetime.now(UTC)
    return int(now.timestamp()), int((now + timedelta(minutes=minutes)).timestamp())


def create_access_token(
    subject: int | str, role: str, expires_minutes: int | None = None
) -> str:
    """Create a staff JWT with `sub`, `role`, `typ`, `iat` and `exp` claims."""
    settings = get_settings()
    minutes = (
        settings.jwt_expire_minutes if expires_minutes is None else expires_minutes
    )
    issued_at, expires_at = _now_and_expiry(minutes)
    return _encode(
        {
            "sub": str(subject),
            "role": role,
            "typ": STAFF_TOKEN_TYPE,
            "iat": issued_at,
            "exp": expires_at,
        }
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a staff JWT; raise `InvalidTokenError` on any problem.

    The `typ` claim must be `staff`: tokens of another type, or issued before
    ADR-0009 (no `typ`), are rejected.
    """
    claims = _decode(token, STAFF_TOKEN_TYPE)
    if "role" not in claims:
        raise InvalidTokenError("missing role claim")
    return claims


def create_ticket_token(
    ticket_id: int | str, expires_minutes: int | None = None
) -> str:
    """Create a lookup JWT scoped to one ticket: `sub`, `typ = ticket`, `iat`, `exp`."""
    minutes = (
        get_settings().ticket_token_expire_minutes
        if expires_minutes is None
        else expires_minutes
    )
    issued_at, expires_at = _now_and_expiry(minutes)
    return _encode(
        {
            "sub": str(ticket_id),
            "typ": TICKET_TOKEN_TYPE,
            "iat": issued_at,
            "exp": expires_at,
        }
    )


def decode_ticket_token(token: str) -> dict[str, Any]:
    """Decode and validate a lookup JWT; staff tokens and others are rejected."""
    return _decode(token, TICKET_TOKEN_TYPE)
