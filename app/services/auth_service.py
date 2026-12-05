"""Registration and login (RF-01). Passwords are stored as bcrypt hashes only."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.models.enums import UserRole
from app.repositories import user_repository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserOut

_INVALID_CREDENTIALS = "Invalid email or password"
# Verified against when the email is unknown, to keep response timing uniform.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def register_passenger(db: Session, data: RegisterRequest) -> User:
    """Create a `passenger` user; the role is never taken from the request."""
    email = data.email.lower()
    if user_repository.get_by_email(db, email) is not None:
        raise ConflictError("Email is already registered")
    user = User(
        name=data.name,
        email=email,
        password_hash=hash_password(data.password),
        role=UserRole.PASSENGER.value,
    )
    try:
        user_repository.add(db, user)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Email is already registered") from exc
    db.refresh(user)
    return user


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
