from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Bag, Claim
from app.models.enums import OPEN_CLAIM_STATUSES


def count_bags_by_status(db: Session) -> dict[str, int]:
    """Bag totals grouped by status (only statuses that have rows)."""
    rows = db.execute(select(Bag.status, func.count()).group_by(Bag.status))
    return {status: total for status, total in rows}


def count_claims_by_status(db: Session) -> dict[str, int]:
    """Claim totals grouped by status (only statuses that have rows)."""
    rows = db.execute(select(Claim.status, func.count()).group_by(Claim.status))
    return {status: total for status, total in rows}


def list_claims_created_before(db: Session, cutoff: datetime) -> list[Claim]:
    """Non-final claims created strictly before `cutoff`, oldest first (BR-08)."""
    open_values = [status.value for status in OPEN_CLAIM_STATUSES]
    query = (
        select(Claim)
        .where(Claim.status.in_(open_values), Claim.created_at < cutoff)
        .order_by(Claim.created_at.asc(), Claim.id.asc())
    )
    return list(db.scalars(query))
