from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import BagStatus
from app.schemas.common import UtcDatetime
from app.schemas.ticket import FlightOut, TicketCodeInput

# Trimmed, non-blank text (matches the `length(trim(...)) > 0` CHECK constraints).
Location = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]

DEFAULT_LOCATION = "Mostrador de registro"

# BR-01: single source of the tag code format (schema and service).
TAG_CODE_PATTERN = r"^BT-[0-9]{6}$"


class BagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tag_code: str
    ticket_code: str
    passenger_name: str
    passenger_document: str | None
    flight: FlightOut
    description: str
    weight_kg: float | None
    status: str
    created_at: UtcDatetime


class BagCreate(BaseModel):
    tag_code: str = Field(pattern=TAG_CODE_PATTERN)  # BR-01
    ticket_code: TicketCodeInput
    description: Description
    weight_kg: Decimal | None = Field(
        default=None, gt=0, max_digits=5, decimal_places=2
    )
    location: Location = DEFAULT_LOCATION


class BagEventCreate(BaseModel):
    status: BagStatus
    location: Location
    note: str | None = Field(default=None, max_length=500)


class BagEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bag_id: int
    status: str
    location: str
    note: str | None
    created_by: int
    created_at: UtcDatetime
