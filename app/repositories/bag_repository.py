from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Bag, BagEvent, Ticket


def get_by_id(db: Session, bag_id: int) -> Bag | None:
    return db.get(Bag, bag_id)


def get_for_update(db: Session, bag_id: int) -> Bag | None:
    """Load a bag with a row lock (no-op on SQLite) to serialize status changes.

    `of=Bag` locks only the bags row: PostgreSQL rejects FOR UPDATE on the
    nullable side of the outer join that the eager `flight` relationship adds.
    """
    return db.scalar(select(Bag).where(Bag.id == bag_id).with_for_update(of=Bag))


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


def list_bags(
    db: Session,
    *,
    ticket_code: str | None = None,
    status: str | None = None,
    tag_code: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Bag]:
    """List bags newest first, optionally filtered by ticket, status or tag code."""
    query = select(Bag)
    if ticket_code is not None:
        query = query.join(Ticket, Bag.ticket_id == Ticket.id).where(
            Ticket.ticket_code == ticket_code
        )
    if status is not None:
        query = query.where(Bag.status == status)
    if tag_code is not None:
        query = query.where(Bag.tag_code == tag_code)
    query = query.order_by(Bag.created_at.desc(), Bag.id.desc())
    return list(db.scalars(query.limit(limit).offset(offset)))


def list_for_ticket(db: Session, ticket_id: int) -> list[Bag]:
    """Return every bag of a ticket, oldest first."""
    query = (
        select(Bag).where(Bag.ticket_id == ticket_id).order_by(Bag.created_at, Bag.id)
    )
    return list(db.scalars(query))


def list_events_for_bags(db: Session, bag_ids: list[int]) -> dict[int, list[BagEvent]]:
    """Return the chronological history of each given bag (id breaks ties)."""
    history: dict[int, list[BagEvent]] = {bag_id: [] for bag_id in bag_ids}
    if not bag_ids:
        return history
    query = (
        select(BagEvent)
        .where(BagEvent.bag_id.in_(bag_ids))
        .order_by(BagEvent.created_at, BagEvent.id)
    )
    for event in db.scalars(query):
        history[event.bag_id].append(event)
    return history


def list_events(db: Session, bag_id: int) -> list[BagEvent]:
    """Return the bag history in chronological order (id breaks timestamp ties)."""
    query = (
        select(BagEvent)
        .where(BagEvent.bag_id == bag_id)
        .order_by(BagEvent.created_at, BagEvent.id)
    )
    return list(db.scalars(query))
