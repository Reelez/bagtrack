"""Supervisor dashboard: totals, open and overdue claims (RF-10; BR-08, BR-10)."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models.enums import (
    OPEN_CLAIM_STATUSES,
    OVERDUE_AFTER,
    BagStatus,
    ClaimStatus,
)
from app.repositories import dashboard_repository
from app.schemas.dashboard import DashboardOut, OverdueClaimOut, OverdueClaims


def _as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; they are stored in UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def get_dashboard(db: Session, now: datetime | None = None) -> DashboardOut:
    """Build the dashboard at `now` (injectable clock; defaults to now, UTC).

    Every status key is always present, with 0 when there are no rows. A claim is
    overdue when it is not final and was created more than 48 hours before `now`.
    """
    now = _as_utc(now) if now is not None else datetime.now(UTC)

    bag_totals = dashboard_repository.count_bags_by_status(db)
    claim_totals = dashboard_repository.count_claims_by_status(db)
    overdue = dashboard_repository.list_claims_created_before(db, now - OVERDUE_AFTER)

    return DashboardOut(
        generated_at=now,
        bags_by_status={s.value: bag_totals.get(s.value, 0) for s in BagStatus},
        claims_by_status={s.value: claim_totals.get(s.value, 0) for s in ClaimStatus},
        open_claims=sum(claim_totals.get(s.value, 0) for s in OPEN_CLAIM_STATUSES),
        overdue_claims=OverdueClaims(
            count=len(overdue),
            items=[
                OverdueClaimOut(
                    id=claim.id,
                    bag_id=claim.bag_id,
                    bag_tag_code=claim.bag_tag_code,
                    type=claim.type,
                    status=claim.status,
                    created_at=claim.created_at,
                    hours_open=int(
                        (now - _as_utc(claim.created_at)).total_seconds() // 3600
                    ),
                )
                for claim in overdue
            ],
        ),
    )
