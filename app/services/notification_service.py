"""Notification creation (BR-09). Callers own the transaction; nothing is committed."""

from sqlalchemy.orm import Session

from app.models import Bag, BagEvent, Notification
from app.repositories import notification_repository


def notify_bag_status_changed(db: Session, bag: Bag, event: BagEvent) -> Notification:
    """Create exactly one notification for the bag owner about a status change."""
    return notification_repository.add(
        db,
        Notification(
            user_id=bag.owner_id,
            subject=f"Actualización de tu maleta {bag.tag_code}",
            body=(
                f"El estado de tu maleta {bag.tag_code} cambió a "
                f"'{event.status}' (ubicación: {event.location})."
            ),
            related_bag_id=bag.id,
        ),
    )
