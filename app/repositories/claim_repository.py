from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Claim
from app.models.enums import OPEN_CLAIM_STATUSES


def add(db: Session, claim: Claim) -> Claim:
    db.add(claim)
    db.flush()
    return claim


def get_by_id(db: Session, claim_id: int) -> Claim | None:
    return db.get(Claim, claim_id)


def list_claims(
    db: Session,
    *,
    ticket_id: int | None = None,
    status: str | None = None,
    claim_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Claim]:
    """List claims newest first, optionally filtered by ticket, status and type."""
    query = select(Claim)
    if ticket_id is not None:
        query = query.where(Claim.ticket_id == ticket_id)
    if status is not None:
        query = query.where(Claim.status == status)
    if claim_type is not None:
        query = query.where(Claim.type == claim_type)
    query = query.order_by(Claim.created_at.desc(), Claim.id.desc())
    return list(db.scalars(query.limit(limit).offset(offset)))


def list_for_ticket(db: Session, ticket_id: int) -> list[Claim]:
    """Return every claim of a ticket, newest first."""
    query = (
        select(Claim)
        .where(Claim.ticket_id == ticket_id)
        .order_by(Claim.created_at.desc(), Claim.id.desc())
    )
    return list(db.scalars(query))


def open_claim_ids_for_bags(db: Session, bag_ids: list[int]) -> dict[int, int]:
    """Map bag id to the id of its open claim (`abierto` or `en_revision`)."""
    if not bag_ids:
        return {}
    open_values = [status.value for status in OPEN_CLAIM_STATUSES]
    query = select(Claim.bag_id, Claim.id).where(
        Claim.bag_id.in_(bag_ids), Claim.status.in_(open_values)
    )
    return {bag_id: claim_id for bag_id, claim_id in db.execute(query)}


def get_for_update(db: Session, claim_id: int) -> Claim | None:
    """Load a claim with a row lock (no-op on SQLite) to serialize status changes.

    `of=Claim` locks only the claims row: PostgreSQL rejects FOR UPDATE on the
    nullable side of the outer joins that the eager `bag` relationship adds.
    """
    return db.scalar(
        select(Claim).where(Claim.id == claim_id).with_for_update(of=Claim)
    )


def get_open_for_bag(db: Session, bag_id: int) -> Claim | None:
    """Return the open claim (`abierto` or `en_revision`) of a bag, if any (BR-06)."""
    open_values = [status.value for status in OPEN_CLAIM_STATUSES]
    return db.scalar(
        select(Claim).where(Claim.bag_id == bag_id, Claim.status.in_(open_values))
    )
