from sqlalchemy.orm import Session

from app.models import Notification


def add(db: Session, notification: Notification) -> Notification:
    db.add(notification)
    db.flush()
    return notification
