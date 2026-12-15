"""Staff authentication and role-based authorization dependencies (ADR-0002).

Only staff tokens (`typ = "staff"`) are accepted here; any other token type is a
401 (ADR-0009).
"""

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AuthenticationError, PermissionDeniedError
from app.core.security import (
    InvalidTokenError,
    decode_access_token,
    decode_ticket_token,
)
from app.models import Ticket, User
from app.models.enums import UserRole
from app.repositories import ticket_repository, user_repository

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the authenticated staff user or raise 401."""
    if credentials is None:
        raise AuthenticationError("Not authenticated")
    try:
        claims = decode_access_token(credentials.credentials)
        user_id = int(claims["sub"])
    except (InvalidTokenError, ValueError) as exc:
        raise AuthenticationError("Invalid or expired token") from exc
    user = user_repository.get_by_id(db, user_id)
    if user is None:
        raise AuthenticationError("Invalid or expired token")
    return user


def get_current_ticket(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> Ticket:
    """Resolve the ticket of a lookup token (`typ = ticket`) or raise 401.

    Staff tokens, tokens without `typ`, expired ones and tokens of a ticket that no
    longer exists are all rejected with the same 401 (ADR-0009).
    """
    if credentials is None:
        raise AuthenticationError("Not authenticated")
    try:
        claims = decode_ticket_token(credentials.credentials)
        ticket_id = int(claims["sub"])
    except (InvalidTokenError, ValueError) as exc:
        raise AuthenticationError("Invalid or expired token") from exc
    ticket = ticket_repository.get_by_id(db, ticket_id)
    if ticket is None:
        raise AuthenticationError("Invalid or expired token")
    return ticket


def require_roles(*roles: UserRole) -> Callable[..., User]:
    """Build a dependency that allows only the given roles (403 otherwise)."""
    allowed = {role.value for role in roles}

    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise PermissionDeniedError("Insufficient permissions")
        return user

    return _dependency


require_staff = require_roles(UserRole.AGENT, UserRole.SUPERVISOR)
require_supervisor = require_roles(UserRole.SUPERVISOR)
