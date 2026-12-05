"""Bag registration (RF-02) with BR-01, BR-02 and BR-04 enforcement."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.models import Bag, BagEvent, User
from app.models.enums import BagStatus, UserRole
from app.repositories import bag_repository, flight_repository, user_repository
from app.schemas.bag import BagCreate

_TAG_CODE_EXISTS = "A bag with this tag_code already exists"


def register_bag(db: Session, actor: User, data: BagCreate) -> Bag:
    """Register a bag in `registrado` state and write its first history event."""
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
