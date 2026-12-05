from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import UtcDatetime

DEFAULT_LOCATION = "Mostrador de registro"


class FlightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    origin: str
    destination: str
    departure_at: UtcDatetime


class BagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tag_code: str
    owner_id: int
    flight: FlightOut
    description: str
    weight_kg: float | None
    status: str
    created_at: UtcDatetime


class BagCreate(BaseModel):
    tag_code: str = Field(pattern=r"^BT-[0-9]{6}$")  # BR-01
    owner_email: EmailStr
    flight_number: str = Field(min_length=1, max_length=10)
    departure_date: date | None = None
    description: str = Field(min_length=1, max_length=255)
    weight_kg: Decimal | None = Field(
        default=None, gt=0, max_digits=5, decimal_places=2
    )
    location: str = Field(default=DEFAULT_LOCATION, min_length=1, max_length=120)
