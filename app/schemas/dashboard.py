from pydantic import BaseModel

from app.schemas.common import UtcDatetime


class OverdueClaimOut(BaseModel):
    id: int
    bag_id: int
    bag_tag_code: str
    type: str
    status: str
    created_at: UtcDatetime
    hours_open: int


class OverdueClaims(BaseModel):
    count: int
    items: list[OverdueClaimOut]


class DashboardOut(BaseModel):
    generated_at: UtcDatetime
    bags_by_status: dict[str, int]
    claims_by_status: dict[str, int]
    open_claims: int
    overdue_claims: OverdueClaims
