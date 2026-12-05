from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Claim
from app.models.enums import OPEN_CLAIM_STATUSES


def add(db: Session, claim: Claim) -> Claim:
    db.add(claim)
    db.flush()
    return claim


def get_open_for_bag(db: Session, bag_id: int) -> Claim | None:
    """Return the open claim (`abierto` or `en_revision`) of a bag, if any (BR-06)."""
    open_values = [status.value for status in OPEN_CLAIM_STATUSES]
    return db.scalar(
        select(Claim).where(Claim.bag_id == bag_id, Claim.status.in_(open_values))
    )
