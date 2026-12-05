"""Notification creation (BR-09). Callers own the transaction; nothing is committed."""

from sqlalchemy.orm import Session

from app.models import Bag, BagEvent, Claim, Notification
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


def notify_claim_created(db: Session, claim: Claim, bag: Bag) -> Notification:
    """Create exactly one notification for the claimant about a new claim."""
    return notification_repository.add(
        db,
        Notification(
            user_id=claim.claimant_id,
            subject=f"Reclamo registrado para la maleta {bag.tag_code}",
            body=(
                f"Tu reclamo #{claim.id} ({claim.type}) sobre la maleta "
                f"{bag.tag_code} fue registrado con estado '{claim.status}'."
            ),
            related_bag_id=bag.id,
            related_claim_id=claim.id,
        ),
    )


def notify_claim_status_changed(db: Session, claim: Claim, bag: Bag) -> Notification:
    """Create exactly one notification for the claimant about a claim status change."""
    body = (
        f"El estado de tu reclamo #{claim.id} sobre la maleta {bag.tag_code} "
        f"cambió a '{claim.status}'."
    )
    if claim.resolution_note:
        body += f" Comentario: {claim.resolution_note}"
    return notification_repository.add(
        db,
        Notification(
            user_id=claim.claimant_id,
            subject=f"Actualización de tu reclamo #{claim.id}",
            body=body,
            related_bag_id=bag.id,
            related_claim_id=claim.id,
        ),
    )
