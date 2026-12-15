"""Notifications (RF-09, BR-09, ADR-0004).

The `notify_*` functions only add the row: callers own the transaction. `deliver`
runs after the caller's commit and sends the SMTP message.
"""

import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.labels import bag_status_label, claim_status_label, claim_type_label
from app.models import Bag, BagEvent, Claim, Notification
from app.repositories import notification_repository, ticket_repository
from app.services import mailer

logger = logging.getLogger(__name__)


def notify_bag_status_changed(db: Session, bag: Bag, event: BagEvent) -> Notification:
    """Create exactly one notification for the bag ticket about a status change."""
    return notification_repository.add(
        db,
        Notification(
            ticket_id=bag.ticket_id,
            subject=f"Actualización de tu maleta {bag.tag_code}",
            body=(
                f"El estado de tu maleta {bag.tag_code} cambió a "
                f"'{bag_status_label(event.status)}' (ubicación: {event.location})."
            ),
            related_bag_id=bag.id,
        ),
    )


def notify_claim_created(db: Session, claim: Claim, bag: Bag) -> Notification:
    """Create exactly one notification for the ticket of the claim about a new claim."""
    claim_type = claim_type_label(claim.type).lower()
    claim_status = claim_status_label(claim.status)
    return notification_repository.add(
        db,
        Notification(
            ticket_id=claim.ticket_id,
            subject=f"Reclamo registrado para la maleta {bag.tag_code}",
            body=(
                f"Tu reclamo #{claim.id} ({claim_type}) sobre la maleta "
                f"{bag.tag_code} fue registrado con estado '{claim_status}'."
            ),
            related_bag_id=bag.id,
            related_claim_id=claim.id,
        ),
    )


def notify_claim_status_changed(db: Session, claim: Claim, bag: Bag) -> Notification:
    """Create exactly one notification for the claim ticket about a status change."""
    body = (
        f"El estado de tu reclamo #{claim.id} sobre la maleta {bag.tag_code} "
        f"cambió a '{claim_status_label(claim.status)}'."
    )
    if claim.resolution_note:
        body += f" Comentario: {claim.resolution_note}"
    return notification_repository.add(
        db,
        Notification(
            ticket_id=claim.ticket_id,
            subject=f"Actualización de tu reclamo #{claim.id}",
            body=body,
            related_bag_id=bag.id,
            related_claim_id=claim.id,
        ),
    )


def list_notifications(
    db: Session, *, ticket_code: str | None = None, limit: int = 50, offset: int = 0
) -> list[Notification]:
    """Return the notification outbox (staff view), newest first."""
    return notification_repository.list_notifications(
        db, ticket_code=ticket_code, limit=limit, offset=offset
    )


def deliver(db: Session, notification: Notification) -> bool:
    """Send an already committed notification by SMTP and stamp `sent_at`.

    Must be called after the business transaction has been committed. A ticket
    without an email is not an error: the row stays stored with `sent_at` NULL
    (ADR-0009). A delivery failure never propagates: it is logged and `sent_at`
    stays NULL so the status change is not rolled back (ADR-0004). Returns True
    when the message was sent.
    """
    try:
        ticket = ticket_repository.get_by_id(db, notification.ticket_id)
        if ticket is None:
            raise LookupError(f"ticket {notification.ticket_id} not found")
        if not ticket.email:
            return False
        mailer.send_email(ticket.email, notification.subject, notification.body)
    except Exception as exc:  # SMTP, DNS, encoding or lookup errors stay server side
        # Only the exception type: smtplib messages and tracebacks carry the recipient
        # address, which must not reach the logs.
        logger.error(
            "Failed to send notification %s by SMTP (%s)",
            notification.id,
            type(exc).__name__,
        )
        return False
    try:
        notification.sent_at = datetime.now(UTC)
        db.commit()
    except (
        Exception
    ):  # the business change is already committed: never turn it into a 500
        db.rollback()
        logger.exception("Failed to stamp sent_at for notification %s", notification.id)
        return False
    return True
