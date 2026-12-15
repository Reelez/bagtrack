"""Ticket queries for the staff (RF-02, ADR-0009)."""

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import Ticket
from app.repositories import ticket_repository


def get_by_code(db: Session, ticket_code: str) -> Ticket:
    """Return the ticket with the normalized `ticket_code` or raise 404."""
    ticket = ticket_repository.get_by_code(db, ticket_code)
    if ticket is None:
        raise NotFoundError("Ticket not found")
    return ticket
