"""Staff login (RF-01, ADR-0009). Passwords are stored as bcrypt hashes only."""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories import user_repository
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserOut

_INVALID_CREDENTIALS = "Invalid email or password"
# Verified against when the email is unknown, to keep response timing uniform.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def login(db: Session, data: LoginRequest) -> TokenResponse:
    """Validate credentials and issue a JWT; same error for every failure."""
    user = user_repository.get_by_email(db, data.email.lower())
    if user is None:
        verify_password(data.password, _DUMMY_HASH)
        raise AuthenticationError(_INVALID_CREDENTIALS)
    if not verify_password(data.password, user.password_hash):
        raise AuthenticationError(_INVALID_CREDENTIALS)
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        expires_in=settings.jwt_expire_minutes * 60,
        user=UserOut.model_validate(user),
    )
