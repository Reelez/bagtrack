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
    claimant_id: int | None = None,
    status: str | None = None,
    claim_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Claim]:
    """List claims newest first, optionally filtered by claimant, status and type."""
    query = select(Claim)
    if claimant_id is not None:
        query = query.where(Claim.claimant_id == claimant_id)
    if status is not None:
        query = query.where(Claim.status == status)
    if claim_type is not None:
        query = query.where(Claim.type == claim_type)
    query = query.order_by(Claim.created_at.desc(), Claim.id.desc())
    return list(db.scalars(query.limit(limit).offset(offset)))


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
