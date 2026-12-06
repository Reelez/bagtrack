from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification


def add(db: Session, notification: Notification) -> Notification:
    db.add(notification)
    db.flush()
    return notification


def list_for_user(
    db: Session, user_id: int, *, limit: int = 50, offset: int = 0
) -> list[Notification]:
    """Return the notifications of one user, newest first."""
    query = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(query))
