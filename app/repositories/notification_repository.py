from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification, Ticket


def add(db: Session, notification: Notification) -> Notification:
    db.add(notification)
    db.flush()
    return notification


def list_notifications(
    db: Session,
    *,
    ticket_code: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Notification]:
    """Return the outbox newest first, optionally limited to one ticket."""
    query = select(Notification)
    if ticket_code is not None:
        query = query.join(Ticket, Notification.ticket_id == Ticket.id).where(
            Ticket.ticket_code == ticket_code
        )
    query = (
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(query))
