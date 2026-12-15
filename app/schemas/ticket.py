import re
from datetime import date
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    StringConstraints,
)

from app.core.tickets import (
    normalize_cedula,
    normalize_flight_number,
    normalize_ticket_code,
)
from app.schemas.common import UtcDatetime

# Inputs are normalized (NFKC, no spaces or hyphens, upper-case) and validated.
# The length limits apply before normalizing and bound the work done per request.
TicketCodeInput = Annotated[
    str,
    StringConstraints(max_length=20),
    AfterValidator(normalize_ticket_code),
]
CedulaInput = Annotated[
    str,
    StringConstraints(max_length=40),
    AfterValidator(normalize_cedula),
]
FlightNumberInput = Annotated[
    str,
    StringConstraints(max_length=20),
    AfterValidator(normalize_flight_number),
]
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _iso_date_only(value: object) -> object:
    """Accept only a `YYYY-MM-DD` string (no timestamps, no other formats)."""
    if type(value) is date:  # built in code, never parsed from the request
        return value
    if not isinstance(value, str) or not _ISO_DATE_RE.fullmatch(value):
        raise ValueError("date must be a YYYY-MM-DD string")
    return value


FlightDateInput = Annotated[date, BeforeValidator(_iso_date_only)]


class FlightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    origin: str
    destination: str
    departure_at: UtcDatetime


class TicketOut(BaseModel):
    """Staff view of a ticket. Never exposes the ID document or its hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_code: str
    passenger_name: str
    email: str | None
    flight: FlightOut
    created_at: UtcDatetime
