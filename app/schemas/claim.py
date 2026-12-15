from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import ClaimStatus, ClaimType
from app.schemas.common import UtcDatetime

# Trimmed, non-blank text (matches the `length(trim(description)) > 0` CHECK).
ClaimDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]


class ClaimCreate(BaseModel):
    bag_id: int
    type: ClaimType
    description: ClaimDescription


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bag_id: int
    bag_tag_code: str
    ticket_code: str
    passenger_name: str
    passenger_document: str | None
    type: str
    description: str
    status: str
    resolution_note: str | None
    created_at: UtcDatetime
    resolved_at: UtcDatetime | None
    is_overdue: bool


class ClaimStatusUpdate(BaseModel):
    status: ClaimStatus
    # Required for `resuelto` and `rechazado` (BR-07); enforced in the service.
    comment: str | None = Field(default=None, max_length=1000)
