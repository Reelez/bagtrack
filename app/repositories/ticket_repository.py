from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from app.models import Flight, Ticket


def get_by_id(db: Session, ticket_id: int) -> Ticket | None:
    return db.get(Ticket, ticket_id)


def get_by_code(db: Session, ticket_code: str) -> Ticket | None:
    """Find a ticket by its normalized code."""
    return db.scalar(select(Ticket).where(Ticket.ticket_code == ticket_code))


def find_by_flight_and_hash(
    db: Session,
    flight_number: str,
    departs_from: datetime,
    departs_before: datetime,
    cedula_hash: str,
) -> Ticket | None:
    """Ticket of a flight departing in `[departs_from, departs_before)` (UTC) whose
    ID document hash matches. With several matches the lowest id wins."""
    query = (
        select(Ticket)
        .join(Ticket.flight)
        .options(contains_eager(Ticket.flight))
        .where(
            Flight.number == flight_number,
            Flight.departure_at >= departs_from,
            Flight.departure_at < departs_before,
            Ticket.cedula_hash == cedula_hash,
        )
        .order_by(Ticket.id)
        .limit(1)
    )
    return db.scalars(query).unique().first()


def add(db: Session, ticket: Ticket) -> Ticket:
    db.add(ticket)
    db.flush()
    return ticket
