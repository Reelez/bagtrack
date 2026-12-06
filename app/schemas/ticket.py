from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.core.tickets import normalize_cedula, normalize_ticket_code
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
