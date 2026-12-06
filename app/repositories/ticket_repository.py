from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Ticket


def get_by_id(db: Session, ticket_id: int) -> Ticket | None:
    return db.get(Ticket, ticket_id)


def get_by_code(db: Session, ticket_code: str) -> Ticket | None:
    """Find a ticket by its normalized code."""
    return db.scalar(select(Ticket).where(Ticket.ticket_code == ticket_code))


def add(db: Session, ticket: Ticket) -> Ticket:
    db.add(ticket)
    db.flush()
    return ticket
