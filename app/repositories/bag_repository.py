from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Bag, BagEvent


def get_by_id(db: Session, bag_id: int) -> Bag | None:
    return db.get(Bag, bag_id)


def get_for_update(db: Session, bag_id: int) -> Bag | None:
    """Load a bag with a row lock (no-op on SQLite) to serialize status changes."""
    return db.scalar(select(Bag).where(Bag.id == bag_id).with_for_update())


def get_by_tag_code(db: Session, tag_code: str) -> Bag | None:
    return db.scalar(select(Bag).where(Bag.tag_code == tag_code))


def add(db: Session, bag: Bag) -> Bag:
    db.add(bag)
    db.flush()
    return bag


def add_event(db: Session, event: BagEvent) -> BagEvent:
    db.add(event)
    db.flush()
    return event
