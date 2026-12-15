from pydantic import BaseModel, ConfigDict

from app.schemas.common import UtcDatetime
from app.schemas.ticket import (
    CedulaInput,
    FlightDateInput,
    FlightNumberInput,
    FlightOut,
    TicketCodeInput,
)


class LookupRequest(BaseModel):
    """Public lookup input; both fields are normalized and validated (BR-11)."""

    ticket_code: TicketCodeInput
    cedula: CedulaInput


class FlightLookupRequest(BaseModel):
    """Public lookup by flight number, ID document and departure date (ADR-0010)."""

    flight_number: FlightNumberInput
    cedula: CedulaInput
    flight_date: FlightDateInput


class TicketSummaryOut(BaseModel):
    """What the verified passenger sees of the ticket: no ID document, hash or email."""

    ticket_code: str
    passenger_name: str
    flight: FlightOut
    email_notifications: bool


class TrackedBagOut(BaseModel):
    id: int
    tag_code: str
    description: str
    weight_kg: float | None
    status: str
    current_location: str | None
    last_update_at: UtcDatetime
    open_claim_id: int | None


class TrackedEventOut(BaseModel):
    """A point of the bag route. No staff identity (`created_by`) is exposed."""

    model_config = ConfigDict(from_attributes=True)

    status: str
    location: str
    note: str | None
    created_at: UtcDatetime


class TrackedBagDetailOut(TrackedBagOut):
    flight: FlightOut
    events: list[TrackedEventOut]


class LookupOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth2 token type, not a secret
    expires_in: int
    ticket: TicketSummaryOut
    bags: list[TrackedBagOut]


class TrackedClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bag_id: int
    bag_tag_code: str
    type: str
    description: str
    status: str
    resolution_note: str | None
    created_at: UtcDatetime
    resolved_at: UtcDatetime | None
