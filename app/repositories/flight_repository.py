from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Flight


def find_by_number(db: Session, number: str) -> list[Flight]:
    """Return the flights with the given number, earliest departure first."""
    query = select(Flight).where(Flight.number == number)
    return list(db.scalars(query.order_by(Flight.departure_at)))
