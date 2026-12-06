from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Flight


def find_by_number(
    db: Session, number: str, departure_date: date | None = None
) -> list[Flight]:
    """Return flights with the given number, optionally limited to a UTC date."""
    query = select(Flight).where(Flight.number == number)
    if departure_date is not None:
        start = datetime.combine(departure_date, time.min, tzinfo=UTC)
        query = query.where(
            Flight.departure_at >= start,
            Flight.departure_at < start + timedelta(days=1),
        )
    return list(db.scalars(query.order_by(Flight.departure_at)))
