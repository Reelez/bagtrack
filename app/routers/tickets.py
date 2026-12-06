from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import AfterValidator, StringConstraints
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tickets import normalize_ticket_code
from app.models import User
from app.routers.dependencies import require_staff
from app.routers.responses import NOT_FOUND, UNAUTHORIZED
from app.schemas.ticket import TicketOut
from app.services import ticket_service

router = APIRouter(prefix="/tickets", tags=["tickets"])

_CodePath = Annotated[
    str,
    Path(description="Ticket code; spaces, hyphens and case are ignored"),
    StringConstraints(max_length=20),
    AfterValidator(normalize_ticket_code),
]


@router.get(
    "/{code}",
    response_model=TicketOut,
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def get_ticket(
    code: _CodePath,
    _staff: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> TicketOut:
    """Show a ticket to confirm it before registering a bag (agent or supervisor)."""
    return TicketOut.model_validate(ticket_service.get_by_code(db, code))
