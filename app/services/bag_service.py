"""Bag registration, status changes and queries (RF-02 to RF-04; BR-01 to BR-04)."""

import re

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models import Bag, BagEvent, User
from app.models.enums import BagStatus, UserRole
from app.repositories import bag_repository, flight_repository, user_repository
from app.schemas.bag import TAG_CODE_PATTERN, BagCreate, BagEventCreate
from app.services import notification_service
from app.services.bag_state import can_transition

_TAG_CODE_EXISTS = "A bag with this tag_code already exists"
_TAG_CODE_RE = re.compile(TAG_CODE_PATTERN)


def register_bag(db: Session, actor: User, data: BagCreate) -> Bag:
    """Register a bag in `registrado` state and write its first history event."""
    if not _TAG_CODE_RE.fullmatch(data.tag_code):  # BR-01, also outside the schema
        raise BusinessRuleError("tag_code must match BT-NNNNNN (six digits)")
    owner = user_repository.get_by_email(db, data.owner_email.lower())
    if owner is None:
        raise NotFoundError("Owner not found")
    flights = flight_repository.find_by_number(
        db, data.flight_number, data.departure_date
    )
    if not flights:
        raise NotFoundError("Flight not found")
    if owner.role != UserRole.PASSENGER.value:
        raise BusinessRuleError("The bag owner must be a passenger")
    if len(flights) > 1:
        raise ConflictError("Several flights share this number; provide departure_date")
    if bag_repository.get_by_tag_code(db, data.tag_code) is not None:
        raise ConflictError(_TAG_CODE_EXISTS)

    bag = Bag(
        tag_code=data.tag_code,
        owner_id=owner.id,
        flight_id=flights[0].id,
        description=data.description.strip(),
        weight_kg=data.weight_kg,
        status=BagStatus.REGISTRADO.value,
    )
    try:
        bag_repository.add(db, bag)
        bag_repository.add_event(
            db,
            BagEvent(
                bag_id=bag.id,
                status=BagStatus.REGISTRADO.value,
                location=data.location,
                created_by=actor.id,
            ),
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(_TAG_CODE_EXISTS) from exc
    db.refresh(bag)
    return bag


def change_status(
    db: Session, actor: User, bag_id: int, data: BagEventCreate
) -> BagEvent:
    """Apply a BR-03 transition: update status, add history event and notify (BR-09).

    Everything happens in one transaction so the notification count always matches
    the number of status changes (CA-07).
    """
    bag = bag_repository.get_for_update(db, bag_id)
    if bag is None:
        raise NotFoundError("Bag not found")
    if not can_transition(bag.status, data.status):
        raise ConflictError(
            f"Transition from '{bag.status}' to '{data.status.value}' is not allowed"
        )
    bag.status = data.status.value
    event = bag_repository.add_event(
        db,
        BagEvent(
            bag_id=bag.id,
            status=data.status.value,
            location=data.location.strip(),
            note=data.note,
            created_by=actor.id,
        ),
    )
    notification = notification_service.notify_bag_status_changed(db, bag, event)
    db.commit()
    notification_service.deliver(db, notification)
    db.refresh(event)
    return event


def list_bags(
    db: Session,
    user: User,
    *,
    status: BagStatus | None = None,
    tag_code: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Bag]:
    """Passengers see only their own bags (BR-04); staff see all."""
    return bag_repository.list_bags(
        db,
        owner_id=user.id if user.role == UserRole.PASSENGER.value else None,
        status=status.value if status else None,
        tag_code=tag_code,
        limit=limit,
        offset=offset,
    )


def get_visible_bag(db: Session, user: User, bag_id: int) -> Bag:
    """Return a bag or raise 404 when it is missing or belongs to another passenger.

    The same 404 is used for both cases so existence is not revealed (ADR-0002).
    """
    bag = bag_repository.get_by_id(db, bag_id)
    if bag is None or (
        user.role == UserRole.PASSENGER.value and bag.owner_id != user.id
    ):
        raise NotFoundError("Bag not found")
    return bag


def list_bag_events(db: Session, user: User, bag_id: int) -> list[BagEvent]:
    """Return the status history of a visible bag, oldest first."""
    bag = get_visible_bag(db, user, bag_id)
    return bag_repository.list_events(db, bag.id)
